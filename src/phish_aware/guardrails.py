"""Authorization gate and PII protection for phish-aware.

This module is the ethical spine of the toolkit. A live campaign cannot be launched unless
a valid, unexpired, in-scope authorization record exists. Recipient identities are
pseudonymized before they reach any report.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path

import yaml

from .models import CampaignSpec


class AuthorizationError(Exception):
    """Raised when a campaign is not properly authorized."""


@dataclass(frozen=True)
class Authorization:
    """A signed-off authorization to run simulations.

    Loaded from authorization.yaml. ``authorized`` must be explicitly true; an approver,
    scope (allowed recipient domains), and expiry must all be present.
    """

    authorized: bool
    approver: str
    organization: str
    allowed_domains: tuple[str, ...]
    expires: date
    reference: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> Authorization:
        try:
            expires_raw = data["expires"]
            expires = (
                expires_raw
                if isinstance(expires_raw, date)
                else datetime.strptime(str(expires_raw), "%Y-%m-%d").date()
            )
            domains = tuple(d.strip().lower() for d in data.get("allowed_domains", []) if d.strip())
            return cls(
                authorized=bool(data.get("authorized", False)),
                approver=str(data.get("approver", "")).strip(),
                organization=str(data.get("organization", "")).strip(),
                allowed_domains=domains,
                expires=expires,
                reference=str(data.get("reference", "")).strip(),
            )
        except KeyError as exc:
            raise AuthorizationError(f"authorization record missing required field: {exc}") from exc
        except ValueError as exc:
            raise AuthorizationError(f"invalid authorization record: {exc}") from exc


def load_authorization(path: str | Path = "authorization.yaml") -> Authorization:
    """Load an authorization record from YAML."""
    p = Path(path)
    if not p.exists():
        raise AuthorizationError(
            f"No authorization file at '{path}'. A live campaign requires written sign-off. "
            "Copy docs/AUTHORIZATION.md guidance into authorization.yaml and have it approved."
        )
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise AuthorizationError(f"{path} must contain a YAML mapping.")
    return Authorization.from_dict(data)


def assert_authorized(
    spec: CampaignSpec, auth: Authorization, today: date | None = None
) -> None:
    """Raise AuthorizationError unless ``spec`` may legitimately be launched under ``auth``.

    Checks, in order: explicit authorization flag, named approver, non-expired window, and
    that every target domain is within the approved scope.
    """
    today = today or datetime.now(timezone.utc).date()

    if not auth.authorized:
        raise AuthorizationError(
            "Authorization record has authorized=false. Refusing to launch. "
            "Obtain explicit written approval before running any simulation."
        )
    if not auth.approver:
        raise AuthorizationError("Authorization record has no approver named. Refusing to launch.")
    if auth.expires < today:
        raise AuthorizationError(
            f"Authorization expired on {auth.expires} (today is {today}). "
            "Renew the sign-off before launching."
        )
    if not auth.allowed_domains:
        raise AuthorizationError("Authorization record lists no allowed_domains. Refusing to launch.")

    out_of_scope = sorted(spec.target_domains - set(auth.allowed_domains))
    if out_of_scope:
        raise AuthorizationError(
            "Campaign targets domains outside the authorized scope: "
            f"{', '.join(out_of_scope)}. Allowed: {', '.join(auth.allowed_domains)}."
        )


def redact_email(email: str, salt: str) -> str:
    """Pseudonymize an email to a stable, non-reversible identifier.

    Produces ``user-<8hex>@<domain>`` so reports can correlate a person across events
    without exposing who they are.
    """
    if "@" not in email:
        digest = sha256(f"{salt}:{email}".encode()).hexdigest()[:8]
        return f"user-{digest}"
    local, domain = email.split("@", 1)
    digest = sha256(f"{salt}:{local.lower()}".encode()).hexdigest()[:8]
    return f"user-{digest}@{domain.lower()}"
