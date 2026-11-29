"""CLI entry point for the sample retrieval benchmark."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmarks.retrieval_benchmark import DEFAULT_DATASET, run_benchmark_file


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--rrf-k", type=int, default=60)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    result = run_benchmark_file(args.dataset, k=args.k, rrf_k=args.rrf_k)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
