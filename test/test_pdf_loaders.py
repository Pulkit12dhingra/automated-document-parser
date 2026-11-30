"""Test PDF loader submodule."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from langchain_core.documents import Document

from automated_document_parser.loaders.pdf_load import (
    BasePDFLoader,
    PDFLoader,
    load_pdf,
)
from automated_document_parser.loaders.pdf_load.mathpix_loader import (
    MathpixPDFLoader,
)
from automated_document_parser.loaders.pdf_load.opendataloader_loader import (
    OpenDataLoaderPDFLoader,
)
from automated_document_parser.loaders.pdf_load.pdfplumber_loader import (
    PDFPlumberLoader,
)
from automated_document_parser.loaders.pdf_load.pymupdf4llm_loader import (
    PyMuPDF4LLMLoader,
)
from automated_document_parser.loaders.pdf_load.pymupdf_loader import PyMuPDFLoader
from automated_document_parser.loaders.pdf_load.pypdf_loader import PyPDFLoaderImpl
from automated_document_parser.loaders.pdf_load.pypdfium2_loader import (
    PyPDFium2Loader,
)
from automated_document_parser.loaders.pdf_load.textract_loader import (
    AmazonTextractPDFLoader,
)
from automated_document_parser.loaders.pdf_load.unstructured_loader import (
    UnstructuredPDFLoader,
)

# Check for optional dependencies
HAS_UNSTRUCTURED = importlib.util.find_spec("langchain_unstructured") is not None
HAS_BOTO3 = importlib.util.find_spec("boto3") is not None


class TestBasePDFLoader:
    """Test the BasePDFLoader abstract class."""

    def test_cannot_instantiate_abstract_class(self):
        """BasePDFLoader cannot be instantiated directly."""
        with pytest.raises(TypeError):
            BasePDFLoader("test.pdf")

    def test_custom_loader_must_implement_load(self):
        """Custom loader must implement load method."""

        class IncompleteLoader(BasePDFLoader):
            def get_install_command(self):
                return "pip install test"

        with pytest.raises(TypeError):
            IncompleteLoader("test.pdf")

    def test_custom_loader_must_implement_get_install_command(self):
        """Custom loader must implement get_install_command method."""

        class IncompleteLoader(BasePDFLoader):
            def load(self):
                return []

        with pytest.raises(TypeError):
            IncompleteLoader("test.pdf")

    def test_custom_loader_implementation(self):
        """Custom loader can be properly implemented."""

        class CustomLoader(BasePDFLoader):
            def load(self):
                return [Document(page_content="Custom content")]

            def get_install_command(self):
                return "pip install custom-package"

        loader = CustomLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")
        docs = loader.load()
        assert len(docs) == 1
        assert docs[0].page_content == "Custom content"
        assert loader.get_install_command() == "pip install custom-package"


class TestPyPDFLoaderImpl:
    """Test PyPDF loader implementation."""

    def test_initialization(self):
        """PyPDFLoaderImpl initializes correctly."""
        loader = PyPDFLoaderImpl("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command(self):
        """Returns correct install command."""
        loader = PyPDFLoaderImpl("test.pdf")
        cmd = loader.get_install_command()
        assert "pypdf" in cmd
        assert "langchain-community" not in cmd

    @patch("pypdf.PdfReader")
    def test_load_success(self, mock_pdf_reader):
        """Successfully loads PDF pages with PyPDF."""
        pages = [Mock(), Mock()]
        pages[0].extract_text.return_value = "Page 1"
        pages[1].extract_text.return_value = "Page 2"
        mock_pdf_reader.return_value.pages = pages
        mock_pdf_reader.return_value.metadata = {"/Title": "Test PDF"}

        loader = PyPDFLoaderImpl("test.pdf")
        docs = loader.load()

        assert len(docs) == 2
        assert docs[0].page_content == "Page 1"
        assert docs[0].metadata["page"] == 0
        assert docs[1].metadata["page"] == 1
        assert docs[0].metadata["pdf_metadata"]["Title"] == "Test PDF"
        mock_pdf_reader.assert_called_once_with("test.pdf", strict=False, password=None)

    def test_load_import_error(self):
        """Raises ImportError with helpful message when pypdf is missing."""
        with patch.dict("sys.modules", {"pypdf": None}):
            loader = PyPDFLoaderImpl("test.pdf")
            with pytest.raises(ImportError) as exc_info:
                loader.load()

        assert "pip install pypdf" in str(exc_info.value)

    @patch("pypdf.PdfReader", side_effect=ValueError("File corrupted"))
    def test_load_runtime_error(self, mock_pdf_reader):
        """Raises RuntimeError when loading fails."""
        loader = PyPDFLoaderImpl("test.pdf")
        with pytest.raises(RuntimeError, match="Failed to load PDF"):
            loader.load()


class TestUnstructuredPDFLoader:
    """Test Unstructured loader implementation."""

    def test_initialization(self):
        """UnstructuredPDFLoader initializes correctly."""
        loader = UnstructuredPDFLoader("test.pdf", api_key="test-key")
        assert loader.file_path == Path("test.pdf")
        assert loader.kwargs["api_key"] == "test-key"

    def test_get_install_command(self):
        """Returns correct install command."""
        loader = UnstructuredPDFLoader("test.pdf")
        cmd = loader.get_install_command()
        assert "pdf-unstructured" in cmd

    @pytest.mark.skipif(
        not HAS_UNSTRUCTURED, reason="langchain_unstructured not installed"
    )
    @patch("langchain_unstructured.UnstructuredLoader")
    def test_load_with_api_key_in_kwargs(self, mock_unstructured_loader):
        """Successfully loads with API key in kwargs."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Content")]
        mock_unstructured_loader.return_value = mock_loader_instance

        loader = UnstructuredPDFLoader("test.pdf", api_key="test-key")
        docs = loader.load()

        assert len(docs) == 1
        mock_unstructured_loader.assert_called_once_with(
            ["test.pdf"], api_key="test-key", partition_via_api=True
        )

    @pytest.mark.skipif(
        not HAS_UNSTRUCTURED, reason="langchain_unstructured not installed"
    )
    @patch.dict("os.environ", {"UNSTRUCTURED_API_KEY": "env-key"})
    @patch("langchain_unstructured.UnstructuredLoader")
    def test_load_with_api_key_in_env(self, mock_unstructured_loader):
        """Successfully loads with API key from environment."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Content")]
        mock_unstructured_loader.return_value = mock_loader_instance

        loader = UnstructuredPDFLoader("test.pdf")
        docs = loader.load()

        assert len(docs) == 1
        mock_unstructured_loader.assert_called_once_with(
            ["test.pdf"], api_key="env-key", partition_via_api=True
        )

    @pytest.mark.skipif(
        not HAS_UNSTRUCTURED, reason="langchain_unstructured not installed"
    )
    @patch.dict("os.environ", {}, clear=True)
    def test_load_missing_api_key(self):
        """Raises a clear configuration error when the API key is absent."""
        loader = UnstructuredPDFLoader("test.pdf")
        with pytest.raises(ValueError, match="UNSTRUCTURED_API_KEY not found"):
            loader.load()


class TestAmazonTextractPDFLoader:
    """Test Amazon Textract loader implementation."""

    def test_initialization(self):
        """AmazonTextractPDFLoader initializes correctly."""
        loader = AmazonTextractPDFLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_initialization_with_url(self):
        """Handles URL paths correctly."""
        url = "https://example.com/doc.pdf"
        loader = AmazonTextractPDFLoader(url)
        assert loader.file_path == url

    def test_initialization_with_s3(self):
        """Handles S3 paths correctly."""
        s3_path = "s3://bucket/doc.pdf"
        loader = AmazonTextractPDFLoader(s3_path)
        assert loader.file_path == s3_path

    def test_get_install_command(self):
        """Returns correct install command."""
        loader = AmazonTextractPDFLoader("test.pdf")
        cmd = loader.get_install_command()
        assert "boto3" in cmd
        assert "amazon-textract-caller" in cmd

    @patch("langchain_community.document_loaders.AmazonTextractPDFLoader")
    def test_load_local_file_without_client(self, mock_textract_loader):
        """Successfully loads local file without explicit client."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Content")]
        mock_textract_loader.return_value = mock_loader_instance

        loader = AmazonTextractPDFLoader("test.pdf")
        docs = loader.load()

        assert len(docs) == 1
        mock_textract_loader.assert_called_once_with("test.pdf")

    @patch("langchain_community.document_loaders.AmazonTextractPDFLoader")
    def test_load_with_client(self, mock_textract_loader):
        """Successfully loads with provided boto3 client."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Content")]
        mock_textract_loader.return_value = mock_loader_instance

        mock_client = Mock()
        loader = AmazonTextractPDFLoader("test.pdf", client=mock_client)
        docs = loader.load()

        assert len(docs) == 1
        mock_textract_loader.assert_called_once_with("test.pdf", client=mock_client)

    @pytest.mark.skipif(not HAS_BOTO3, reason="boto3 not installed")
    @patch("boto3.client")
    @patch("langchain_community.document_loaders.AmazonTextractPDFLoader")
    def test_load_s3_creates_client(self, mock_textract_loader, mock_boto3_client):
        """Creates boto3 client for S3 paths."""
        mock_client = Mock()
        mock_boto3_client.return_value = mock_client

        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Content")]
        mock_textract_loader.return_value = mock_loader_instance

        loader = AmazonTextractPDFLoader("s3://bucket/doc.pdf", region_name="us-west-2")
        docs = loader.load()

        assert len(docs) == 1
        mock_boto3_client.assert_called_once_with("textract", region_name="us-west-2")
        mock_textract_loader.assert_called_once_with(
            "s3://bucket/doc.pdf", client=mock_client
        )


class TestMathpixPDFLoader:
    """Test Mathpix loader implementation."""

    def test_initialization(self):
        """MathpixPDFLoader initializes correctly."""
        loader = MathpixPDFLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command(self):
        """Returns correct install command."""
        loader = MathpixPDFLoader("test.pdf")
        cmd = loader.get_install_command()
        assert "langchain-community" in cmd

    @patch("langchain_community.document_loaders.MathpixPDFLoader")
    def test_load_with_api_key_in_kwargs(self, mock_mathpix_loader):
        """Successfully loads with API key in kwargs."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [
            Document(page_content="Mathematical content")
        ]
        mock_mathpix_loader.return_value = mock_loader_instance

        loader = MathpixPDFLoader("test.pdf", mathpix_api_key="test-key")
        docs = loader.load()

        assert len(docs) == 1
        assert docs[0].page_content == "Mathematical content"
        mock_mathpix_loader.assert_called_once_with("test.pdf")

    @patch.dict("os.environ", {"MATHPIX_API_KEY": "env-key"})
    @patch("langchain_community.document_loaders.MathpixPDFLoader")
    def test_load_with_api_key_in_env(self, mock_mathpix_loader):
        """Successfully loads with API key from environment."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Content")]
        mock_mathpix_loader.return_value = mock_loader_instance

        loader = MathpixPDFLoader("test.pdf")
        docs = loader.load()

        assert len(docs) == 1

    @patch.dict("os.environ", {}, clear=True)
    def test_load_missing_api_key(self):
        """Raises ValueError when API key is missing."""
        loader = MathpixPDFLoader("test.pdf")
        with pytest.raises(ValueError) as exc_info:
            loader.load()

        assert "MATHPIX_API_KEY not found" in str(exc_info.value)

    @patch("langchain_community.document_loaders.MathpixPDFLoader")
    def test_load_import_error(self, mock_mathpix_loader):
        """Handles ImportError gracefully."""
        mock_mathpix_loader.side_effect = ImportError("No module")

        loader = MathpixPDFLoader("test.pdf", mathpix_api_key="test-key")
        with pytest.raises(ImportError) as exc_info:
            loader.load()

        assert "langchain-community is required" in str(exc_info.value)

    @patch.dict("os.environ", {"MATHPIX_API_KEY": "test-key"})
    @patch("langchain_community.document_loaders.MathpixPDFLoader")
    def test_load_runtime_error(self, mock_mathpix_loader):
        """Handles runtime errors gracefully."""
        mock_mathpix_loader.side_effect = RuntimeError("API error")

        loader = MathpixPDFLoader("test.pdf")
        with pytest.raises(RuntimeError):
            loader.load()


class TestPDFPlumberLoader:
    """Test the native pdfplumber implementation."""

    def test_initialization(self):
        loader = PDFPlumberLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command(self):
        loader = PDFPlumberLoader("test.pdf")
        command = loader.get_install_command()
        assert "pdf-tables" in command
        assert "langchain-community" not in command

    def test_load_import_error(self):
        with (
            patch.dict("sys.modules", {"pdfplumber": None}),
            pytest.raises(ImportError, match="pdf-tables"),
        ):
            PDFPlumberLoader("test.pdf").load()

    def test_load_runtime_error(self):
        fake_pdfplumber = Mock()
        fake_pdfplumber.open.side_effect = OSError("invalid PDF")
        with (
            patch.dict("sys.modules", {"pdfplumber": fake_pdfplumber}),
            pytest.raises(RuntimeError, match="Failed to load PDF"),
        ):
            PDFPlumberLoader("test.pdf").load()


class TestPyPDFium2Loader:
    """Test the native PyPDFium2 loader implementation."""

    def test_initialization(self):
        loader = PyPDFium2Loader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command_does_not_require_langchain_community(self):
        command = PyPDFium2Loader("test.pdf").get_install_command()
        assert "[pdfium]" in command
        assert "langchain-community" not in command

    def test_load_success_without_langchain_community(self):
        pages = []
        for content in ("Page 1", "Page 2"):
            text_page = Mock()
            text_page.get_text_range.return_value = content
            page = Mock()
            page.get_textpage.return_value = text_page
            page.get_size.return_value = (612, 792)
            pages.append((page, text_page))

        pdf = Mock()
        pdf.__len__ = Mock(return_value=2)
        pdf.__getitem__ = Mock(side_effect=[item[0] for item in pages])
        pdf.get_metadata_dict.return_value = {"Title": "Test PDF"}
        pdfium = Mock()
        pdfium.PdfDocument.return_value = pdf

        with patch.dict("sys.modules", {"pypdfium2": pdfium}):
            docs = PyPDFium2Loader("test.pdf").load()

        assert [doc.page_content for doc in docs] == ["Page 1", "Page 2"]
        assert docs[0].metadata["page"] == 0
        assert docs[1].metadata["page_number"] == 1
        assert docs[0].metadata["total_pages"] == 2
        assert docs[0].metadata["pdf_metadata"]["Title"] == "Test PDF"
        assert docs[0].metadata["page_width"] == 612.0
        assert docs[0].metadata["extraction_method"] == "pypdfium2"
        pdfium.PdfDocument.assert_called_once_with("test.pdf", password=None)
        pdf.close.assert_called_once()
        for page, text_page in pages:
            page.close.assert_called_once()
            text_page.close.assert_called_once()

    def test_load_import_error_has_optional_extra(self):
        with (
            patch.dict("sys.modules", {"pypdfium2": None}),
            pytest.raises(ImportError, match=r"\[pdfium\]"),
        ):
            PyPDFium2Loader("test.pdf").load()

    def test_load_runtime_error_is_wrapped(self):
        pdfium = Mock()
        pdfium.PdfDocument.side_effect = ValueError("invalid PDF")
        with (
            patch.dict("sys.modules", {"pypdfium2": pdfium}),
            pytest.raises(RuntimeError, match="invalid PDF"),
        ):
            PyPDFium2Loader("test.pdf").load()


class TestPyMuPDFLoader:
    """Test the native PyMuPDF loader implementation."""

    def test_initialization(self):
        loader = PyMuPDFLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command_does_not_require_langchain_community(self):
        command = PyMuPDFLoader("test.pdf").get_install_command()
        assert "pymupdf" in command
        assert "[pymupdf]" in command
        assert "langchain-community" not in command

    def test_load_success_without_langchain_community(self):
        pages = [Mock(), Mock()]
        pages[0].get_text.return_value = "Page 1"
        pages[1].get_text.return_value = "Page 2"
        pdf = Mock()
        pdf.__iter__ = Mock(return_value=iter(pages))
        pdf.__len__ = Mock(return_value=2)
        pdf.metadata = {"title": "Test PDF", "author": None}
        pymupdf = Mock()
        pymupdf.open.return_value = pdf

        with patch.dict("sys.modules", {"pymupdf": pymupdf}):
            docs = PyMuPDFLoader("test.pdf", sort=True).load()

        assert [doc.page_content for doc in docs] == ["Page 1", "Page 2"]
        assert docs[0].metadata["page"] == 0
        assert docs[1].metadata["page_number"] == 1
        assert docs[0].metadata["total_pages"] == 2
        assert docs[0].metadata["pdf_metadata"] == {"title": "Test PDF"}
        assert docs[0].metadata["extraction_method"] == "pymupdf"
        pymupdf.open.assert_called_once_with("test.pdf")
        pages[0].get_text.assert_called_once_with("text", sort=True)
        pdf.close.assert_called_once()

    def test_load_import_error_has_optional_extra(self):
        with (
            patch.dict("sys.modules", {"pymupdf": None, "fitz": None}),
            pytest.raises(ImportError, match=r"\[pymupdf\]"),
        ):
            PyMuPDFLoader("test.pdf").load()

    def test_load_runtime_error_is_wrapped(self):
        pymupdf = Mock()
        pymupdf.open.side_effect = ValueError("invalid PDF")
        with (
            patch.dict("sys.modules", {"pymupdf": pymupdf}),
            pytest.raises(RuntimeError, match="invalid PDF"),
        ):
            PyMuPDFLoader("test.pdf").load()


class TestPyMuPDF4LLMLoader:
    """Test PyMuPDF4LLM loader implementation."""

    def test_initialization(self):
        """PyMuPDF4LLMLoader initializes correctly."""
        loader = PyMuPDF4LLMLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command(self):
        """Returns correct install command."""
        loader = PyMuPDF4LLMLoader("test.pdf")
        cmd = loader.get_install_command()
        assert "langchain-pymupdf4llm" in cmd

    def test_load_success(self):
        """Successfully loads PDF with PyMuPDF4LLM."""
        with patch.dict("sys.modules", {"langchain_pymupdf4llm": Mock()}):
            from unittest.mock import MagicMock

            mock_lc_loader = MagicMock()
            mock_lc_loader.return_value.load.return_value = [
                Document(page_content="LLM content")
            ]

            with patch("langchain_pymupdf4llm.PyMuPDF4LLMLoader", mock_lc_loader):
                loader = PyMuPDF4LLMLoader("test.pdf")
                docs = loader.load()

                assert len(docs) == 1
                assert docs[0].page_content == "LLM content"

    def test_load_import_error(self):
        """Handles ImportError gracefully."""
        loader = PyMuPDF4LLMLoader("test.pdf")
        with pytest.raises(ImportError) as exc_info:
            loader.load()

        assert "langchain-pymupdf4llm is required" in str(exc_info.value)

    def test_load_runtime_error(self):
        """Handles runtime errors gracefully."""
        with patch.dict("sys.modules", {"langchain_pymupdf4llm": Mock()}):
            mock_lc_loader = Mock(side_effect=RuntimeError("PDF error"))

            with patch("langchain_pymupdf4llm.PyMuPDF4LLMLoader", mock_lc_loader):
                loader = PyMuPDF4LLMLoader("test.pdf")
                with pytest.raises((ImportError, RuntimeError)):
                    loader.load()


class TestOpenDataLoaderPDFLoader:
    """Test OpenDataLoader PDF loader implementation."""

    def test_initialization(self):
        """OpenDataLoaderPDFLoader initializes correctly."""
        loader = OpenDataLoaderPDFLoader("test.pdf")
        assert loader.file_path == Path("test.pdf")

    def test_get_install_command(self):
        """Returns correct install command."""
        loader = OpenDataLoaderPDFLoader("test.pdf")
        cmd = loader.get_install_command()
        assert "langchain-opendataloader-pdf" in cmd

    def test_load_success_default_format(self):
        """Successfully loads PDF with default format."""
        with patch.dict("sys.modules", {"langchain_opendataloader_pdf": Mock()}):
            from unittest.mock import MagicMock

            mock_lc_loader = MagicMock()
            mock_lc_loader.return_value.load.return_value = [
                Document(page_content="Content")
            ]

            with patch(
                "langchain_opendataloader_pdf.OpenDataLoaderPDFLoader", mock_lc_loader
            ):
                loader = OpenDataLoaderPDFLoader("test.pdf")
                docs = loader.load()

                assert len(docs) == 1

    def test_load_success_custom_format(self):
        """Successfully loads PDF with custom format."""
        with patch.dict("sys.modules", {"langchain_opendataloader_pdf": Mock()}):
            from unittest.mock import MagicMock

            mock_lc_loader = MagicMock()
            mock_lc_loader.return_value.load.return_value = [
                Document(page_content="Content")
            ]

            with patch(
                "langchain_opendataloader_pdf.OpenDataLoaderPDFLoader", mock_lc_loader
            ):
                loader = OpenDataLoaderPDFLoader("test.pdf", format="markdown")
                docs = loader.load()

                assert len(docs) == 1

    def test_load_import_error(self):
        """Handles ImportError gracefully."""
        loader = OpenDataLoaderPDFLoader("test.pdf")
        with pytest.raises(ImportError) as exc_info:
            loader.load()

        assert "langchain-opendataloader-pdf is required" in str(exc_info.value)

    def test_load_runtime_error(self):
        """Handles runtime errors gracefully."""
        with patch.dict("sys.modules", {"langchain_opendataloader_pdf": Mock()}):
            mock_lc_loader = Mock(side_effect=RuntimeError("PDF error"))

            with patch(
                "langchain_opendataloader_pdf.OpenDataLoaderPDFLoader", mock_lc_loader
            ):
                loader = OpenDataLoaderPDFLoader("test.pdf")
                with pytest.raises((ImportError, RuntimeError)):
                    loader.load()


class TestPDFLoader:
    """Test main PDFLoader orchestrator."""

    def test_initialization_with_pypdf(self):
        """Initializes with pypdf method."""
        loader = PDFLoader("test.pdf", method="pypdf")
        assert isinstance(loader.loader_impl, PyPDFLoaderImpl)

    def test_initialization_with_unstructured(self):
        """Initializes with unstructured method."""
        loader = PDFLoader("test.pdf", method="unstructured", api_key="test")
        assert isinstance(loader.loader_impl, UnstructuredPDFLoader)

    def test_initialization_with_textract(self):
        """Initializes with amazon_textract method."""
        loader = PDFLoader("test.pdf", method="amazon_textract")
        assert isinstance(loader.loader_impl, AmazonTextractPDFLoader)

    def test_initialization_with_mathpix(self):
        """Initializes with mathpix method."""
        loader = PDFLoader("test.pdf", method="mathpix", mathpix_api_key="test")
        assert isinstance(loader.loader_impl, MathpixPDFLoader)

    def test_initialization_with_pdfplumber(self):
        """Initializes with pdfplumber method."""
        loader = PDFLoader("test.pdf", method="pdfplumber")
        assert isinstance(loader.loader_impl, PDFPlumberLoader)

    def test_initialization_with_pypdfium2(self):
        """Initializes with pypdfium2 method."""
        loader = PDFLoader("test.pdf", method="pypdfium2")
        assert isinstance(loader.loader_impl, PyPDFium2Loader)

    def test_initialization_with_pymupdf(self):
        """Initializes with pymupdf method."""
        loader = PDFLoader("test.pdf", method="pymupdf")
        assert isinstance(loader.loader_impl, PyMuPDFLoader)

    def test_initialization_with_pymupdf4llm(self):
        """Initializes with pymupdf4llm method."""
        loader = PDFLoader("test.pdf", method="pymupdf4llm")
        assert isinstance(loader.loader_impl, PyMuPDF4LLMLoader)

    def test_initialization_with_opendataloader(self):
        """Initializes with opendataloader method."""
        loader = PDFLoader("test.pdf", method="opendataloader")
        assert isinstance(loader.loader_impl, OpenDataLoaderPDFLoader)

    def test_initialization_with_invalid_method(self):
        """Raises ValueError for invalid method."""
        with pytest.raises(ValueError) as exc_info:
            PDFLoader("test.pdf", method="invalid")

        assert "Unsupported PDF loader method" in str(exc_info.value)
        assert "invalid" in str(exc_info.value)

    def test_initialization_with_custom_loader_class(self):
        """Initializes with custom loader class."""

        class CustomLoader(BasePDFLoader):
            def load(self):
                return [Document(page_content="Custom")]

            def get_install_command(self):
                return "pip install custom"

        loader = PDFLoader("test.pdf", loader_class=CustomLoader)
        assert isinstance(loader.loader_impl, CustomLoader)

    def test_initialization_with_invalid_loader_class(self):
        """Raises TypeError if loader_class doesn't inherit from BasePDFLoader."""

        class InvalidLoader:
            pass

        with pytest.raises(TypeError) as exc_info:
            PDFLoader("test.pdf", loader_class=InvalidLoader)

        assert "BasePDFLoader" in str(exc_info.value)

    def test_custom_loader_takes_precedence(self):
        """Custom loader_class takes precedence over method parameter."""

        class CustomLoader(BasePDFLoader):
            def load(self):
                return [Document(page_content="Custom")]

            def get_install_command(self):
                return "pip install custom"

        loader = PDFLoader("test.pdf", method="pypdf", loader_class=CustomLoader)
        assert isinstance(loader.loader_impl, CustomLoader)
        assert not isinstance(loader.loader_impl, PyPDFLoaderImpl)

    @patch("pypdf.PdfReader")
    def test_load_delegates_to_implementation(self, mock_pypdf_loader):
        """load() delegates to the loader implementation."""
        mock_page = Mock()
        mock_page.extract_text.return_value = "Test"
        mock_pypdf_loader.return_value.pages = [mock_page]
        mock_pypdf_loader.return_value.metadata = {}

        loader = PDFLoader("test.pdf", method="pypdf")
        docs = loader.load()

        assert len(docs) == 1
        assert docs[0].page_content == "Test"

    def test_get_install_command(self):
        """get_install_command() delegates to implementation."""
        loader = PDFLoader("test.pdf", method="pypdf")
        cmd = loader.get_install_command()
        assert "pypdf" in cmd


