from __future__ import annotations

from pathlib import Path
import argparse
import json
import os

from .runtime_adapter import RunRequest, run_two_agent_sequence


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a file-driven two-agent scout/reviewer sequence.")
    parser.add_argument("--config-dir", default="configs", help="Directory containing agent and target profile files.")
    parser.add_argument("--output-dir", default="runs", help="Directory for run reports, artifacts, and metrics.")
    parser.add_argument("--entity-name", required=True, help="Entity being researched, e.g. a customer, county, product, vendor, or system.")
    parser.add_argument("--target", required=True, help="Target profile key from configs/target_profiles.toml.")
    parser.add_argument("--start-url", required=True, help="Initial URL or source surface for the first agent.")
    parser.add_argument(
        "--allowed-domain",
        action="append",
        default=[],
        help="Allowed domain. Repeat this flag for multiple domains. The start URL domain is allowed automatically.",
    )
    parser.add_argument(
        "--allow-linked-domain-fetches",
        action="store_true",
        help="Allow fetching URLs outside allowed domains when they are linked from an allowed parent URL.",
    )
    parser.add_argument("--metrics-db", default=None, help="Optional SQLite database path for normalized run metrics.")
    parser.add_argument("--model", default=os.environ.get("AGENT_MODEL", "gpt-5.5"))
    parser.add_argument("--reasoning-effort", default=os.environ.get("AGENT_REASONING_EFFORT", "medium"))
    args = parser.parse_args()

    allowed = {_domain(domain) for domain in args.allowed_domain}
    allowed.discard("")
    host = _host(args.start_url)
    if host:
        allowed.add(host)
    request = RunRequest(
        entity_name=args.entity_name,
        target_key=args.target,
        start_url=args.start_url,
        allowed_domains=tuple(sorted(allowed)),
        config_dir=Path(args.config_dir),
        output_dir=Path(args.output_dir),
        model=args.model,
        reasoning_effort=args.reasoning_effort,
        allow_linked_domain_fetches=args.allow_linked_domain_fetches,
        metrics_db_path=Path(args.metrics_db) if args.metrics_db else None,
    )
    report = run_two_agent_sequence(request)
    print(json.dumps({"summary": report["summary"], "metrics": report["metrics"], "report_path": report["report_path"]}, indent=2))


def _host(url: str) -> str:
    from urllib.parse import urlparse

    return (urlparse(url).hostname or "").lower()


def _domain(value: str) -> str:
    return value.strip().lower().removeprefix("http://").removeprefix("https://").split("/")[0]


if __name__ == "__main__":
    main()
