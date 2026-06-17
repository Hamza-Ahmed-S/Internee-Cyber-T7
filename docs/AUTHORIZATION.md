# Authorization

A live `phish-aware` campaign **will not launch** without a valid authorization record.
This is enforced in code (`guardrails.assert_authorized`), not just by policy.

## The `authorization.yaml` file

`phish-aware init` writes a template. An accountable approver must complete and sign off
on it before any campaign runs. It is git-ignored — never commit a real one.

```yaml
authorized: true                       # MUST be true; defaults to false
approver: "Jane Doe, Head of IT Security"
organization: "Internee.pk"
reference: "JIRA SEC-1234 / email 2026-06-10"   # where the sign-off lives
expires: "2026-12-31"                  # YYYY-MM-DD; campaigns refuse to run after this
allowed_domains:                       # only these recipient domains may be targeted
  - internee.pk
```

## What the gate checks

`assert_authorized(spec, auth)` raises `AuthorizationError` unless **all** hold:

| Check | Failure message |
|---|---|
| `authorized: true` | "authorization record has authorized=false" |
| `approver` is non-empty | "no approver named" |
| `expires` is today or later | "authorization expired on …" |
| `allowed_domains` is non-empty | "lists no allowed_domains" |
| every target domain ∈ `allowed_domains` | "targets domains outside the authorized scope" |

You can dry-run the gate with no network and no email sending:

```bash
phish-aware validate assets/campaigns/sample_campaign.yaml
```

## Suggested sign-off process

1. Security team drafts the simulation plan (audience, theme, timing, success metrics).
2. Accountable owner reviews and approves in writing (ticket or email).
3. Record the approval reference in `authorization.yaml` and set `authorized: true`.
4. Set a realistic `expires` date so stale approvals can't be reused indefinitely.
5. Run `phish-aware validate` to confirm scope before launching.

## Consent & communication template (excerpt)

> As part of our ongoing security program, Internee.pk periodically runs **simulated**
> phishing exercises to help us all practice spotting suspicious email. These are
> training exercises — **no disciplinary action** results from interacting with one. If
> you spot a suspicious email (simulated or real), please report it via the *Report Phish*
> button or to security@internee.pk. Thank you for helping keep us safe.
