"""Analytics for phish-aware.

Pure functions that turn a GoPhish results payload (or a list of :class:`Event`) into
per-recipient :class:`Result` rows and an aggregate :class:`CampaignSummary`. No I/O, no
network — fully unit-testable.
"""

from __future__ import annotations

from collections import defaultdict

from .models import (
    EVENT_CLICKED,
    EVENT_OPENED,
    EVENT_REPORTED,
    EVENT_SENT,
    EVENT_SUBMITTED,
    CampaignSummary,
    Event,
    Result,
)

# Weights for the awareness score. Clicking/submitting hurt; reporting helps.
# Chosen so the worst case (everyone clicked AND submitted) bottoms out at 0.
_CLICK_WEIGHT = 30.0
_SUBMIT_WEIGHT = 70.0
_REPORT_BONUS = 20.0


def events_from_results(payload: dict) -> list[Event]:
    """Extract a flat list of :class:`Event` from a GoPhish results payload.

    The ``results`` array carries each recipient's email and position; the ``timeline``
    array carries the events. We join them on email so each event knows its department.
    """
    position_by_email: dict[str, str] = {}
    for r in payload.get("results", []) or []:
        email = r.get("email", "")
        if email:
            position_by_email[email] = r.get("position", "") or ""

    events: list[Event] = []
    for raw in payload.get("timeline", []) or []:
        email = raw.get("email", "")
        events.append(Event.from_gophish(raw, position=position_by_email.get(email, "")))
    return events


def build_results(events: list[Event]) -> list[Result]:
    """Collapse events into one :class:`Result` per recipient.

    Recipients are keyed by email. The furthest stage they reached is recorded, along with
    their first click time and total click count (for repeat-clicker detection).
    """
    by_email: dict[str, Result] = {}

    def get(email: str, position: str) -> Result:
        r = by_email.get(email)
        if r is None:
            r = Result(email=email, position=position)
            by_email[email] = r
        elif position and not r.position:
            r.position = position
        return r

    for ev in events:
        if not ev.email:
            continue
        r = get(ev.email, ev.position)
        if ev.message == EVENT_SENT:
            r.sent = True
        elif ev.message == EVENT_OPENED:
            r.opened = True
        elif ev.message == EVENT_CLICKED:
            r.clicked = True
            r.click_count += 1
            if r.first_click is None or ev.time < r.first_click:
                r.first_click = ev.time
        elif ev.message == EVENT_SUBMITTED:
            r.submitted = True
        elif ev.message == EVENT_REPORTED:
            r.reported = True

    return list(by_email.values())


def _first_sent_time(events: list[Event], email: str) -> object | None:
    sent_times = [e.time for e in events if e.email == email and e.message == EVENT_SENT]
    return min(sent_times) if sent_times else None


def summarize(payload_or_events, campaign_name: str = "Campaign") -> CampaignSummary:
    """Compute an aggregate :class:`CampaignSummary`.

    Accepts either a raw GoPhish results payload (dict) or a list of :class:`Event`.
    """
    if isinstance(payload_or_events, dict):
        name = payload_or_events.get("name", campaign_name)
        events = events_from_results(payload_or_events)
    else:
        name = campaign_name
        events = list(payload_or_events)

    results = build_results(events)

    summary = CampaignSummary(campaign_name=name, total=len(results))
    summary.sent = sum(1 for r in results if r.sent)
    summary.opened = sum(1 for r in results if r.opened)
    summary.clicked = sum(1 for r in results if r.clicked)
    summary.submitted = sum(1 for r in results if r.submitted)
    summary.reported = sum(1 for r in results if r.reported)
    summary.repeat_clickers = sum(1 for r in results if r.is_repeat_clicker)

    # Average time-to-first-click, measured from each clicker's own send time.
    deltas: list[float] = []
    for r in results:
        if r.clicked and r.first_click is not None:
            sent_time = _first_sent_time(events, r.email)
            if sent_time is not None:
                delta = (r.first_click - sent_time).total_seconds()
                if delta >= 0:
                    deltas.append(delta)
    summary.avg_time_to_click_seconds = (sum(deltas) / len(deltas)) if deltas else None

    # Per-department breakdown.
    dept: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "clicked": 0, "submitted": 0, "reported": 0}
    )
    for r in results:
        key = r.position or "Unspecified"
        dept[key]["total"] += 1
        dept[key]["clicked"] += int(r.clicked)
        dept[key]["submitted"] += int(r.submitted)
        dept[key]["reported"] += int(r.reported)
    summary.by_department = dict(dept)

    summary.awareness_score = compute_awareness_score(summary)
    return summary


def compute_awareness_score(summary: CampaignSummary) -> float:
    """Compute a 0–100 awareness score.

    ``score = 100 - (30*click_rate + 70*submit_rate) + 20*report_rate``, clamped to [0, 100].
    Higher is better: clicking/submitting lower it, reporting raises it.
    """
    raw = (
        100.0
        - (_CLICK_WEIGHT * summary.click_rate + _SUBMIT_WEIGHT * summary.submit_rate)
        + (_REPORT_BONUS * summary.report_rate)
    )
    return round(max(0.0, min(100.0, raw)), 1)
