"""Turn links to Sphinx labels in Doxygen documentation into references."""

from __future__ import annotations

__all__ = ["SPHINX_LINK_SCHEME", "resolve_sphinx_links"]

from typing import TYPE_CHECKING

from docutils import nodes
from sphinx import addnodes

if TYPE_CHECKING:
    from sphinx.application import Sphinx

SPHINX_LINK_SCHEME = "sphinx:"
"""URL scheme of the links that the ``@sphinxref`` Doxygen alias writes,
such as ``sphinx:lsst.afw.table-field-names``.
"""


def resolve_sphinx_links(app: Sphinx, doctree: nodes.document) -> None:
    """Replace links to ``sphinx:<label>`` URLs with references to the
    labels, like the ``:ref:`` role makes.

    The ``@sphinxref{label}`` and ``@sphinxref{label,text}`` Doxygen aliases
    write these links, which Breathe renders as external links. A link
    whose text is its label gets the title of the label's section, like
    ``:ref:`label```; other links keep their text, like
    ``:ref:`text <label>```.

    This is connected to the ``doctree-read`` event.
    """
    for reference in list(doctree.findall(nodes.reference)):
        uri = reference.get("refuri", "")
        if not uri.startswith(SPHINX_LINK_SCHEME):
            continue
        label = uri.removeprefix(SPHINX_LINK_SCHEME)
        text = reference.astext()
        xref = addnodes.pending_xref(
            "",
            nodes.inline(text, text, classes=["xref", "std", "std-ref"]),
            refdomain="std",
            reftype="ref",
            reftarget=label.lower(),
            refexplicit=text != label,
            refwarn=True,
            refdoc=app.env.docname,
        )
        reference.replace_self(xref)
