"""Exercise the optional HTTP API through the standard-library ADPClient.

Start the service first (see README.md), then set ADP_API_URL and optionally
ADP_API_KEY. Document paths passed to ``submit`` must exist on the API server
under one of its configured ``--allowed-root`` directories.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from typing import Any

from automated_document_parser import ADPClient, ADPClientError


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url",
        default=os.getenv("ADP_API_URL", "http://127.0.0.1:8000"),
        help="API base URL (default: ADP_API_URL or http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("ADP_API_KEY"),
        help="API key (default: ADP_API_KEY environment variable)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    submit = commands.add_parser("submit", help="Submit a server-side document path")
    submit.add_argument("source", help="Path on the API server, not on this client")
    submit.add_argument("--idempotency-key", help="Stable key for safe client retries")

    status = commands.add_parser("status", help="Inspect one ingestion job")
    status.add_argument("job_id")

    listing = commands.add_parser("list", help="List recent jobs")
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--status", help="Optional job state filter")

    cancel = commands.add_parser("cancel", help="Cancel a queued job")
    cancel.add_argument("job_id")

    retry = commands.add_parser("retry", help="Retry a terminal failed job")
    retry.add_argument("job_id")

    search = commands.add_parser("search", help="Search indexed chunks")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=5)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    client = ADPClient(args.url, api_key=args.api_key)
    actions: dict[str, Callable[[], dict[str, Any]]] = {
        "submit": lambda: client.submit_job(
            args.source, idempotency_key=args.idempotency_key
        ),
        "status": lambda: client.get_job(args.job_id),
        "list": lambda: client.list_jobs(limit=args.limit, status=args.status),
        "cancel": lambda: client.cancel_job(args.job_id),
        "retry": lambda: client.retry_job(args.job_id),
        "search": lambda: client.search(args.query, limit=args.limit),
    }
    try:
        _print(actions[args.command]())
    except ADPClientError as exc:
        print(f"API error {exc.status_code}: {exc.detail}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"Client error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
