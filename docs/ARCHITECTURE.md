# Architecture

`phish-aware` is layered so that the **pure logic** (analytics, reporting, authorization)
is isolated from **I/O** (the GoPhish network client, the filesystem). This keeps the core
fully unit-testable without a server and makes each module easy to reason about.

## Module map

| Module | Responsibility | Depends on | I/O? |
|---|---|---|---|
| `models.py` | Domain dataclasses + GoPhish (de)serialization helpers | — | none |
| `config.py` | Load `config.yaml` + env secrets | `yaml` | reads files/env |
| `guardrails.py` | Authorization gate + PII pseudonymization | `models` | reads `authorization.yaml` |
| `client.py` | Thin GoPhish REST client with retries | `requests`, `models` | **network** |
| `campaign_spec.py` | Parse a `CampaignSpec` from YAML (+ CSV targets) | `models`, `yaml` | reads files |
| `orchestrator.py` | Create resources + launch (idempotent), gated | `client`, `guardrails` | via client |
| `analytics.py` | events → metrics + awareness score | `models` | **none (pure)** |
| `report.py` | metrics → Markdown via Jinja2 | `models`, `jinja2` | writes report |
| `cli.py` | argparse front-end wiring it together | all of the above | stdout/files |

## Data flow

```
              authorization.yaml                config.yaml + env
                     │                                  │
                     ▼                                  ▼
campaign.yaml ─▶ campaign_spec.load ─▶ CampaignSpec   Config ─▶ GophishClient
                                          │                          │
                                          ▼                          │
                            guardrails.assert_authorized             │
                                          │ (raises if not OK)        │
                                          ▼                          ▼
                                   orchestrator.launch ───────▶ GoPhish (create + send)
                                                                     │
   recipients interact  ───────────────────────────────────────────┤
                                                                     ▼
                                                   client.get_campaign_results
                                                                     │
                                                                     ▼
                                  analytics.summarize ─▶ CampaignSummary ─▶ report.render_markdown
                                                                                     │
                                                                                     ▼
                                                                          reports/<campaign>.md
```

The `demo` path enters at `analytics.summarize` using bundled `data/sample_results.json`,
so it exercises everything from analytics onward with no network.

## Design decisions

- **Pure analytics/report.** `analytics.summarize` accepts either a raw GoPhish payload or
  a list of `Event`. No network, no clock dependence except an injectable `generated_at`.
  This is why the metrics and the awareness score are trivially testable.
- **Authorization in code, not docs.** The gate is a function the orchestrator must call;
  there is no launch path that skips it. Out-of-scope domains are rejected by comparing the
  spec's target domains against `allowed_domains`.
- **Idempotent orchestration.** Resources (group/template/page/SMTP) are matched by name;
  re-running a campaign spec reuses them instead of creating duplicates in GoPhish.
- **Privacy by default.** `redact_email` produces a stable, salted, non-reversible
  pseudonym, so a person can be correlated across events without exposing identity.
- **No-dependency `.env` loader.** A tiny loader avoids a hard `python-dotenv` dependency.
- **Awareness score is documented in the report** so stakeholders aren't handed a black box:
  `100 − (30·click_rate + 70·submit_rate) + 20·report_rate`, clamped to 0–100.

## Testing strategy

- `analytics`, `guardrails`, `report`, `config`, `campaign_spec` — pure unit tests.
- `client` — a `FakeSession` records requests and returns queued responses; verifies URLs,
  headers, payloads, and retry/no-retry behavior without touching the network.
- `orchestrator` — a `FakeClient` verifies create-vs-reuse logic and the gate.
- End-to-end smoke: `phish-aware demo` renders a non-empty report from sample data.
