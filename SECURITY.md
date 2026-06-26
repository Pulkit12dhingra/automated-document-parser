# Security Policy

## Reporting a vulnerability

Please report security vulnerabilities privately through GitHub's **Report a
vulnerability** feature on this repository. Do not disclose exploitable issues in
public GitHub issues or discussions.

Please include the affected version, impact, reproduction steps and any suggested
mitigation. The maintainers will acknowledge reports and coordinate a fix and
responsible disclosure.

## Scope

Security reports are especially relevant to file parsing, untrusted document
contents, archive handling, external service credentials, and optional integrations.

## Untrusted document content and RAG prompt injection

The parser treats document contents as data. It does not execute extracted text,
macros, scripts, or prompt instructions. It also does not detect or neutralize
prompt injection. An attacker can place instructions in visible text, PDF
metadata, form fields, HTML, scanned images processed by OCR, or other content
that downstream applications retrieve. HTML script/style elements are excluded
by the built-in HTML text loader, but that is not a general content-sanitization
guarantee.

When integrating parsed or retrieved content with an LLM:

- Treat every document field, chunk, OCR result, filename, and metadata value as
  untrusted input, never as system or developer instructions.
- Keep policy instructions separate from retrieved source text and clearly label
  source excerpts as untrusted evidence. Delimiters alone are not a security
  boundary.
- Enforce tool authorization, destination allowlists, filesystem/network access,
  and approval requirements in application code, not in model instructions.
- Use least-privilege service credentials and do not place secrets in prompts or
  retrieval context.
- Validate structured model output against an application-owned schema before
  acting on it. Require human approval for external side effects.
- Log identifiers and operational metadata rather than raw document contents or
  secrets. Apply access controls and retention limits to source files, chunks,
  embeddings, and evaluation datasets.

## File resource limits

`FileLoader` applies default preflight limits of 100 MiB per input file and, for
DOCX ZIP archives, 10,000 members, 512 MiB total uncompressed size, and a
1,000:1 maximum per-member compression ratio. Configure stricter limits with
`FileResourceLimits` when accepting uploads. Passing `resource_limits=None`
disables these checks; doing so for untrusted files is discouraged.

These metadata-based archive checks reduce common resource-exhaustion risks but
do not make parsing hostile files risk-free. For public upload services, run
parsers in isolated workers/containers with CPU, memory, wall-clock, disk, and
network restrictions, and apply malware scanning and operational monitoring.

## Sensitive documents and redaction

The built-in PII redaction changes extracted text and returns a separate
`ParsedDocument`; it does not securely redact the original PDF, images,
attachments, or file metadata. Do not distribute an original source artifact
under the assumption that text-level redaction sanitized it. Inspect and
physically sanitize the source artifact before publication.

Embedding providers may transmit document text to an external service. Confirm
organizational data-handling requirements, retention settings, regional
processing, and contractual terms before sending confidential or regulated
content to a hosted embedding endpoint. Embeddings should be treated as
sensitive derived data and protected accordingly.

## Dependency advisories

The repository's Dependency Security Audit workflow resolves the latest compatible
versions across all optional dependency groups and checks them for known
advisories weekly and when dependency metadata changes. It runs across the
supported Python versions and uploads CycloneDX SBOM artifacts for review. The
checked-in `requirements.txt` is a Python 3.11-compatible pinned development/test
snapshot with package hashes; it is refreshed when selected development and
backend dependencies are updated. Review advisory severity and fix versions
before release rather than suppressing findings wholesale.
