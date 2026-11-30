"""Public API and release metadata contract tests."""

import re
import tomllib
from pathlib import Path

import automated_document_parser as parser

ROOT = Path(__file__).resolve().parents[1]


def test_all_public_exports_exist_and_are_unique():
    assert len(parser.__all__) == len(set(parser.__all__))
    assert parser.__all__
    assert all(hasattr(parser, name) for name in parser.__all__)


def test_imported_package_version_matches_project_metadata():
    with (ROOT / "pyproject.toml").open("rb") as project_file:
        project = tomllib.load(project_file)
    assert parser.__version__ == project["project"]["version"]


def test_changelog_has_a_versioned_release_section():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    heading = rf"^## \[{re.escape(parser.__version__)}\] - (?:Unreleased|\d{{4}}-\d{{2}}-\d{{2}})$"
    assert re.search(heading, changelog, re.MULTILINE)


def test_api_client_sends_authentication_and_idempotency_headers(monkeypatch):
    import json

    from automated_document_parser import ADPClient

    captured = {}

    class Response:
        status = 202

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return b'{"id":"job-1","status":"queued"}'

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("automated_document_parser.client.urlopen", fake_urlopen)
    result = ADPClient("http://localhost:8000", api_key="secret", timeout=3).submit_job(
        "/server/docs/invoice.pdf", idempotency_key="request-123"
    )
    request = captured["request"]
    assert result["id"] == "job-1"
    assert request.method == "POST"
    assert request.get_header("X-api-key") == "secret"
    assert request.get_header("Idempotency-key") == "request-123"
    assert json.loads(request.data) == {"source": "/server/docs/invoice.pdf"}
    assert captured["timeout"] == 3


def test_api_client_encodes_job_ids_and_query_parameters(monkeypatch):
    from automated_document_parser import ADPClient

    seen = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return b'{"items":[]}'

    def fake_urlopen(request, timeout):
        seen.append(request.full_url)
        return Response()

    monkeypatch.setattr("automated_document_parser.client.urlopen", fake_urlopen)
    client = ADPClient()
    client.get_job("job/id with space")
    client.list_jobs(limit=10, status="queued")
    client.search("invoice total", limit=3)
    assert seen[0].endswith("/v1/jobs/job%2Fid%20with%20space")
    assert "limit=10" in seen[1] and "status=queued" in seen[1]
    assert "q=invoice+total" in seen[2] and "limit=3" in seen[2]


def test_api_client_maps_http_errors_without_exposing_credentials(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError

    import pytest

    from automated_document_parser import ADPClient, ADPClientError

    def fail(*_args, **_kwargs):
        raise HTTPError(
            "http://localhost:8000/v1/jobs",
            401,
            "Unauthorized",
            {},
            BytesIO(b'{"detail":"Invalid or missing API key"}'),
        )

    monkeypatch.setattr("automated_document_parser.client.urlopen", fail)
    with pytest.raises(ADPClientError, match="HTTP 401") as error:
        ADPClient(api_key="top-secret").list_jobs()
    assert error.value.status_code == 401
    assert "top-secret" not in str(error.value)


def test_api_client_validates_configuration_and_query_inputs():
    import pytest

    from automated_document_parser import ADPClient

    with pytest.raises(ValueError, match="absolute http"):
        ADPClient("localhost:8000")
    with pytest.raises(ValueError, match="embedded credentials"):
        ADPClient("https://user:pass@example.com")
    with pytest.raises(ValueError, match="timeout"):
        ADPClient(timeout=float("inf"))
    with pytest.raises(ValueError, match="query"):
        ADPClient().search(" ")
