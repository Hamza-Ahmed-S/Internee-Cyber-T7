"""Tests for configuration loading."""

from __future__ import annotations

import pytest

from phish_aware.config import Config, ConfigError, load_config, load_dotenv


def test_defaults_when_no_file(tmp_path, monkeypatch):
    monkeypatch.delenv("GOPHISH_API_KEY", raising=False)
    monkeypatch.delenv("GOPHISH_URL", raising=False)
    cfg = load_config(tmp_path / "missing.yaml", load_env=False)
    assert cfg.gophish_url == "https://localhost:3333"
    assert cfg.api_key == ""


def test_env_overrides_file(tmp_path, monkeypatch):
    p = tmp_path / "config.yaml"
    p.write_text("gophish_url: https://file:3333\napi_key: fromfile\n", encoding="utf-8")
    monkeypatch.setenv("GOPHISH_API_KEY", "fromenv")
    monkeypatch.setenv("GOPHISH_URL", "https://env:3333")
    cfg = load_config(p, load_env=False)
    assert cfg.api_key == "fromenv"
    assert cfg.gophish_url == "https://env:3333"


def test_require_api_raises_without_key():
    cfg = Config(api_key="")
    with pytest.raises(ConfigError, match="GOPHISH_API_KEY"):
        cfg.require_api()


def test_require_api_ok_with_key():
    Config(api_key="abc").require_api()  # no raise


def test_malformed_yaml_raises(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="mapping"):
        load_config(p, load_env=False)


def test_load_dotenv(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('FOO_KEY="bar"\n# comment\nEMPTY=\n', encoding="utf-8")
    monkeypatch.delenv("FOO_KEY", raising=False)
    load_dotenv(env)
    import os

    assert os.environ["FOO_KEY"] == "bar"
