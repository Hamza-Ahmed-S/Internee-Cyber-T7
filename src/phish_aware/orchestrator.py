"""Campaign orchestration for phish-aware.

Turns a declarative :class:`CampaignSpec` into live GoPhish resources and launches it —
but only after the authorization gate passes. Resource creation is idempotent: a resource
whose name already exists in GoPhish is reused rather than duplicated.
"""

from __future__ import annotations

from dataclasses import dataclass

from .client import GophishClient, GophishError
from .guardrails import Authorization, assert_authorized
from .models import CampaignSpec


@dataclass
class LaunchResult:
    """Outcome of launching a campaign."""

    campaign_id: int
    name: str
    created_resources: list[str]
    reused_resources: list[str]


class Orchestrator:
    """Coordinates the GoPhish client and the authorization gate to launch campaigns."""

    def __init__(self, client: GophishClient) -> None:
        self.client = client

    def _ensure(self, kind: str, name: str, existing_names: set[str], create_fn,
                created: list[str], reused: list[str]) -> None:
        if name in existing_names:
            reused.append(f"{kind}:{name}")
            return
        create_fn()
        created.append(f"{kind}:{name}")

    def launch(self, spec: CampaignSpec, auth: Authorization) -> LaunchResult:
        """Validate authorization, ensure all resources exist, and start the campaign."""
        assert_authorized(spec, auth)

        created: list[str] = []
        reused: list[str] = []

        existing_groups = {g.get("name") for g in self.client.list_groups()}
        self._ensure(
            "group", spec.group.name, existing_groups,
            lambda: self.client.create_group(spec.group), created, reused,
        )

        existing_templates = {t.get("name") for t in self.client.list_templates()}
        self._ensure(
            "template", spec.template.name, existing_templates,
            lambda: self.client.create_template(spec.template), created, reused,
        )

        existing_pages = {p.get("name") for p in self.client.list_pages()}
        self._ensure(
            "page", spec.page.name, existing_pages,
            lambda: self.client.create_page(spec.page), created, reused,
        )

        existing_profiles = {p.get("name") for p in self.client.list_sending_profiles()}
        self._ensure(
            "smtp", spec.sending_profile.name, existing_profiles,
            lambda: self.client.create_sending_profile(spec.sending_profile), created, reused,
        )

        campaign = self.client.create_campaign(spec)
        campaign_id = campaign.get("id")
        if campaign_id is None:
            raise GophishError(f"GoPhish did not return a campaign id: {campaign}")

        return LaunchResult(
            campaign_id=int(campaign_id),
            name=spec.name,
            created_resources=created,
            reused_resources=reused,
        )
