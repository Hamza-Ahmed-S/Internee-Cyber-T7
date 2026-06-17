"""Configuration loading for phish-aware.

Config lives in a YAML file; secrets (the GoPhish API key) come from the environment so
they are never committed. A small ``.env``-style loader is included to avoid a hard
dependency on python-dotenv.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml


class ConfigError(Exception):
    """Raised when configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    """Runtime configuration.

    Attributes:
        gophish_url: Base URL of the GoPhish admin API (e.g. https://localhost:3333).
        api_key: GoPhish API key. Sourced from env, not the YAML file.
        verify_tls: Whether to verify the GoPhish admin TLS cert (GoPhish self-signs by default).
        salt: Secret salt used to pseudonymize recipient emails in reports.
        report_dir: Where rendered reports are written.
    """

    gophish_url: str = "https://localhost:3333"
    api_key: str = ""
    verify_tls: bool = False
    salt: str = "internee-pk-default-salt"
    report_dir: str = "reports"

    def require_api(self) -> None:
        """Validate that we have what we need to talk to GoPhish."""
        if not self.gophish_url:
            raise ConfigError("gophish_url is not set.")
        if not self.api_key:
            raise ConfigError(
                "GOPHISH_API_KEY is not set. Export it in your environment or .env file "
                "(get it from the GoPhish admin UI > Account Settings)."
            )


def load_dotenv(path: str | Path = ".env") -> None:
    """Load KEY=VALUE pairs from a .env file into os.environ (without overriding existing)."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def load_config(path: str | Path = "config.yaml", load_env: bool = True) -> Config:
    """Load configuration from YAML, overlaying secrets from the environment.

    Missing YAML file is tolerated (all defaults apply); a malformed one is an error.
    """
    if load_env:
        load_dotenv()

    data: dict = {}
    p = Path(path)
    if p.exists():
        loaded = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ConfigError(f"{path} must contain a YAML mapping at the top level.")
        data = loaded

    defaults = Config()
    return Config(
        gophish_url=os.environ.get("GOPHISH_URL", data.get("gophish_url", defaults.gophish_url)),
        api_key=os.environ.get("GOPHISH_API_KEY", data.get("api_key", defaults.api_key)),
        verify_tls=bool(data.get("verify_tls", defaults.verify_tls)),
        salt=os.environ.get("PHISH_AWARE_SALT", data.get("salt", defaults.salt)),
        report_dir=data.get("report_dir", defaults.report_dir),
    )
