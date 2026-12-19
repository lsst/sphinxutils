"""Sphinx extension that generates a C++ API reference from Doxygen XML.

The extension writes a page for each C++ namespace and class into the
Sphinx source directory when the build starts. The pages use Breathe
directives to render the Doxygen XML, so the C++ API is part of the Sphinx
site: it uses the site's theme and search, and C++ symbols can be referenced
with roles like ``:cpp:class:``. Namespace pages have labels like
``cpp-api-lsst-afw-table`` for ``:ref:``.

C++ documentation can link to labels of Sphinx pages with the
``@sphinxref`` Doxygen alias, which writes links to ``sphinx:<label>`` URLs;
the extension turns them into references to the labels.

The extension replaces Sphinx's C++ domain with one that fixes how the
results of parallel builds are merged (see `CppApiDomain`).

Configuration
-------------

``cppapi_xml_dir``
    Doxygen XML directory, relative to the Sphinx source directory (default:
    ``_doxygen/xml``, where ``stack-docs build`` puts it). If it doesn't
    exist, the reference only has a page saying that it isn't available.
``cppapi_output_dir``
    Directory for the generated pages, relative to the Sphinx source
    directory (default: ``cpp-api``). Link to ``<cppapi_output_dir>/index``
    from a toctree.
``cppapi_root_namespaces``
    Top-level namespaces in the reference and the site's navigation
    (default: ``lsst``).
``cppapi_other_namespaces``
    Top-level namespaces that are in the reference, but not in the site's
    navigation (default: ``ast``, from astshim). They're listed in a separate
    section of the reference's home page.
``cppapi_exclude_patterns``
    Regular expressions for fully-qualified names of namespaces and classes
    to leave out, along with everything inside them (default: ``detail``,
    ``details``, and ``impl`` namespaces, and names starting with ``_``).
"""

from __future__ import annotations

__all__ = ["setup"]

from pathlib import Path
from typing import TYPE_CHECKING

from sphinx.util.logging import getLogger

from ...version import __version__
from ._directives import CppApiClassDirective, CppApiNamespaceDirective, CppApiStructDirective
from ._domain import CppApiDomain
from ._links import resolve_sphinx_links
from ._model import load_cpp_api
from ._writer import write_cpp_api

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.config import Config
    from sphinx.util.typing import ExtensionMetadata

_BREATHE_PROJECT = "cppapi"
"""Name of the Breathe project for the Doxygen XML."""

_INTRO = (
    "This reference documents the C++ API of the LSST Science Pipelines. "
    "Python APIs are documented in the Python API reference of each module."
)

_UNAVAILABLE = (
    "The C++ API reference isn't available in this build because the Doxygen XML "
    "(``{xml_dir}``) wasn't found. Run ``stack-docs build`` to generate it."
)


def _xml_dir(app: Sphinx, config: Config) -> Path:
    return Path(app.srcdir) / config.cppapi_xml_dir


def configure_breathe(app: Sphinx, config: Config) -> None:
    """Point Breathe at the Doxygen XML.

    This is connected to the ``config-inited`` event.
    """
    config.breathe_projects = {**config.breathe_projects, _BREATHE_PROJECT: str(_xml_dir(app, config))}
    config.breathe_default_project = _BREATHE_PROJECT
    config.breathe_domain_by_extension = {"h": "cpp", "cc": "cpp"}
    # Doxygen XML isn't a Sphinx source
    config.exclude_patterns = [*config.exclude_patterns, f"{config.cppapi_xml_dir}/**"]


def generate_pages(app: Sphinx) -> None:
    """Write the C++ API reference pages into the Sphinx source directory.

    This is connected to the ``builder-inited`` event.
    """
    logger = getLogger(__name__)
    config = app.config
    xml_dir = _xml_dir(app, config)
    output_dir = Path(app.srcdir) / config.cppapi_output_dir

    if (xml_dir / "index.xml").is_file():
        roots = load_cpp_api(
            xml_dir,
            root_namespaces=config.cppapi_root_namespaces,
            exclude_patterns=config.cppapi_exclude_patterns,
        )
        other_roots = load_cpp_api(
            xml_dir,
            root_namespaces=config.cppapi_other_namespaces,
            exclude_patterns=config.cppapi_exclude_patterns,
        )
        intro = _INTRO
    else:
        logger.warning("cppapi: Doxygen XML not found in %s", xml_dir)
        roots = []
        other_roots = []
        intro = _UNAVAILABLE.format(xml_dir=config.cppapi_xml_dir)

    paths = write_cpp_api(roots, output_dir, intro=intro, other_roots=other_roots)
    logger.info("cppapi: %d C++ API pages in %s", len(paths), output_dir)


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set up the ``lsst.sphinxutils.ext.cppapi`` Sphinx extension."""
    app.setup_extension("breathe")
    app.add_domain(CppApiDomain, override=True)

    app.add_config_value("cppapi_xml_dir", "_doxygen/xml", "env", str)
    app.add_config_value("cppapi_output_dir", "cpp-api", "env", str)
    app.add_config_value("cppapi_root_namespaces", ["lsst"], "env", list)
    app.add_config_value("cppapi_other_namespaces", ["ast"], "env", list)
    app.add_config_value(
        "cppapi_exclude_patterns",
        [r"(^|::)(detail|details|impl)(::|$)", r"(^|::)_"],
        "env",
        list,
    )

    # Run after the default config-inited handlers so that Breathe's
    # configuration values exist.
    app.connect("config-inited", configure_breathe, priority=900)
    app.connect("builder-inited", generate_pages)
    app.connect("doctree-read", resolve_sphinx_links)

    app.add_directive("cppapi-namespace", CppApiNamespaceDirective)
    app.add_directive("cppapi-class", CppApiClassDirective)
    app.add_directive("cppapi-struct", CppApiStructDirective)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
