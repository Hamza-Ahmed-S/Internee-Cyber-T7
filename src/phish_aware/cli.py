"""Command-line interface for phish-aware.

Subcommands:
    init          Scaffold config.yaml / authorization.yaml / .env from samples.
    validate      Validate config + authorization for a campaign spec (no network).
    deploy-check  Check connectivity to the configured GoPhish server.
    run           Launch a campaign from a spec file (authorization-gated).
    fetch         Pull a campaign's results and write a Markdown awareness report.
    report        Render a report from a saved GoPhish results JSON file.
    demo          Run the analytics -> report pipeline on bundled synthetic data (no network).
"""

from __future__ import annotations

import argparse
import json
import sys
from importlib import resources
from pathlib import Path

import yaml

from . import __version__
from .analytics import summarize
from .campaign_spec import load_campaign_spec
from .client import GophishClient, GophishError
from .config import load_config
from .guardrails import AuthorizationError, assert_authorized, load_authorization
from .report import render_markdown, write_report

_SAMPLE_CONFIG = """\
# phish-aware configuration. Secrets come from the environment, not this file.
gophish_url: https://localhost:3333
verify_tls: false          # GoPhish self-signs its admin cert by default
report_dir: reports
# salt: set PHISH_AWARE_SALT in the environment instead of committing it here
"""

_SAMPLE_ENV = """\
# Never commit this file. Get the API key from GoPhish > Account Settings.
GOPHISH_API_KEY=replace-with-your-gophish-api-key
PHISH_AWARE_SALT=change-me-to-a-random-secret
"""

_SAMPLE_AUTH = """\
# Authorization record — a live campaign WILL NOT launch without this.
# Have an accountable approver sign off before running any simulation.
authorized: false                 # flip to true ONLY after written approval
approver: ""                      # e.g. "Jane Doe, Head of IT Security"
organization: "Internee.pk"
reference: ""                     # ticket / email reference for the sign-off
expires: "2026-12-31"             # YYYY-MM-DD; campaigns refuse to run after this
allowed_domains:                  # only these recipient domains may be targeted
  - internee.pk
"""


def _read_sample_results() -> dict:
    """Load the bundled synthetic results payload."""
    with resources.files("phish_aware").joinpath("data/sample_results.json").open(
        "r", encoding="utf-8"
    ) as fh:
        return json.load(fh)


def cmd_init(args: argparse.Namespace) -> int:
    targets = {
        "config.yaml": _SAMPLE_CONFIG,
        ".env": _SAMPLE_ENV,
        "authorization.yaml": _SAMPLE_AUTH,
    }
    for name, content in targets.items():
        p = Path(name)
        if p.exists() and not args.force:
            print(f"skip  {name} (exists; use --force to overwrite)")
            continue
        p.write_text(content, encoding="utf-8")
        print(f"wrote {name}")
    print("\nNext: edit authorization.yaml, set GOPHISH_API_KEY in .env, then `phish-aware demo`.")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    spec = load_campaign_spec(args.spec)
    auth = load_authorization(args.auth)
    try:
        assert_authorized(spec, auth)
    except AuthorizationError as exc:
        print(f"NOT AUTHORIZED: {exc}")
        return 1
    print(f"OK: campaign '{spec.name}' is authorized to target {sorted(spec.target_domains)}.")
    print(f"    approver={auth.approver!r} expires={auth.expires} org={auth.organization!r}")
    return 0


def _client(args: argparse.Namespace) -> GophishClient:
    cfg = load_config(args.config)
    cfg.require_api()
    return GophishClient(cfg.gophish_url, cfg.api_key, verify_tls=cfg.verify_tls)


def cmd_deploy_check(args: argparse.Namespace) -> int:
    try:
        client = _client(args)
        campaigns = client.list_campaigns()
    except (GophishError, Exception) as exc:  # noqa: BLE001 - surface any failure to the user
        print(f"FAILED to reach GoPhish: {exc}")
        return 1
    print(f"OK: connected to GoPhish. {len(campaigns)} existing campaign(s).")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    from .orchestrator import Orchestrator  # local import keeps `demo` network-free

    spec = load_campaign_spec(args.spec)
    auth = load_authorization(args.auth)
    try:
        client = _client(args)
        result = Orchestrator(client).launch(spec, auth)
    except AuthorizationError as exc:
        print(f"REFUSED: {exc}")
        return 1
    except GophishError as exc:
        print(f"GoPhish error: {exc}")
        return 1
    print(f"Launched campaign '{result.name}' (id={result.campaign_id}).")
    if result.created_resources:
        print(f"  created: {', '.join(result.created_resources)}")
    if result.reused_resources:
        print(f"  reused:  {', '.join(result.reused_resources)}")
    print(f"\nWhen recipients have interacted, run: phish-aware fetch {result.campaign_id}")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    try:
        client = _client(args)
        payload = client.get_campaign_results(args.campaign_id)
    except (GophishError, Exception) as exc:  # noqa: BLE001
        print(f"FAILED to fetch results: {exc}")
        return 1
    summary = summarize(payload)
    path = write_report(summary, args.out or cfg.report_dir)
    print(f"Wrote awareness report: {path}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    payload = json.loads(Path(args.results).read_text(encoding="utf-8"))
    summary = summarize(payload, campaign_name=args.name or "Campaign")
    if args.out:
        path = write_report(summary, args.out)
        print(f"Wrote awareness report: {path}")
    else:
        print(render_markdown(summary))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    payload = _read_sample_results()
    summary = summarize(payload)
    if args.out:
        path = write_report(summary, args.out)
        print(f"Wrote demo awareness report: {path}")
        print(f"Awareness score: {summary.awareness_score}/100 "
              f"(sent={summary.sent} clicked={summary.clicked} submitted={summary.submitted})")
    else:
        print(render_markdown(summary))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="phish-aware",
        description="Authorized GoPhish security-awareness simulation toolkit for Internee.pk.",
    )
    p.add_argument("--version", action="version", version=f"phish-aware {__version__}")
    p.add_argument("--config", default="config.yaml", help="path to config.yaml")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("init", help="scaffold config/authorization/.env samples")
    sp.add_argument("--force", action="store_true", help="overwrite existing files")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("validate", help="validate authorization for a campaign spec")
    sp.add_argument("spec", help="path to a campaign spec YAML")
    sp.add_argument("--auth", default="authorization.yaml")
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("deploy-check", help="check connectivity to GoPhish")
    sp.set_defaults(func=cmd_deploy_check)

    sp = sub.add_parser("run", help="launch a campaign (authorization-gated)")
    sp.add_argument("spec", help="path to a campaign spec YAML")
    sp.add_argument("--auth", default="authorization.yaml")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("fetch", help="pull campaign results and write a report")
    sp.add_argument("campaign_id", type=int)
    sp.add_argument("--out", help="output directory (default: config.report_dir)")
    sp.set_defaults(func=cmd_fetch)

    sp = sub.add_parser("report", help="render a report from a saved results JSON")
    sp.add_argument("results", help="path to a GoPhish results JSON file")
    sp.add_argument("--name", help="campaign name override")
    sp.add_argument("--out", help="output directory (default: print to stdout)")
    sp.set_defaults(func=cmd_report)

    sp = sub.add_parser("demo", help="run analytics+report on bundled synthetic data")
    sp.add_argument("--out", help="output directory (default: print to stdout)")
    sp.set_defaults(func=cmd_demo)

    return p


def main(argv: list[str] | None = None) -> int:
    # Reports contain box-drawing characters; ensure stdout can print them on Windows
    # consoles that default to a legacy code page (cp1252).
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        pass
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
