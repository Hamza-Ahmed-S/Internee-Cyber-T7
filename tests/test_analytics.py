"""Tests for the pure analytics layer."""

from __future__ import annotations

from datetime import datetime, timezone

from phish_aware.analytics import (
    build_results,
    compute_awareness_score,
    events_from_results,
    summarize,
)
from phish_aware.models import (
    EVENT_CLICKED,
    EVENT_OPENED,
    EVENT_REPORTED,
    EVENT_SENT,
    EVENT_SUBMITTED,
    CampaignSummary,
    Event,
)


def _ev(email, message, t, position=""):
    return Event(email=email, message=message, time=t, position=position)


def test_summarize_sample(sample_payload):
    s = summarize(sample_payload)
    # 12 recipients, all sent.
    assert s.total == 12
    assert s.sent == 12
    # 4 unique clickers (usman, hira, talha, maria), 2 submitters, 3 reporters.
    assert s.clicked == 4
    assert s.submitted == 2
    assert s.reported == 3
    # maria clicked twice -> one repeat clicker.
    assert s.repeat_clickers == 1


def test_rates(sample_payload):
    s = summarize(sample_payload)
    assert abs(s.click_rate - 4 / 12) < 1e-9
    assert abs(s.submit_rate - 2 / 12) < 1e-9
    assert abs(s.report_rate - 3 / 12) < 1e-9


def test_time_to_click_positive(sample_payload):
    s = summarize(sample_payload)
    assert s.avg_time_to_click_seconds is not None
    assert s.avg_time_to_click_seconds > 0


def test_department_breakdown(sample_payload):
    s = summarize(sample_payload)
    assert s.by_department["Finance"]["total"] == 2
    assert s.by_department["Finance"]["submitted"] == 1  # usman
    assert s.by_department["Sales"]["submitted"] == 1     # talha


def test_empty_input():
    s = summarize({"name": "Empty", "results": [], "timeline": []})
    assert s.total == 0
    assert s.click_rate == 0.0
    # No clicks/submits, no reports -> perfect score.
    assert s.awareness_score == 100.0


def test_build_results_repeat_click():
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    events = [
        _ev("a@x.pk", EVENT_SENT, t0),
        _ev("a@x.pk", EVENT_CLICKED, t0.replace(minute=5)),
        _ev("a@x.pk", EVENT_CLICKED, t0.replace(minute=9)),
    ]
    results = build_results(events)
    assert len(results) == 1
    r = results[0]
    assert r.click_count == 2
    assert r.is_repeat_clicker
    assert r.first_click == t0.replace(minute=5)


def test_score_monotonicity():
    base = CampaignSummary(campaign_name="x", total=10, sent=10)
    clean = compute_awareness_score(base)

    clicked = CampaignSummary(campaign_name="x", total=10, sent=10, clicked=5)
    submitted = CampaignSummary(campaign_name="x", total=10, sent=10, clicked=5, submitted=5)

    assert clean == 100.0
    assert compute_awareness_score(clicked) < clean
    assert compute_awareness_score(submitted) < compute_awareness_score(clicked)


def test_score_reporting_helps():
    no_report = CampaignSummary(campaign_name="x", total=10, sent=10, clicked=4)
    with_report = CampaignSummary(campaign_name="x", total=10, sent=10, clicked=4, reported=5)
    assert compute_awareness_score(with_report) > compute_awareness_score(no_report)


def test_events_from_results_joins_position(sample_payload):
    events = events_from_results(sample_payload)
    finance = [e for e in events if e.email == "usman.raza@internee.pk"]
    assert finance and all(e.position == "Finance" for e in finance)


def test_score_clamped_at_zero():
    s = CampaignSummary(campaign_name="x", total=10, sent=10, clicked=10, submitted=10)
    assert compute_awareness_score(s) == 0.0
