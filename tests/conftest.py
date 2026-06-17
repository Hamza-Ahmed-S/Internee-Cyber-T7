"""Shared pytest fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "src" / "phish_aware" / "data" / "sample_results.json"


@pytest.fixture
def sample_payload() -> dict:
    return json.loads(SAMPLE.read_text(encoding="utf-8"))
