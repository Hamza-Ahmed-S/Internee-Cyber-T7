# Runbook — end-to-end simulation

This is the operational walkthrough for running an authorized awareness simulation with
`phish-aware`, from zero to a delivered report.

## 0. Prerequisites

- Python 3.11+ and the package installed (`pip install -e ".[dev]"`).
- Docker (for the local GoPhish server) — or access to an existing GoPhish instance.
- **Written authorization** from an accountable owner (see [AUTHORIZATION](AUTHORIZATION.md)).

## 1. Stand up GoPhish

```bash
cd deploy
docker compose up -d
docker compose logs gophish | grep -i "please login"   # initial admin password
```

Open https://localhost:3333, log in as `admin`, set a new password, and copy your **API
key** from *Account Settings*. Details in [deploy/README.md](../deploy/README.md).

## 2. Configure phish-aware

```bash
phish-aware init            # writes config.yaml, .env, authorization.yaml
```

- Put your API key in `.env` as `GOPHISH_API_KEY=...`.
- Set a random `PHISH_AWARE_SALT` in `.env` (used to pseudonymize people in reports).
- Confirm connectivity:

```bash
phish-aware deploy-check
# OK: connected to GoPhish. 0 existing campaign(s).
```

## 3. Prepare the campaign

1. Choose a template from `assets/templates/` (or write one — keep red flags spottable).
2. Confirm the landing page (`assets/landing_pages/awareness_training.html`) — keep
   *Capture Passwords* OFF.
3. Build your recipient CSV (`email,first_name,last_name,position`) — **only in-scope
   addresses**. Keep it out of git (it's `*.targets.csv` ignored by default).
4. Edit `assets/campaigns/sample_campaign.yaml` (or copy it): set `url` to your GoPhish
   phishing server, SMTP details, and point `group.targets` at your CSV.

## 4. Get sign-off and validate

Complete `authorization.yaml` (`authorized: true`, approver, expiry, `allowed_domains`).
Then dry-run the gate — no email is sent:

```bash
phish-aware validate assets/campaigns/sample_campaign.yaml
# OK: campaign '...' is authorized to target ['internee.pk'].
```

If it says `NOT AUTHORIZED`, fix the authorization record — do not bypass it.

## 5. Launch

```bash
phish-aware run assets/campaigns/sample_campaign.yaml
# Launched campaign '...' (id=7).
#   created: group:..., template:..., page:..., smtp:...
```

The orchestrator is idempotent: re-running reuses resources whose names already exist.

## 6. Collect results & report

Give recipients time to interact, then:

```bash
phish-aware fetch 7
# Wrote awareness report: reports/..._awareness_report.md
```

The report includes the engagement funnel, the awareness score, a per-department
breakdown, and prioritized recommendations. (To re-render from a saved GoPhish results
JSON without the server, use `phish-aware report results.json --out reports`.)

## 7. Debrief

- Share **aggregate** findings; never single people out.
- Send targeted micro-training to clickers; re-test in ~30 days.
- Publicly thank employees who reported the email.

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `GOPHISH_API_KEY is not set` | Export it in `.env` or your shell (from Account Settings). |
| `FAILED to reach GoPhish` | Server not up, wrong `gophish_url`, or TLS — keep `verify_tls: false` for the self-signed admin cert. |
| `NOT AUTHORIZED` | Authorization record incomplete/expired/out-of-scope. See AUTHORIZATION.md. |
| Garbled report in terminal | Legacy console code page; reports are UTF-8. Use `--out` to write a file, or a UTF-8 terminal. |
