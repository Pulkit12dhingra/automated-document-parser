API Reference
=============

This page contains the complete API reference for the Automated Document Parser package.

Python HTTP Client
------------------

The synchronous ``ADPClient`` uses only the Python standard library and can be
used without installing the optional FastAPI server dependencies. It supports
job submission/status/list/cancel/retry and retrieval search. The client sends
server-side paths; it does not upload document bytes.

.. autoclass:: automated_document_parser.client.ADPClient
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.client.ADPClientError
   :members:
   :undoc-members:

Production Ingestion Pipeline
-----------------------------

.. autoclass:: automated_document_parser.ingestion.DocumentIngestionPipeline
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: automated_document_parser.ingestion.IngestionConfig
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.ingestion.IngestionResult
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.ingestion.BatchIngestionResult
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.ingestion.IngestionFailure
   :members:
   :undoc-members:

Command-Line Interface
----------------------

.. automodule:: automated_document_parser.cli
   :members:
   :undoc-members:

Backup and Restore
------------------

.. automodule:: automated_document_parser.backup
   :members:
   :undoc-members:

Structured Logging
------------------

.. automodule:: automated_document_parser.logging_config
   :members:
   :undoc-members:

HTTP API and Durable Jobs
-------------------------

The service exposes /healthz for liveness, /readyz for dependency and worker readiness, and an authenticated (when API-key authentication is enabled) Prometheus text endpoint at /metrics. Metrics include request totals and latency histograms, job enqueue totals and durable queue-state gauges. The metrics registry is application-scoped, and route-template labels are used to avoid high-cardinality job-ID labels.

.. automodule:: automated_document_parser.observability
   :members:
   :undoc-members:


.. automodule:: automated_document_parser.api
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.jobs
   :members:
   :undoc-members:

Core Module
-----------

.. autoclass:: automated_document_parser.processor.DocumentProcessor
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: automated_document_parser.models.ParsedDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: automated_document_parser.models.DocumentElement
   :undoc-members:
   :show-inheritance:

.. automodule:: automated_document_parser.core
   :members:
   :undoc-members:
   :show-inheritance:

Document Intelligence
---------------------

.. autoclass:: automated_document_parser.intelligence.DocumentIntelligence
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: automated_document_parser.intelligence.RuleBasedSchemaExtractor
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: automated_document_parser.intelligence.Evidence
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.intelligence.ExtractedEntity
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.intelligence.DocumentClassification
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.intelligence.StructuredExtraction
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.intelligence.FieldExtraction
   :members:
   :undoc-members:

.. autoclass:: automated_document_parser.intelligence.SchemaExtractionBackend
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.intelligence.classification
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.intelligence.entities
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.intelligence.extraction
   :members:
   :undoc-members:

Document Transformation and Privacy
------------------------------------

.. automodule:: automated_document_parser.transformation
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.transformation.chunking
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.transformation.normalization
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.transformation.deduplication
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.transformation.privacy
   :members:
   :undoc-members:

Configuration
-------------

.. automodule:: automated_document_parser.config
   :members:
   :undoc-members:
   :show-inheritance:

Utilities
---------

.. automodule:: automated_document_parser.utils
   :members:
   :undoc-members:
   :show-inheritance:

Loaders
-------

Main File Loaders
~~~~~~~~~~~~~~~~~

.. automodule:: automated_document_parser.loaders.file_loaders
   :members:
   :undoc-members:
   :show-inheritance:

.. automodule:: automated_document_parser.loaders.security
   :members:
   :undoc-members:


File Load Module
~~~~~~~~~~~~~~~~

Base File Loader
^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.file_load.base
   :members:
   :undoc-members:
   :show-inheritance:

Text File Loader
^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.file_load.text_loader
   :members:
   :undoc-members:
   :show-inheritance:

CSV File Loader
^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.file_load.csv_loader
   :members:
   :undoc-members:
   :show-inheritance:

JSON File Loader
^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.file_load.json_loader
   :members:
   :undoc-members:
   :show-inheritance:

DOCX File Loader
^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.file_load.docx_loader
   :members:
   :undoc-members:
   :show-inheritance:

HTML File Loader
^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.file_load.html_loader
   :members:
   :undoc-members:
   :show-inheritance:

PDF Load Module
~~~~~~~~~~~~~~~

PDF Loader Classes
^^^^^^^^^^^^^^^^^^

.. autoclass:: automated_document_parser.loaders.pdf_load.PDFLoader
   :members:
   :undoc-members:
   :show-inheritance:

.. autofunction:: automated_document_parser.loaders.pdf_load.load_pdf

.. autoclass:: automated_document_parser.loaders.pdf_load.PDFLoaderMethod
   :members:
   :undoc-members:
   :show-inheritance:

Base PDF Loader
^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.base
   :members:
   :undoc-members:
   :show-inheritance:

PyPDF Loader
^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.pypdf_loader
   :members:
   :undoc-members:
   :show-inheritance:

Unstructured PDF Loader
^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.unstructured_loader
   :members:
   :undoc-members:
   :show-inheritance:

Amazon Textract Loader
^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.textract_loader
   :members:
   :undoc-members:
   :show-inheritance:

Mathpix Loader
^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.mathpix_loader
   :members:
   :undoc-members:
   :show-inheritance:

PDFPlumber Layout Loader
^^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader
   :members:
   :undoc-members:
   :show-inheritance:

PDFPlumber Loader
^^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.pdfplumber_loader
   :members:
   :undoc-members:
   :show-inheritance:

PyPDFium2 Loader
^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.pypdfium2_loader
   :members:
   :undoc-members:
   :show-inheritance:

PyMuPDF Loader
^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.pymupdf_loader
   :members:
   :undoc-members:
   :show-inheritance:

PyMuPDF4LLM Loader
^^^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.pymupdf4llm_loader
   :members:
   :undoc-members:
   :show-inheritance:

OpenDataLoader PDF Loader
^^^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: automated_document_parser.loaders.pdf_load.opendataloader_loader
   :members:
   :undoc-members:
   :show-inheritance:

Retrieval
---------

.. automodule:: automated_document_parser.retrieval
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.retrieval.embeddings
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.retrieval.hybrid
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.retrieval.sqlite_store
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.retrieval.evaluation
   :members:
   :undoc-members:

.. automodule:: automated_document_parser.retrieval.models
   :members:
   :undoc-members:


Logging
-------

The CLI configures package logging at its process boundary. JSON is the default
format; ``--log-format human`` selects readable console output. Library users
can call ``automated_document_parser.logging_config.configure_logging`` and
``correlation_context`` explicitly. The package does not configure the root
logger. Log formatters redact common credential patterns and sensitive fields;
applications should still avoid placing document text or secrets in log messages.
