"""Tests for the campaign spec loader and orchestrator (with a fake client)."""

from __future__ import annotations

from datetime import date

import pytest

from phish_aware.campaign_spec import SpecError, load_campaign_spec
from phish_aware.guardrails import Authorization
from phish_aware.orchestrator import Orchestrator


def _write_spec(tmp_path, targets_block: str) -> str:
    (tmp_path / "tpl.html").write_text("<p>{{.URL}}</p>", encoding="utf-8")
    (tmp_path / "page.html").write_text("<p>landing</p>", encoding="utf-8")
    spec = tmp_path / "campaign.yaml"
    spec.write_text(
        f"""
name: Test Campaign
url: https://phish.internee.pk
group:
  name: Pilot
{targets_block}
template:
  name: T
  subject: Hi
  html_file: tpl.html
page:
  name: P
  html_file: page.html
sending_profile:
  name: S
  from_address: a@b
  host: h:25
""",
        encoding="utf-8",
    )
    return str(spec)


def test_load_inline_targets(tmp_path):
    block = (
        "  targets:\n"
        "    - email: a@internee.pk\n"
        "      first_name: A\n"
        "      position: Eng\n"
    )
    spec = load_campaign_spec(_write_spec(tmp_path, block))
    assert spec.name == "Test Campaign"
    assert len(spec.group.targets) == 1
    assert spec.group.targets[0].position == "Eng"
    assert "{{.URL}}" in spec.template.html
    assert spec.target_domains == frozenset({"internee.pk"})


def test_load_csv_targets(tmp_path):
    (tmp_path / "staff.csv").write_text(
        "email,first_name,last_name,position\nx@internee.pk,X,Y,Sales\n", encoding="utf-8"
    )
    spec = load_campaign_spec(_write_spec(tmp_path, "  targets: staff.csv"))
    assert len(spec.group.targets) == 1
    assert spec.group.targets[0].email == "x@internee.pk"


def test_missing_field_raises(tmp_path):
    spec = tmp_path / "bad.yaml"
    spec.write_text("name: x\n", encoding="utf-8")
    with pytest.raises(SpecError, match="missing required key"):
        load_campaign_spec(spec)


def test_missing_asset_file_raises(tmp_path):
    block = "  targets:\n    - email: a@internee.pk\n"
    spec_path = _write_spec(tmp_path, block)
    (tmp_path / "tpl.html").unlink()
    with pytest.raises(SpecError, match="template html file not found"):
        load_campaign_spec(spec_path)


# --- orchestrator with a fake client ---------------------------------------------------


class FakeClient:
    def __init__(self):
        self.groups, self.templates, self.pages, self.smtp = [], [], [], []
        self.created_campaign = None

    def list_groups(self):
        return self.groups

    def list_templates(self):
        return self.templates

    def list_pages(self):
        return self.pages

    def list_sending_profiles(self):
        return self.smtp

    def create_group(self, g):
        self.groups.append({"name": g.name})

    def create_template(self, t):
        self.templates.append({"name": t.name})

    def create_page(self, p):
        self.pages.append({"name": p.name})

    def create_sending_profile(self, s):
        self.smtp.append({"name": s.name})

    def create_campaign(self, spec):
        self.created_campaign = spec
        return {"id": 42, "name": spec.name}


def _auth():
    return Authorization(
        authorized=True,
        approver="Jane",
        organization="Internee.pk",
        allowed_domains=("internee.pk",),
        expires=date(2999, 1, 1),
    )


def test_orchestrator_creates_then_launches(tmp_path):
    block = "  targets:\n    - email: a@internee.pk\n"
    spec = load_campaign_spec(_write_spec(tmp_path, block))
    client = FakeClient()
    result = Orchestrator(client).launch(spec, _auth())
    assert result.campaign_id == 42
    assert len(result.created_resources) == 4  # group, template, page, smtp
    assert not result.reused_resources


def test_orchestrator_reuses_existing(tmp_path):
    block = "  targets:\n    - email: a@internee.pk\n"
    spec = load_campaign_spec(_write_spec(tmp_path, block))
    client = FakeClient()
    client.groups = [{"name": spec.group.name}]
    client.templates = [{"name": spec.template.name}]
    result = Orchestrator(client).launch(spec, _auth())
    assert "group:Pilot" in result.reused_resources
    assert any(r.startswith("page:") for r in result.created_resources)
