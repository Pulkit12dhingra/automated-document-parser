# Release checklist

This repository is not automatically released by normal merges. A release is a deliberate, separately approved operation. The publish workflow only runs for a `v*` tag (or a manual dispatch against a tag) and refuses to publish if the tag, package version, changelog, or default-branch ancestry do not agree.

## 1. Release candidate review

- [ ] Confirm all intended feature PRs are merged into `master`.
- [ ] Confirm the working tree is clean and the candidate commit is on `master`.
- [ ] Review public API changes and compatibility notes; preserve deprecated compatibility APIs where promised.
- [ ] Confirm supported Python versions (currently 3.11–3.14) pass CI.
- [ ] Confirm all optional integrations are tested or their system/service prerequisites and limitations are documented. The Unstructured adapter uses the API client extra; do not re-enable the legacy local extra without a fresh vulnerability and resource-isolation review.
- [ ] Review `SECURITY.md`, privacy/redaction limitations, supported file types, and known extraction limitations.

## 2. Version and changelog

- [ ] Choose the release version using the project's versioning policy.
- [ ] Update `project.version` in `pyproject.toml`.
- [ ] Move the intended changes from `Unreleased` into a dated `CHANGELOG.md` heading: `## [X.Y.Z] - YYYY-MM-DD`.
- [ ] Verify README, API docs, package metadata, and examples match the release.
- [ ] Review dependency changes and optional-extra compatibility.

## 3. Quality and security gates

Run the same core checks used by CI:

```bash
uv sync --extra dev --extra docs --extra json --extra pdf-layout --extra ocr --extra pdf-images --extra pdf-unstructured --extra openai
uv run --no-sync ruff check . --exclude '*.ipynb'
uv run --no-sync ruff format --check
uv run --no-sync python -m pytest --cov --cov-branch --cov-fail-under=85
uv run --no-sync sphinx-build -b html -W --keep-going docs /tmp/adp-release-docs
uv run --no-sync python -m build
uv run --no-sync python -m twine check dist/*
```

- [ ] Run the scheduled dependency audit and confirm no unreviewed advisories remain across all extras.
- [ ] Review any ignored/advisory exceptions with an owner, rationale, scope, and expiry date; do not blanket-ignore vulnerabilities.
- [ ] Download and retain the CycloneDX SBOM artifacts from the all-extras audit matrix for the supported Python versions.
- [ ] Generate and retain an SBOM for the exact release artifacts if required by the distribution environment.
- [ ] Smoke-test installation from the built wheel in a clean environment.
- [ ] Review licenses and notices for optional backends and transitive dependencies.

## 4. Publish configuration

Before the first release, configure a PyPI Trusted Publisher for this GitHub repository and the `pypi` environment. The workflow uses OIDC trusted publishing; it does not require a long-lived PyPI API token. Protect the `pypi` environment with the repository's required reviewers and branch/tag policy where available.

- [ ] Verify the trusted publisher repository, workflow filename (`publish.yml`), and environment (`pypi`) match the workflow.
- [ ] Verify GitHub Release and PyPI project permissions.
- [ ] Confirm the release tag points to the reviewed commit on `master`.
- [ ] Obtain explicit release approval before creating/pushing the `vX.Y.Z` tag or manually dispatching the workflow against that tag.

## 5. Post-release verification

- [ ] Confirm the PyPI version and artifact hashes match the reviewed build.
- [ ] Install the published package in a clean environment and run import/loader smoke tests.
- [ ] Confirm GitHub Release notes, wheel, sdist, and documentation links.
- [ ] Monitor issues and CI; document any regression and mitigation.
- [ ] If a release is defective, follow the package index's yank guidance and publish a corrected patch version rather than silently replacing artifacts.

## Current release status

- Current package version: `0.2.0`.
- Changelog status: unreleased.
- No release tag should be created until the release checklist is completed and explicit approval is obtained.
