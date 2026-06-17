"""Thin GoPhish REST API client.

Wraps the subset of the GoPhish admin API needed to orchestrate a campaign and pull its
results. Network I/O is isolated here so the rest of the toolkit can be tested without a
server. See https://docs.getgophish.com/api-documentation/ for the upstream API.
"""

from __future__ import annotations

import time
from typing import Any

import requests

from .models import CampaignSpec, Group, Page, SendingProfile, Template


class GophishError(Exception):
    """Raised when the GoPhish API returns an error or is unreachable."""


class GophishClient:
    """Minimal client for the GoPhish admin API.

    Args:
        base_url: e.g. ``https://localhost:3333``.
        api_key: GoPhish API key.
        verify_tls: Verify TLS certs (GoPhish self-signs by default, so usually False locally).
        session: Optional injected ``requests.Session`` (used by tests).
        max_retries: Retry count for transient failures on idempotent GET requests.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        verify_tls: bool = False,
        session: requests.Session | None = None,
        max_retries: int = 3,
        backoff: float = 0.5,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.verify_tls = verify_tls
        self.session = session or requests.Session()
        self.max_retries = max_retries
        self.backoff = backoff
        self.timeout = timeout

    # -- low-level ---------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _request(self, method: str, path: str, *, json: Any = None) -> Any:
        url = f"{self.base_url}/api{path}"
        retries = self.max_retries if method.upper() == "GET" else 1
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                resp = self.session.request(
                    method,
                    url,
                    headers=self._headers(),
                    json=json,
                    verify=self.verify_tls,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                last_exc = exc
                if attempt + 1 < retries:
                    time.sleep(self.backoff * (2**attempt))
                    continue
                raise GophishError(f"request to {url} failed: {exc}") from exc

            if 200 <= resp.status_code < 300:
                if not resp.content:
                    return None
                return resp.json()

            # 5xx on a GET is worth retrying; everything else fails fast.
            if resp.status_code >= 500 and method.upper() == "GET" and attempt + 1 < retries:
                time.sleep(self.backoff * (2**attempt))
                continue
            raise GophishError(
                f"{method} {url} -> HTTP {resp.status_code}: {resp.text[:300]}"
            )
        raise GophishError(f"request to {url} failed after retries: {last_exc}")

    # -- resources ---------------------------------------------------------------------

    def create_group(self, group: Group) -> dict:
        return self._request("POST", "/groups/", json=group.to_gophish())

    def list_groups(self) -> list[dict]:
        return self._request("GET", "/groups/") or []

    def create_template(self, template: Template) -> dict:
        return self._request("POST", "/templates/", json=template.to_gophish())

    def list_templates(self) -> list[dict]:
        return self._request("GET", "/templates/") or []

    def create_page(self, page: Page) -> dict:
        return self._request("POST", "/pages/", json=page.to_gophish())

    def list_pages(self) -> list[dict]:
        return self._request("GET", "/pages/") or []

    def create_sending_profile(self, profile: SendingProfile) -> dict:
        return self._request("POST", "/smtp/", json=profile.to_gophish())

    def list_sending_profiles(self) -> list[dict]:
        return self._request("GET", "/smtp/") or []

    def create_campaign(self, spec: CampaignSpec) -> dict:
        payload = {
            "name": spec.name,
            "template": {"name": spec.template.name},
            "page": {"name": spec.page.name},
            "smtp": {"name": spec.sending_profile.name},
            "url": spec.url,
            "groups": [{"name": spec.group.name}],
        }
        if spec.launch_date:
            payload["launch_date"] = spec.launch_date
        return self._request("POST", "/campaigns/", json=payload)

    def get_campaign(self, campaign_id: int) -> dict:
        return self._request("GET", f"/campaigns/{campaign_id}")

    def get_campaign_results(self, campaign_id: int) -> dict:
        """Return the results payload for a campaign (includes ``timeline`` and ``results``)."""
        return self._request("GET", f"/campaigns/{campaign_id}/results")

    def list_campaigns(self) -> list[dict]:
        return self._request("GET", "/campaigns/") or []

    def delete_campaign(self, campaign_id: int) -> dict:
        return self._request("DELETE", f"/campaigns/{campaign_id}")
