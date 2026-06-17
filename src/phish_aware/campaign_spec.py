"""Load a :class:`CampaignSpec` from a YAML file.

A campaign spec references training assets (email template + landing page) by file path so
the same HTML used in the repo is what gets uploaded to GoPhish. Targets can be inlined or
loaded from a CSV referenced by the spec.
"""

from __future__ import annotations

import csv
from pathlib import Path

import yaml

from .models import (
    CampaignSpec,
    Group,
    Page,
    SendingProfile,
    Target,
    Template,
)


class SpecError(Exception):
    """Raised when a campaign spec is missing fields or references missing files."""


def _require(data: dict, key: str, context: str) -> object:
    if key not in data:
        raise SpecError(f"campaign spec {context} is missing required key '{key}'")
    return data[key]


def _load_targets(targets_field, base: Path) -> list[Target]:
    """Targets may be an inline list of dicts or a string path to a CSV file."""
    rows: list[dict] = []
    if isinstance(targets_field, str):
        csv_path = (base / targets_field).resolve()
        if not csv_path.exists():
            raise SpecError(f"targets CSV not found: {csv_path}")
        with csv_path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    elif isinstance(targets_field, list):
        rows = targets_field
    else:
        raise SpecError("group.targets must be a list or a path to a CSV file")

    targets: list[Target] = []
    for row in rows:
        email = (row.get("email") or "").strip()
        if not email:
            continue
        targets.append(
            Target(
                email=email,
                first_name=(row.get("first_name") or "").strip(),
                last_name=(row.get("last_name") or "").strip(),
                position=(row.get("position") or "").strip(),
            )
        )
    if not targets:
        raise SpecError("campaign spec resolved zero targets")
    return targets


def _read_asset(path_str: str, base: Path, what: str) -> str:
    path = (base / path_str).resolve()
    if not path.exists():
        raise SpecError(f"{what} file not found: {path}")
    return path.read_text(encoding="utf-8")


def load_campaign_spec(path: str | Path) -> CampaignSpec:
    """Parse a campaign spec YAML into a :class:`CampaignSpec`.

    Paths inside the spec (template html, page html, targets csv) are resolved relative to
    the spec file's directory.
    """
    spec_path = Path(path)
    if not spec_path.exists():
        raise SpecError(f"campaign spec not found: {spec_path}")
    base = spec_path.parent
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise SpecError("campaign spec must be a YAML mapping")

    group_data = _require(data, "group", "root")
    template_data = _require(data, "template", "root")
    page_data = _require(data, "page", "root")
    smtp_data = _require(data, "sending_profile", "root")

    group = Group(
        name=_require(group_data, "name", "group"),
        targets=tuple(_load_targets(_require(group_data, "targets", "group"), base)),
    )

    template = Template(
        name=_require(template_data, "name", "template"),
        subject=_require(template_data, "subject", "template"),
        html=_read_asset(_require(template_data, "html_file", "template"), base, "template html"),
        text=template_data.get("text", ""),
    )

    page = Page(
        name=_require(page_data, "name", "page"),
        html=_read_asset(_require(page_data, "html_file", "page"), base, "landing page html"),
        capture_credentials=bool(page_data.get("capture_credentials", False)),
        capture_passwords=bool(page_data.get("capture_passwords", False)),
        redirect_url=page_data.get("redirect_url", ""),
    )

    sending_profile = SendingProfile(
        name=_require(smtp_data, "name", "sending_profile"),
        from_address=_require(smtp_data, "from_address", "sending_profile"),
        host=_require(smtp_data, "host", "sending_profile"),
        username=smtp_data.get("username", ""),
        password=smtp_data.get("password", ""),
        ignore_cert_errors=bool(smtp_data.get("ignore_cert_errors", True)),
    )

    return CampaignSpec(
        name=_require(data, "name", "root"),
        group=group,
        template=template,
        page=page,
        sending_profile=sending_profile,
        url=_require(data, "url", "root"),
        launch_date=data.get("launch_date"),
    )
