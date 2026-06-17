"""Tests for the Markdown report renderer."""

from __future__ import annotations

from phish_aware.analytics import summarize
from phish_aware.report import funnel_bar, humanize_duration, recommendations, render_markdown


def test_render_contains_key_sections(sample_payload):
    s = summarize(sample_payload)
    md = render_markdown(s)
    assert "# Security Awareness Report" in md
    assert "Executive summary" in md
    assert "Engagement funnel" in md
    assert "Breakdown by department" in md
    assert "Recommendations" in md
    # The campaign name should appear.
    assert s.campaign_name in md
    # Score line present.
    assert f"{s.awareness_score}" in md


def test_funnel_bar_proportions():
    assert funnel_bar(0, 10, width=10) == "·" * 10
    assert funnel_bar(10, 10, width=10) == "█" * 10
    assert funnel_bar(5, 10, width=10).count("█") == 5


def test_funnel_bar_zero_total():
    assert funnel_bar(0, 0, width=8) == "·" * 8


def test_humanize_duration():
    assert humanize_duration(None) == "n/a"
    assert humanize_duration(45) == "45s"
    assert humanize_duration(90) == "1m 30s"
    assert humanize_duration(3700) == "1h 1m"


def test_recommendations_flag_submission(sample_payload):
    s = summarize(sample_payload)
    recs = recommendations(s)
    assert any("submission" in r.lower() or "submitted" in r.lower() for r in recs)


def test_recommendations_clean_campaign():
    from phish_aware.models import CampaignSummary

    s = CampaignSummary(campaign_name="clean", total=5, sent=5, reported=2)
    recs = recommendations(s)
    assert recs  # never empty
