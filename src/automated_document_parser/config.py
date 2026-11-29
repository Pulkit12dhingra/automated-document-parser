"""Configuration and mappings for document loaders."""

# Supported file extensions mapped to their loader types
FILE_EXTENSION_MAPPING: dict[str, str] = {
    # Text files
    ".txt": "text",
    ".md": "text",
    ".markdown": "text",
    # PDF files
    ".pdf": "pdf",
    # CSV files
    ".csv": "csv",
    # JSON files
    ".json": "json",
    # Word documents
    ".docx": "docx",
    # HTML files
    ".html": "html",
    ".htm": "html",
}

# File extensions that support different loaders
SUPPORTED_EXTENSIONS: list[str] = list(FILE_EXTENSION_MAPPING.keys())

# Default encoding for text files
DEFAULT_ENCODING: str = "utf-8"

# PDF loader methods
PDF_LOADER_METHODS = [
    "pypdf",
    "unstructured",
    "amazon_textract",
    "mathpix",
    "pdfplumber",
    "pdfplumber-layout",
    "pypdfium2",
    "pymupdf",
    "pymupdf4llm",
    "opendataloader",
]
DEFAULT_PDF_LOADER_METHOD = "pypdf"

# Loader-specific configurations
LOADER_CONFIG: dict[str, dict] = {
    "pdf": {
        "extract_images": False,
        "default_method": DEFAULT_PDF_LOADER_METHOD,
        "pypdf": {
            "extract_images": False,
        },
        "unstructured": {
            "requires_api_key": True,
            "env_var": "UNSTRUCTURED_API_KEY",
        },
        "amazon_textract": {
            "requires_boto3": True,
            "default_region": "us-east-2",
        },
        "mathpix": {
            "requires_api_key": True,
            "env_var": "MATHPIX_API_KEY",
        },
        "pdfplumber": {
            "extract_images": False,
        },
        "pdfplumber-layout": {
            "extract_tables": True,
            "detect_headings": True,
        },
        "pypdfium2": {
            "extract_images": False,
        },
        "pymupdf": {
            "extract_images": False,
        },
        "pymupdf4llm": {
            "extract_images": False,
        },
        "opendataloader": {
            "default_format": "text",
        },
    },
    "csv": {
        "encoding": DEFAULT_ENCODING,
    },
    "text": {
        "encoding": DEFAULT_ENCODING,
        "autodetect_encoding": True,
    },
}
