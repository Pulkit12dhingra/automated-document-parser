"""Public API and release metadata contract tests."""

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


def test_unreleased_changelog_has_a_versioned_release_section():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{parser.__version__}] - Unreleased" in changelog