class TestLoadPdfFunction:
    """Test load_pdf convenience function."""

    @patch("pypdf.PdfReader")
    def test_load_pdf_with_defaults(self, mock_pypdf_loader):
        """load_pdf uses pypdf by default."""
        mock_page = Mock()
        mock_page.extract_text.return_value = "Test"
        mock_pypdf_loader.return_value.pages = [mock_page]
        mock_pypdf_loader.return_value.metadata = {}

        docs = load_pdf("test.pdf")

        assert len(docs) == 1
        assert docs[0].page_content == "Test"

    @pytest.mark.skipif(
        not HAS_UNSTRUCTURED, reason="langchain_unstructured not installed"
    )
    @patch("langchain_unstructured.UnstructuredLoader")
    def test_load_pdf_with_method(self, mock_unstructured_loader):
        """load_pdf accepts method parameter."""
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [Document(page_content="Test")]
        mock_unstructured_loader.return_value = mock_loader_instance

        docs = load_pdf("test.pdf", method="unstructured", api_key="test")

        assert len(docs) == 1

    def test_load_pdf_with_custom_loader(self):
        """load_pdf accepts custom loader_class."""

        class CustomLoader(BasePDFLoader):
            def load(self):
                return [Document(page_content="Custom")]

            def get_install_command(self):
                return "pip install custom"

        docs = load_pdf("test.pdf", loader_class=CustomLoader)

        assert len(docs) == 1
        assert docs[0].page_content == "Custom"


