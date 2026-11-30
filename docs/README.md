Documentation
=============

This directory contains the source files for building the Automated Document Parser documentation using Sphinx.

Building the Documentation
---------------------------

To build the HTML documentation:

```bash
# From the project root
make docs

# Or from the docs/ directory
cd docs
make html
```

The generated HTML files will be in `docs/_build/html/`.

Viewing the Documentation
--------------------------

After building, you can:

1. **Open directly in browser:**
   ```bash
   open docs/_build/html/index.html
   ```

2. **Start a local server:**
   ```bash
   make docs-serve
   # Then open http://localhost:8000 in your browser
   ```

Documentation Structure
-----------------------

- `conf.py` - Sphinx configuration file
- `index.rst` - Main documentation homepage
- `feature_guide.rst` - End-to-end capability guide, optional dependencies and operational boundaries
- `api.rst` - Complete API reference with autodoc
- `benchmarks.rst` - Retrieval, ingestion/queue and document-intelligence evaluation
- `backup_restore.rst` and `monitoring.rst` - Operations guides
- `_build/` - Generated documentation (not in git)

Runnable examples live in `../examples/`; the complete local workflow is
`../examples/full_workflow.py`. The Jupyter walkthrough is
`../notebook_examples/rag_example.ipynb`. Both are designed to be run from the
repository root after installing the package. The main notebook cells use the
core package and local hashing embeddings; optional integration sections call
out the extras or services required.

Makefile Commands
-----------------

From the project root:

- `make docs` - Build HTML documentation
- `make docs-clean` - Clean build directory
- `make docs-serve` - Start local documentation server

From the docs/ directory:

- `make html` - Build HTML documentation
- `make clean` - Clean build directory
- `make help` - Show all available commands

Sphinx Extensions
-----------------

The documentation uses these Sphinx extensions:

- **autodoc** - Auto-generate docs from docstrings
- **napoleon** - Support for Google and NumPy style docstrings
- **viewcode** - Add links to highlighted source code
- **intersphinx** - Link to other project documentation
- **autosummary** - Generate API summaries

Theme
-----

Uses the [Read the Docs Sphinx Theme](https://github.com/readthedocs/sphinx_rtd_theme).

Install the documentation dependencies with `uv sync --extra docs`.

Contributing to Documentation
------------------------------

When adding new modules or functions, make sure to:

1. Write clear docstrings using Google or NumPy style
2. Include parameter types and return types
3. Add usage examples where appropriate
4. Rebuild docs to verify formatting: `make docs`

Google Analytics and visitor privacy
------------------------------------

The documentation site has an optional Google Analytics 4 integration. It is
**disabled by default**: a build must provide the repository variable
``GOOGLE_ANALYTICS_ID`` (a GA4 ``G-...`` measurement ID). Set
``ADP_DOCS_ANALYTICS_ENABLED=false`` to disable it even when an ID is present.
The GitHub Pages workflow reads these variables; local and pull-request builds
normally have no measurement ID and therefore make no analytics requests.

When enabled, a visitor-facing consent prompt offers **Accept analytics** and
**Reject**. The choice is stored locally in the browser. The Google tag is not
loaded before acceptance; rejection prevents analytics from loading. IP
anonymisation is requested and advertising storage, ad personalisation and
Google signals remain disabled. Visitors can clear the site-local
``adp-docs-analytics-consent-v1`` preference to be asked again. Site operators
must still review applicable privacy/cookie requirements and their Google
Analytics data-retention settings before enabling tracking.

Analytics is limited to the static documentation site. The parser runtime,
API, document contents, extracted fields and ingestion jobs do not send usage
analytics to Google. Do not add tracking identifiers or scripts to the runtime.

Hosting
-------

The documentation can be easily hosted on:

- **Read the Docs** - Connect your GitHub repo
- **GitHub Pages** - Use `docs/_build/html/` directory
- **Any static hosting** - Deploy the `_build/html/` folder
