# phish-aware

**A GoPhish-based security awareness simulation toolkit for Internee.pk.**

`phish-aware` helps an internal security team run **authorized** phishing-awareness
simulations, analyze how recipients interact, and generate a remediation-focused
**security awareness report** — so employees learn to recognize and report real phishing.

This is **defensive, educational tooling**. It is built around hard guardrails (see
[ETHICS](docs/ETHICS.md)): it never stores real credentials and refuses to launch a live
campaign without signed-off authorization.

> Task 7 deliverable — educate Internee.pk's team on identifying and avoiding phishing
> attacks using open-source [GoPhish](https://getgophish.com/).

---

## What it does

| Capability | How |
|---|---|
| **Stand up GoPhish** | One-command local server via [`deploy/docker-compose.yml`](deploy/README.md) |
| **Design training emails** | Curated, *teachable* phishing templates in [`assets/templates/`](assets/templates) |
| **Educational landing page** | "Training-on-submit" page that teaches the moment someone falls for it |
| **Orchestrate campaigns** | Declarative YAML spec → groups, template, page, SMTP, campaign — idempotent |
| **Authorization gate** | Campaigns refuse to launch without a valid, in-scope, signed-off `authorization.yaml` |
| **Analyze interactions** | Open / click / submit / report rates, repeat clickers, time-to-click, per-department |
| **Generate a report** | Markdown awareness report with an engagement funnel, score, and prioritized actions |
| **Run with zero infra** | `phish-aware demo` exercises the full analytics→report pipeline on synthetic data |

## Quick start (no infrastructure — for grading/demo)

```bash
python -m venv .venv && . .venv/Scripts/activate    # Windows
# source .venv/bin/activate                          # macOS/Linux
pip install -e ".[dev]"

phish-aware demo                    # print a sample awareness report
phish-aware demo --out reports      # ...or write it to reports/
pytest                              # 44 tests
```

`phish-aware demo` runs the same analytics and reporting code used in production against
bundled synthetic results — no GoPhish server required.

## Full workflow (against a real GoPhish server)

```bash
# 1. Stand up GoPhish locally (see deploy/README.md for the admin password + API key)
cd deploy && docker compose up -d && cd ..

# 2. Scaffold local config; put your API key in .env, get sign-off in authorization.yaml
phish-aware init
phish-aware deploy-check

# 3. Validate authorization for a campaign spec (no network, no sending)
phish-aware validate assets/campaigns/sample_campaign.yaml

# 4. Launch (authorization-gated) and, once recipients interact, build the report
phish-aware run   assets/campaigns/sample_campaign.yaml
phish-aware fetch <campaign_id>
```

See the [RUNBOOK](docs/RUNBOOK.md) for the operational end-to-end.

## CLI

| Command | Purpose |
|---|---|
| `phish-aware init` | Scaffold `config.yaml`, `.env`, `authorization.yaml` |
| `phish-aware validate <spec>` | Check authorization for a campaign spec (offline) |
| `phish-aware deploy-check` | Verify connectivity to the GoPhish API |
| `phish-aware run <spec>` | Launch a campaign (authorization-gated) |
| `phish-aware fetch <id>` | Pull results and write an awareness report |
| `phish-aware report <results.json>` | Render a report from a saved results file |
| `phish-aware demo` | Run analytics+report on bundled synthetic data |

## Architecture

```
src/phish_aware/
  models.py         # Pure dataclasses (Group, Target, Template, Page, Event, CampaignSummary)
  config.py         # config.yaml + env (secrets) loading
  guardrails.py     # Authorization gate + PII pseudonymization  ← ethical spine
  client.py         # Thin GoPhish REST client (requests, retries)
  campaign_spec.py  # Load a CampaignSpec from YAML (+ CSV targets)
  orchestrator.py   # Build resources + launch (idempotent), gated by guardrails
  analytics.py      # PURE: events → metrics + awareness score
  report.py         # metrics → Markdown (Jinja2)
  cli.py            # argparse CLI
assets/             # email templates, landing page, sample campaign + targets
deploy/             # docker-compose for local GoPhish
docs/               # ETHICS, AUTHORIZATION, RUNBOOK, ARCHITECTURE
tests/              # pytest (analytics, guardrails, client, report, config, spec)
```

The network layer (`client`) is isolated so `analytics` and `report` are pure and fully
unit-tested. See [ARCHITECTURE](docs/ARCHITECTURE.md).

## Ethics & authorization

Read [docs/ETHICS.md](docs/ETHICS.md) and [docs/AUTHORIZATION.md](docs/AUTHORIZATION.md)
**before** running any live simulation. In short:

- Get **written sign-off** from an accountable approver; record it in `authorization.yaml`.
- Only target **domains you are authorized to test** (the gate enforces this).
- **Never capture real passwords.** The landing page is educational and stores nothing.
- Treat results as sensitive: reports pseudonymize individuals and report aggregates.

## License

MIT.
