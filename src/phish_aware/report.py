"""Markdown report rendering for phish-aware.

Turns a :class:`CampaignSummary` into a human-readable security awareness report using a
Jinja2 template. The renderer is pure (string in, string out) so it is snapshot-testable.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, StrictUndefined

from .models import CampaignSummary

_TEMPLATE_PATH = Path(__file__).with_name("report_template.md.j2")


def pct(fraction: float) -> str:
    """Format a 0–1 fraction as a percentage string."""
    return f"{fraction * 100:.1f}%"


def funnel_bar(value: int, total: int, width: int = 24) -> str:
    """Render a single ASCII bar for the engagement funnel."""
    if total <= 0:
        filled = 0
    else:
        filled = round((value / total) * width)
    return "█" * filled + "·" * (width - filled)


def humanize_duration(seconds: float | None) -> str:
    """Render a seconds duration as a compact human string."""
    if seconds is None:
        return "n/a"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s"
    minutes, secs = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m"


def recommendations(summary: CampaignSummary) -> list[str]:
    """Derive prioritized, evidence-based recommendations from the metrics."""
    recs: list[str] = []
    if summary.submit_rate > 0:
        recs.append(
            f"**Credential submission is the top risk** — {summary.submitted} "
            f"recipient(s) ({pct(summary.submit_rate)}) entered data on the landing page. "
            "Run a mandatory follow-up module on never entering credentials from email links, "
            "and enforce phishing-resistant MFA."
        )
    if summary.click_rate >= 0.30:
        recs.append(
            f"**Click rate is high ({pct(summary.click_rate)})** — schedule a short, "
            "interactive session on inspecting sender addresses and hovering links before clicking."
        )
    elif summary.click_rate > 0:
        recs.append(
            f"**Some recipients clicked ({pct(summary.click_rate)})** — send targeted "
            "micro-training to clickers and re-test in 30 days."
        )
    if summary.repeat_clickers > 0:
        recs.append(
            f"**{summary.repeat_clickers} repeat clicker(s)** opened the link more than once — "
            "prioritize these individuals for one-on-one coaching."
        )
    if summary.report_rate < 0.20:
        recs.append(
            f"**Reporting culture is weak ({pct(summary.report_rate)} reported)** — promote "
            "the 'Report Phish' button and recognize employees who report suspicious mail."
        )
    else:
        recs.append(
            f"**Good reporting behavior ({pct(summary.report_rate)} reported)** — reinforce it "
            "publicly to keep the habit strong."
        )
    # Department hotspots.
    for dept, m in summary.by_department.items():
        if m["total"] and (m["submitted"] / m["total"]) >= 0.25:
            recs.append(
                f"**Hotspot: {dept}** — {m['submitted']}/{m['total']} submitted data. "
                "Run a department-specific briefing."
            )
    if not recs:
        recs.append("No significant risks detected. Maintain the current cadence of simulations.")
    return recs


def _environment() -> Environment:
    env = Environment(undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters["pct"] = pct
    env.filters["funnel_bar"] = funnel_bar
    env.filters["duration"] = humanize_duration
    return env


def render_markdown(summary: CampaignSummary, generated_at: datetime | None = None) -> str:
    """Render the full Markdown awareness report for a campaign summary."""
    env = _environment()
    template = env.from_string(_TEMPLATE_PATH.read_text(encoding="utf-8"))
    generated_at = generated_at or datetime.now(timezone.utc)
    return template.render(
        s=summary,
        generated_at=generated_at.strftime("%Y-%m-%d %H:%M UTC"),
        recommendations=recommendations(summary),
    )


def write_report(summary: CampaignSummary, out_dir: str | Path = "reports") -> Path:
    """Render and write the report to ``out_dir``, returning the path."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in summary.campaign_name)
    path = out / f"{safe or 'campaign'}_awareness_report.md"
    path.write_text(render_markdown(summary), encoding="utf-8")
    return path
