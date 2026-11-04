# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import json
import os
import re
import sys

# Add the src directory to the path so Sphinx can find the modules
sys.path.insert(0, os.path.abspath("../src"))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = "Automated Document Parser"
copyright = "2026, Pulkit Dhingra"
author = "Pulkit Dhingra"
from automated_document_parser import __version__

release = __version__

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",  # Auto-generate docs from docstrings
    "sphinx.ext.napoleon",  # Support for NumPy and Google style docstrings
    "sphinx.ext.viewcode",  # Add links to highlighted source code
    "sphinx.ext.intersphinx",  # Link to other project's documentation
    "sphinx.ext.autosummary",  # Generate autodoc summaries
]

# Napoleon settings for docstring styles
napoleon_google_docstring = True
napoleon_numpy_docstring = True
napoleon_include_init_with_doc = True
napoleon_include_private_with_doc = False
napoleon_include_special_with_doc = True
napoleon_use_admonition_for_examples = False
napoleon_use_admonition_for_notes = False
napoleon_use_admonition_for_references = False
napoleon_use_ivar = False
napoleon_use_param = True
napoleon_use_rtype = True
napoleon_preprocess_types = False
napoleon_type_aliases = None
napoleon_attr_annotations = True

# Autosummary settings
autosummary_generate = True

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "sphinx_rtd_theme"  # Read the Docs theme
html_static_path = ["_static"]
html_css_files = ["custom.css"]

# Theme options
html_theme_options = {
    "navigation_depth": 4,
    "collapse_navigation": False,
    "sticky_navigation": True,
    "includehidden": True,
    "titles_only": False,
}

# Analytics is opt-in at build time and visitor consent is required by the
# custom script before any Google request is made. Local/PR builds have no ID.
_google_analytics_id = os.getenv("GOOGLE_ANALYTICS_ID", "").strip()
_analytics_enabled = (
    os.getenv("ADP_DOCS_ANALYTICS_ENABLED", "true").strip().lower() or "true"
)
if _analytics_enabled not in {"true", "false", "1", "0", "yes", "no"}:
    raise ValueError("ADP_DOCS_ANALYTICS_ENABLED must be a boolean value")
if _google_analytics_id and not re.fullmatch(r"G-[A-Z0-9]{5,20}", _google_analytics_id):
    raise ValueError("GOOGLE_ANALYTICS_ID must be a GA4 measurement ID (G-XXXXXXXXXX)")
if _google_analytics_id and _analytics_enabled in {"true", "1", "yes"}:
    html_context = {
        "google_analytics_id_json": json.dumps(_google_analytics_id),
    }
else:
    html_context = {"google_analytics_id_json": "null"}

html_js_files = ["analytics-consent.js"]

# -- Options for autodoc -----------------------------------------------------
autodoc_default_options = {
    "members": True,
    "member-order": "bysource",
    "special-members": "__init__",
    "undoc-members": True,
    "exclude-members": "__weakref__",
}

# -- Intersphinx configuration -----------------------------------------------
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
}
