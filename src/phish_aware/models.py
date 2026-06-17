"""Domain models for phish-aware.

Pure data structures with no I/O. These mirror the GoPhish wire format closely enough to
serialize to/from its REST API, while staying convenient for the analytics layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

# GoPhish event types reported on a campaign timeline. The exact strings come from GoPhish.
EVENT_SENT = "Email Sent"
EVENT_OPENED = "Email Opened"
EVENT_CLICKED = "Clicked Link"
EVENT_SUBMITTED = "Submitted Data"
EVENT_REPORTED = "Email Reported"
EVENT_ERROR = "Error"

# Ordered funnel stages, most-engaged last. Used for scoring and the report funnel chart.
FUNNEL_STAGES = (EVENT_SENT, EVENT_OPENED, EVENT_CLICKED, EVENT_SUBMITTED)


@dataclass(frozen=True)
class Target:
    """A single recipient of a simulation."""

    email: str
    first_name: str = ""
    last_name: str = ""
    position: str = ""  # used as the "department" dimension in analytics

    @property
    def domain(self) -> str:
        return self.email.split("@", 1)[1].lower() if "@" in self.email else ""

    def to_gophish(self) -> dict:
        return {
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "position": self.position,
        }


@dataclass(frozen=True)
class Group:
    """A named collection of targets (a GoPhish "group")."""

    name: str
    targets: tuple[Target, ...] = ()

    def to_gophish(self) -> dict:
        return {"name": self.name, "targets": [t.to_gophish() for t in self.targets]}


@dataclass(frozen=True)
class Template:
    """A phishing email template (training)."""

    name: str
    subject: str
    html: str
    text: str = ""

    def to_gophish(self) -> dict:
        return {
            "name": self.name,
            "subject": self.subject,
            "html": self.html,
            "text": self.text,
        }


@dataclass(frozen=True)
class Page:
    """A GoPhish landing page (training-on-submit)."""

    name: str
    html: str
    capture_credentials: bool = False  # default off: we never store real passwords
    capture_passwords: bool = False
    redirect_url: str = ""

    def to_gophish(self) -> dict:
        return {
            "name": self.name,
            "html": self.html,
            "capture_credentials": self.capture_credentials,
            "capture_passwords": self.capture_passwords,
            "redirect_url": self.redirect_url,
        }


@dataclass(frozen=True)
class SendingProfile:
    """An SMTP sending profile (a GoPhish "sending profile" / SMTP config)."""

    name: str
    from_address: str
    host: str
    username: str = ""
    password: str = ""
    ignore_cert_errors: bool = True

    def to_gophish(self) -> dict:
        return {
            "name": self.name,
            "from_address": self.from_address,
            "host": self.host,
            "username": self.username,
            "password": self.password,
            "ignore_cert_errors": self.ignore_cert_errors,
            "interface_type": "SMTP",
        }


@dataclass(frozen=True)
class CampaignSpec:
    """Declarative description of a campaign to launch.

    References resources by name; the orchestrator resolves/creates them in GoPhish.
    """

    name: str
    group: Group
    template: Template
    page: Page
    sending_profile: SendingProfile
    url: str  # the phishing link base URL recipients land on
    launch_date: str | None = None  # ISO 8601; None = launch now

    @property
    def target_domains(self) -> frozenset[str]:
        return frozenset(t.domain for t in self.group.targets if t.domain)


@dataclass(frozen=True)
class Event:
    """A single timeline event for one recipient."""

    email: str
    message: str  # one of the EVENT_* constants
    time: datetime
    position: str = ""  # department, denormalized from the target for analytics

    @staticmethod
    def parse_time(raw: str) -> datetime:
        """Parse a GoPhish RFC3339 timestamp, tolerating trailing 'Z' and fractional secs."""
        s = raw.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        # Python's fromisoformat handles offsets and fractional seconds on 3.11+.
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt

    @classmethod
    def from_gophish(cls, raw: dict, position: str = "") -> Event:
        return cls(
            email=raw.get("email", ""),
            message=raw.get("message", ""),
            time=cls.parse_time(raw.get("time", "1970-01-01T00:00:00Z")),
            position=position,
        )


@dataclass
class Result:
    """Per-recipient roll-up of their furthest engagement, derived from events."""

    email: str
    position: str = ""
    sent: bool = False
    opened: bool = False
    clicked: bool = False
    submitted: bool = False
    reported: bool = False
    first_click: datetime | None = None
    click_count: int = 0

    @property
    def is_clicker(self) -> bool:
        return self.clicked

    @property
    def is_repeat_clicker(self) -> bool:
        return self.click_count > 1


@dataclass
class CampaignSummary:
    """Aggregate metrics for a campaign — the input to the report renderer."""

    campaign_name: str
    total: int = 0
    sent: int = 0
    opened: int = 0
    clicked: int = 0
    submitted: int = 0
    reported: int = 0
    repeat_clickers: int = 0
    avg_time_to_click_seconds: float | None = None
    by_department: dict[str, dict[str, int]] = field(default_factory=dict)
    awareness_score: float = 0.0

    def _rate(self, numerator: int) -> float:
        base = self.sent or self.total
        return (numerator / base) if base else 0.0

    @property
    def open_rate(self) -> float:
        return self._rate(self.opened)

    @property
    def click_rate(self) -> float:
        return self._rate(self.clicked)

    @property
    def submit_rate(self) -> float:
        return self._rate(self.submitted)

    @property
    def report_rate(self) -> float:
        return self._rate(self.reported)
