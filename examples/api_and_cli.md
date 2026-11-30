# API, client, CLI and deployment examples

These workflows are intentionally separate from the offline Python examples.

## CLI

```bash
# Inspect one file and emit normalized JSON
uv run adp inspect examples/sample_invoice.txt

# Ingest a local corpus into a durable SQLite vector index
uv run adp ingest --database .adp/index.sqlite3 --embedder hashing examples/sample_invoice.txt

# Search the existing index
uv run adp search --database .adp/index.sqlite3 --embedder hashing "invoice total"

# Start the optional API and its worker; keep allowed roots narrow
uv run adp serve --help
uv run adp serve --database .adp/index.sqlite3 --jobs-database .adp/jobs.sqlite3 --allowed-root ./examples --host 127.0.0.1

# Verified backup and restore to a new directory
uv run adp backup --help
uv run adp restore --help
```

Check the exact options with `adp <command> --help` for the installed version.

## Python API client

Start the service first, then set:

```bash
export ADP_API_URL=http://127.0.0.1:8000
export ADP_API_KEY='use-a-secret-from-your-secret-manager'
python examples/api_client.py submit /server/allowed/root/invoice.pdf --idempotency-key invoice-42
python examples/api_client.py list
python examples/api_client.py status JOB_ID
python examples/api_client.py search "invoice total"
```

The source path is interpreted on the API server, not the client machine. The
API does not upload document bytes. Do not expose the development server
directly to the public internet; terminate TLS at a trusted reverse proxy and
apply network-level access controls.

## Docker and monitoring

```bash
docker compose up --build
docker compose --profile monitoring up --build
```

The monitoring profile provisions Prometheus and Grafana. Configure alert
receivers separately; the repository's alert rules do not send notifications
until an Alertmanager receiver is configured.

## Documentation analytics

Configure GA4 only for the static documentation build. The measurement ID is
a public site identifier, not a secret:

```bash
# Build without analytics (the default for local/PR builds)
ADP_DOCS_ANALYTICS_ENABLED=false uv run sphinx-build -W -b html docs /tmp/adp-docs

# Opt in to GA4 for the published docs site
GOOGLE_ANALYTICS_ID=G-XXXXXXXXXX ADP_DOCS_ANALYTICS_ENABLED=true \
  uv run sphinx-build -W -b html docs /tmp/adp-docs
```

The browser consent banner must be accepted before GA4 is loaded. A rejected
choice prevents analytics; no measurement ID means no banner and no tracking.
This is website analytics only; parser inputs and ingestion data are not sent
to GA4.
