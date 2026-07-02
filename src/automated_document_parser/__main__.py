"""Allow ``python -m automated_document_parser`` execution."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
