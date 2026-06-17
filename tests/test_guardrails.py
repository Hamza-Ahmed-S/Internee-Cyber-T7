"""Tests for the authorization gate and PII redaction."""

from __future__ import annotations

from datetime import date

import pytest

from phish_aware.guardrails import (
    Authorization,
    AuthorizationError,
    assert_authorized,
    load_authorization,
    redact_email,
)
from phish_aware.models import (
    CampaignSpec,
    Group,
    Page,
    SendingProfile,
    Target,
    Template,
)


def _spec(domains=("internee.pk",)) -> CampaignSpec:
    targets = tuple(Target(email=f"user{i}@{d}") for i, d in enumerate(domains))
    return CampaignSpec(
        name="t",
        group=Group(name="g", targets=targets),
        template=Template(name="tpl", subject="s", html="<p>x</p>"),
        page=Page(name="p", html="<p>x</p>"),
        sending_profile=SendingProfile(name="smtp", from_address="a@b", host="h:25"),
        url="https://x",
    )


def _auth(**over) -> Authorization:
    base = dict(
        authorized=True,
        approver="Jane Doe",
        organization="Internee.pk",
        allowed_domains=("internee.pk",),
        expires=date(2999, 1, 1),
        reference="TICKET-1",
    )
    base.update(over)
    return Authorization(**base)


def test_authorized_ok():
    assert_authorized(_spec(), _auth(), today=date(2026, 6, 13))


def test_refuses_when_flag_false():
    with pytest.raises(AuthorizationError, match="authorized=false"):
        assert_authorized(_spec(), _auth(authorized=False))


def test_refuses_without_approver():
    with pytest.raises(AuthorizationError, match="approver"):
        assert_authorized(_spec(), _auth(approver=""))


def test_refuses_when_expired():
    with pytest.raises(AuthorizationError, match="expired"):
        assert_authorized(_spec(), _auth(expires=date(2020, 1, 1)), today=date(2026, 6, 13))


def test_refuses_out_of_scope_domain():
    with pytest.raises(AuthorizationError, match="outside the authorized scope"):
        assert_authorized(_spec(domains=("gmail.com",)), _auth())


def test_refuses_when_no_allowed_domains():
    with pytest.raises(AuthorizationError, match="no allowed_domains"):
        assert_authorized(_spec(), _auth(allowed_domains=()))


def test_redact_is_stable_and_pseudonymous():
    a = redact_email("ayesha.khan@internee.pk", "salt")
    b = redact_email("ayesha.khan@internee.pk", "salt")
    assert a == b                       # stable
    assert "ayesha" not in a            # pseudonymous
    assert a.endswith("@internee.pk")   # domain preserved


def test_redact_changes_with_salt():
    assert redact_email("x@y.pk", "s1") != redact_email("x@y.pk", "s2")


def test_load_authorization_missing(tmp_path):
    with pytest.raises(AuthorizationError, match="No authorization file"):
        load_authorization(tmp_path / "nope.yaml")


def test_load_authorization_roundtrip(tmp_path):
    p = tmp_path / "authorization.yaml"
    p.write_text(
        "authorized: true\napprover: Jane\norganization: Internee.pk\n"
        "expires: '2999-01-01'\nallowed_domains:\n  - internee.pk\n",
        encoding="utf-8",
    )
    auth = load_authorization(p)
    assert auth.authorized and auth.approver == "Jane"
    assert auth.allowed_domains == ("internee.pk",)
