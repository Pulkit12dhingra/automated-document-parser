"""Contract tests for the public command-line interface."""

from __future__ import annotations

import json

from automated_document_parser.cli import _build_embedder, build_parser, main


def test_cli_exposes_expected_commands():
    parser = build_parser()
    assert parser.prog == "adp"
    assert {action.dest for action in parser._actions} >= {"command"}


def test_inspect_prints_structured_document_json(tmp_path, capsys):
    source = tmp_path / "note.txt"
    source.write_text("Invoice number: INV-204", encoding="utf-8")

    assert main(["inspect", str(source)]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["source"] == str(source.resolve())
    assert "INV-204" in payload["content"]
    assert payload["elements"]


def test_ingest_and_search_persist_across_cli_invocations(tmp_path, capsys):
    source = tmp_path / "invoice.txt"
    source.write_text(
        "TAX INVOICE\nInvoice Number: INV-100\nTotal payment due: 500 USD",
        encoding="utf-8",
    )
    database = tmp_path / "index" / "documents.sqlite3"

    assert main(["ingest", str(source), "--database", str(database)]) == 0
    ingest_payload = json.loads(capsys.readouterr().out)
    assert ingest_payload["succeeded"] == 1
    assert ingest_payload["failed"] == 0
    assert ingest_payload["results"][0]["stored_chunks"] > 0
    assert database.is_file()

    assert main(["search", "invoice payment", "--database", str(database)]) == 0
    search_payload = json.loads(capsys.readouterr().out)
    assert search_payload["count"] > 0
    assert "INV-100" in search_payload["results"][0]["content"]


def test_ingest_reports_individual_failures_and_returns_nonzero(tmp_path, capsys):
    source = tmp_path / "valid.txt"
    source.write_text("A valid invoice document.", encoding="utf-8")
    missing = tmp_path / "missing.txt"
    database = tmp_path / "index.sqlite3"

    assert main(["ingest", str(source), str(missing), "--database", str(database)]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["succeeded"] == 1
    assert payload["failed"] == 1
    assert payload["failures"][0]["error_type"] == "FileNotFoundError"


def test_search_missing_database_is_reported(tmp_path, capsys):
    missing = tmp_path / "missing.sqlite3"

    assert main(["search", "invoice", "--database", str(missing)]) == 1
    assert "Index database does not exist" in capsys.readouterr().err


def test_openai_compatible_cli_requires_credentials_or_base_url(tmp_path, capsys):
    source = tmp_path / "note.txt"
    source.write_text("A document.", encoding="utf-8")
    database = tmp_path / "index.sqlite3"

    assert (
        main(
            [
                "ingest",
                str(source),
                "--database",
                str(database),
                "--embedding-backend",
                "openai-compatible",
                "--embedding-api-key-env",
                "ADP_TEST_MISSING_KEY",
            ]
        )
        == 1
    )
    assert "Set ADP_TEST_MISSING_KEY" in capsys.readouterr().err


def test_serve_requires_api_key_when_binding_to_network(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ADP_TEST_API_KEY", raising=False)
    root = tmp_path / "documents"
    root.mkdir()

    assert (
        main(
            [
                "serve",
                "--host",
                "0.0.0.0",
                "--allowed-root",
                str(root),
                "--api-key-env",
                "ADP_TEST_API_KEY",
            ]
        )
        == 1
    )
    assert (
        "network-accessible API deployments require an API key"
        in capsys.readouterr().err
    )


def test_openai_compatible_local_endpoint_uses_placeholder_key():
    args = build_parser().parse_args(
        [
            "ingest",
            "document.txt",
            "--embedding-backend",
            "openai-compatible",
            "--embedding-base-url",
            "http://localhost:11434/v1",
        ]
    )
    embedder = _build_embedder(args)
    assert embedder.client.api_key == "not-needed"


def test_all_cli_commands_accept_configurable_log_levels():
    parser = build_parser()
    cases = [
        ["inspect", "document.txt", "--log-level", "debug"],
        ["ingest", "document.txt", "--log-level", "warning"],
        ["search", "invoice", "--log-level", "error"],
        ["serve", "--allowed-root", ".", "--log-level", "critical"],
    ]
    for arguments in cases:
        parsed = parser.parse_args(arguments)
        assert parsed.log_level in {"debug", "warning", "error", "critical"}


def test_backup_and_restore_cli_round_trip(tmp_path, capsys):
    from automated_document_parser.jobs import SQLiteJobStore
    from automated_document_parser.retrieval import SQLiteVectorStore

    index = tmp_path / "index.sqlite3"
    jobs = tmp_path / "jobs.sqlite3"
    with SQLiteVectorStore(index), SQLiteJobStore(jobs) as job_store:
        job = job_store.enqueue("/docs/cli.txt")
    backup_root = tmp_path / "backups"
    assert (
        main(
            [
                "backup",
                "--database",
                str(index),
                "--jobs-database",
                str(jobs),
                "--destination",
                str(backup_root),
            ]
        )
        == 0
    )
    backup_payload = json.loads(capsys.readouterr().out)
    assert backup_payload["databases"] == ["index", "jobs"]

    target = tmp_path / "restored"
    assert main(["restore", backup_payload["backup"], "--target-dir", str(target)]) == 0
    restore_payload = json.loads(capsys.readouterr().out)
    assert set(restore_payload["databases"]) == {"index", "jobs"}
    with SQLiteJobStore(target / "jobs.sqlite3") as restored_jobs:
        assert restored_jobs.get(job.id) is not None


def test_restore_cli_refuses_existing_target(tmp_path, capsys):
    from automated_document_parser.jobs import SQLiteJobStore

    jobs = tmp_path / "jobs.sqlite3"
    with SQLiteJobStore(jobs):
        pass
    assert (
        main(
            [
                "backup",
                "--database",
                str(tmp_path / "missing.sqlite3"),
                "--jobs-database",
                str(jobs),
                "--destination",
                str(tmp_path / "backups"),
            ]
        )
        == 0
    )
    backup = json.loads(capsys.readouterr().out)["backup"]
    target = tmp_path / "existing"
    target.mkdir()
    assert main(["restore", backup, "--target-dir", str(target)]) == 1
    assert "refusing to overwrite" in capsys.readouterr().err


def test_serve_cli_exposes_rate_limit_configuration():
    args = build_parser().parse_args(
        [
            "serve",
            "--allowed-root",
            ".",
            "--rate-limit-requests",
            "60",
            "--rate-limit-window-seconds",
            "30",
            "--rate-limit-max-clients",
            "500",
        ]
    )
    assert args.rate_limit_requests == 60
    assert args.rate_limit_window_seconds == 30
    assert args.rate_limit_max_clients == 500


def test_serve_cli_exposes_retry_configuration():
    args = build_parser().parse_args(
        [
            "serve",
            "--allowed-root",
            ".",
            "--max-job-attempts",
            "5",
            "--retry-base-delay",
            "2",
            "--retry-max-delay",
            "20",
            "--retry-jitter-fraction",
            "0.3",
        ]
    )
    assert args.max_job_attempts == 5
    assert args.retry_base_delay == 2
    assert args.retry_max_delay == 20
    assert args.retry_jitter_fraction == 0.3


def test_log_format_option_is_available_on_serve_command():
    args = build_parser().parse_args(
        ["serve", "--allowed-root", ".", "--log-format", "human"]
    )
    assert args.log_format == "human"
