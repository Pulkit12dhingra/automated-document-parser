"""Automated Document Parser - Intelligent document loading for LangChain."""

from .core import DocumentParser
from .loaders import FileLoader, load_document
from .models import DocumentElement, ParsedDocument
from .processor import DocumentProcessor

__version__ = "0.2.0"
__all__ = [
    "DocumentElement",
    "DocumentParser",
    "DocumentProcessor",
    "FileLoader",
    "ParsedDocument",
    "load_document",
]