class TestPDFLoaderIntegration:
    """Integration tests for PDF loader."""

    def test_method_literal_type(self):
        """PDFLoaderMethod type includes all expected values."""
        # Should not raise any errors
        loader1 = PDFLoader("test.pdf", method="pypdf")
        loader2 = PDFLoader("test.pdf", method="unstructured", api_key="test")
        loader3 = PDFLoader("test.pdf", method="amazon_textract")

        assert loader1 is not None
        assert loader2 is not None
        assert loader3 is not None

    def test_kwargs_passed_to_implementation(self):
        """Kwargs are passed through to the loader implementation."""
        loader = PDFLoader(
            "test.pdf", method="amazon_textract", region_name="eu-west-1"
        )
        assert loader.loader_impl.kwargs["region_name"] == "eu-west-1"

    @patch("pypdf.PdfReader")
    def test_file_path_types(self, mock_pypdf_loader):
        """Handles both string and Path file paths."""
        mock_page = Mock()
        mock_page.extract_text.return_value = "Test"
        mock_pypdf_loader.return_value.pages = [mock_page]
        mock_pypdf_loader.return_value.metadata = {}

        # String path
        loader1 = PDFLoader("test.pdf")
        docs1 = loader1.load()
        assert len(docs1) == 1

        # Path object
        loader2 = PDFLoader(Path("test.pdf"))
        docs2 = loader2.load()
        assert len(docs2) == 1
