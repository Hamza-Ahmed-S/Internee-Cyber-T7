# phish-aware — GoPhish Security Awareness Toolkit (Design)

**Date:** 2026-06-13
**Status:** Approved
**Author:** Internee.pk Security Team (internship Task 7)

## 1. Purpose

Educate Internee.pk's team on identifying and avoiding phishing attacks by running
**authorized** phishing-awareness simulations through [GoPhish](https://getgophish.com/),
analyzing how recipients interact, and producing a remediation-focused security
awareness report.

This is **defensive / training tooling**, not an attack tool. It is built so that it
runs end-to-end against a real GoPhish server *or* against bundled synthetic data, so
the whole analytics → report pipeline is demonstrable with zero infrastructure.

## 2. Non-goals / hard ethical constraints

- It will **never** harvest or persist real credentials. The training landing page records
  only that a *submit event* occurred and immediately shows a "spot the phish" lesson.
- It will **refuse to launch** a live campaign unless a signed-off `authorization.yaml`
  exists with `authorized: true`, a named approver, and an explicit target scope.
- Reports redact individual identities by default (aggregate metrics + salted-hash IDs).
- No detection-evasion features. Templates are deliberately *teachable* (they contain
  spottable red flags), not maximally deceptive.

## 3. Architecture

Layered so analytics and reporting are pure and fully unit-testable without any network.

```
src/phish_aware/
  __init__.py
  models.py          # Frozen dataclasses: Group, Target, Template, Page,
                     # SendingProfile, CampaignSpec, Event, Result, CampaignSummary
  config.py          # Loads config.yaml + env (GOPHISH_URL/GOPHISH_API_KEY); validation
  guardrails.py      # Authorization gate + PII redaction (salted hashing)
  client.py          # Thin GoPhish REST API wrapper (requests + retry/backoff)
  orchestrator.py    # Builds & launches a campaign from a CampaignSpec (idempotent)
  analytics.py       # Pure functions: events -> metrics
  report.py          # Renders metrics -> Markdown via Jinja2
  cli.py             # `phish-aware` CLI
assets/
  templates/         # Training phishing email templates (.html) with embedded red flags
  landing_pages/     # Educational landing pages (training-on-submit)
  data/sample_results.json   # Synthetic campaign results for offline demo
deploy/
  docker-compose.yml, .env.example
docs/
  AUTHORIZATION.md, ETHICS.md, RUNBOOK.md, ARCHITECTURE.md
tests/
```

### Module responsibilities

- **models.py** — pure data. No I/O. Defines the wire/domain shapes and a couple of
  derived helpers (e.g. `Result.is_clicker`).
- **config.py** — load + validate `config.yaml`, overlay env vars for secrets. Fails loud
  on missing API key when a live operation is requested.
- **guardrails.py** — `assert_authorized(spec, auth)` raises `AuthorizationError` unless the
  authorization record is valid, unexpired, and covers the campaign's target domain.
  `redact_email(email, salt)` → stable `user-<8hex>@<domain>` pseudonym.
- **client.py** — `GophishClient` with methods for groups/templates/pages/sending-profiles/
  campaigns (create + get + results + delete). Retries idempotent GETs. Network-only; mocked in tests.
- **orchestrator.py** — turns a `CampaignSpec` into GoPhish resources and launches it.
  Idempotent: reuses resources with matching names instead of duplicating.
- **analytics.py** — pure. `summarize(results) -> CampaignSummary`: counts and rates for
  sent/opened/clicked/submitted/reported, unique time-to-first-click, repeat clickers,
  per-department breakdown, and a 0–100 awareness score.
- **report.py** — `render_markdown(summary, meta) -> str` using a Jinja2 template; includes
  an ASCII bar chart for the funnel and prioritized recommendations.
- **cli.py** — subcommands: `init`, `deploy-check`, `validate`, `run`, `fetch`, `report`, `demo`.

### Data flow

```
CampaignSpec (yaml) ─▶ guardrails.assert_authorized
                          │
                          ▼
              orchestrator.run ─▶ client (create groups/template/page/profile/campaign)
                          │
                          ▼  GoPhish sends; recipients interact
              client.get_results ─▶ analytics.summarize ─▶ report.render_markdown ─▶ report.md
```

The `demo` command skips the network entirely: it loads `sample_results.json`,
runs `analytics.summarize`, and writes a Markdown report — exercising the same code path
used in production from `analytics` onward.

## 4. Stack

Python 3.11+ (CI target; dev box runs 3.14). Deps: `requests`, `PyYAML`, `Jinja2`.
Dev: `pytest`, `ruff`. Packaging: `pyproject.toml` + `requirements.txt`, matching Task 6.

## 5. Testing

- `analytics` — pure unit tests over crafted event sets (rates, repeat clickers, score, empty input).
- `guardrails` — authorized/unauthorized/expired/out-of-scope; redaction stability.
- `client` — mocked `requests.Session`; verifies URLs, headers, payloads, retry behavior.
- `report` — snapshot-ish assertions on rendered Markdown sections.
- `config` — env overlay + validation errors.
- End-to-end: `phish-aware demo` produces a non-empty report from sample data.

## 6. Awareness score (definition)

`score = 100 - (30*click_rate + 70*submit_rate) + 20*report_rate`, clamped to [0,100],
where rates are fractions of those who were *sent* the mail. Reporting raises the score;
clicking/submitting lowers it. Weights are chosen so the worst case (everyone submitted)
bottoms out at 0. Documented in report output so it isn't a black box.
