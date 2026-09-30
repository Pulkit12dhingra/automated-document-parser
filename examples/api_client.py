"""Submit and inspect an API job using the dependency-free Python client."""

from __future__ import annotations

import os
import sys

from automated_document_parser import ADPClient, ADPClientError


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(
            "usage: python examples/api_client.py SERVER_SIDE_DOCUMENT_PATH"
        )
    client = ADPClient(
        os.getenv("ADP_API_URL", "http://127.0.0.1:8000"),
        api_key=os.getenv("ADP_API_KEY"),
    )
    try:
        job = client.submit_job(
            sys.argv[1], idempotency_key="example-client-request-001"
        )
        print(f"Submitted job: {job['id']} ({job['status']})")
        print(client.get_job(job["id"]))
    except ADPClientError as exc:
        print(f"API error {exc.status_code}: {exc.detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
