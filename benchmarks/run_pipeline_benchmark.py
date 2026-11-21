"""CLI entry point for local end-to-end ingestion and queue benchmarks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmarks.pipeline_benchmark import run_pipeline_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=int, default=20)
    parser.add_argument("--document-chars", type=int, default=2048)
    parser.add_argument("--queue-concurrency", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_pipeline_benchmark(
        document_count=args.documents,
        document_chars=args.document_chars,
        queue_concurrency=args.queue_concurrency,
    )
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
