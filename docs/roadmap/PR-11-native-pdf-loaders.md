# PR 11: Native local PDF backends

## Goal

Remove the LangChain Community dependency from standard local PDF parsing backends while keeping hosted/specialized integrations optional.

## Scope

- Implement PyMuPDF page extraction directly through the native `pymupdf` API, with a compatibility fallback to the `fitz` import name.
- Implement PDFium page extraction directly through `pypdfium2`.
- Preserve page-level `langchain_core` documents, source/page metadata and PDF metadata; include page dimensions for PDFium.
- Keep `langchain-community` only in the optional community, Textract and Mathpix integration groups.
- Remove `langchain-community` from the `pymupdf` and `pdfium` extras and document the dependency boundary.

## Validation

- Ruff lint and formatting.
- Full pytest suite with branch coverage threshold.
- Sphinx build with warnings treated as errors.
- Dependency resolution for combined optional extras.
- Build source distribution and wheel; validate with Twine.
- Real multi-page PDF smoke tests for PyMuPDF and PDFium.
