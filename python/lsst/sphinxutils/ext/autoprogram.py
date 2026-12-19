"""Sphinx extension that documents the command-line interface of a script
from its `argparse.ArgumentParser`.

This provides the subset of the ``autoprogram`` directive of
sphinxcontrib-autoprogram that the script topics of the Science Pipelines
use, so that the documentation doesn't depend on that package:

.. code-block:: rst

   .. autoprogram:: lsst.verify.bin.dispatchverify:build_argparser()
      :prog: dispatch_verify.py
      :groups:

The argument is a module and a Python expression, evaluated in the namespace
of the module, that returns the parser. The directive renders the program
name as a title, the usage, the description, an ``option`` for each argument
(in a section for each argument group with the ``groups`` option), and the
epilog.
"""

from __future__ import annotations

__all__ = ["AutoprogramDirective", "render_parser"]

import argparse
import importlib
import re
import textwrap
from collections.abc import Iterator

from docutils import nodes
from docutils.parsers.rst import directives
from docutils.statemachine import StringList
from sphinx.application import Sphinx
from sphinx.util.docutils import SphinxDirective
from sphinx.util.nodes import nested_parse_with_titles
from sphinx.util.typing import ExtensionMetadata

from ..version import __version__

_TITLE_CHAR = "?"
"""Underline character of the program title."""

_GROUP_CHAR = "~"
"""Underline character of the titles of argument groups."""

_TRAILING_UNDERSCORE_PATTERN = re.compile(r"(?<=\w)_(?![\w`])")
"""Underscore at the end of a word, outside of a reStructuredText literal or
link.
"""


def _text(text: str, indent: str = "", *, literal: bool = False) -> Iterator[str]:
    """Lines of text that can contain reStructuredText markup, unless
    ``literal``.

    Help texts are written for the terminal, so underscores at the end of
    words, such as in ``(default: prefix_)``, are escaped rather than being
    reStructuredText references.
    """
    for line in textwrap.dedent(text).strip("\n").splitlines():
        if not literal:
            line = _TRAILING_UNDERSCORE_PATTERN.sub(r"\\_", line)
        yield f"{indent}{line}".rstrip()
    yield ""


def _option_names(formatter: argparse.HelpFormatter, action: argparse.Action) -> str:
    """Names of an argument, for the ``option`` directive, such as
    ``-o FILE, --output FILE``.
    """
    if not action.option_strings:
        metavar = action.metavar or action.dest
        return " ".join(metavar) if isinstance(metavar, tuple) else metavar
    if action.nargs == 0:
        return ", ".join(action.option_strings)
    args = formatter._format_args(action, formatter._get_default_metavar_for_optional(action))
    return ", ".join(f"{name} {args}" for name in action.option_strings)


def _render_actions(parser: argparse.ArgumentParser, actions: list[argparse.Action]) -> Iterator[str]:
    formatter = parser._get_formatter()
    for action in actions:
        if action.help == argparse.SUPPRESS:
            continue
        yield f".. option:: {_option_names(formatter, action)}"
        yield ""
        if action.help:
            yield from _text(formatter._expand_help(action), indent="   ")


def render_parser(parser: argparse.ArgumentParser, *, groups: bool = False) -> Iterator[str]:
    """Render the reStructuredText that documents an argument parser.

    Parameters
    ----------
    parser
        The argument parser of the program.
    groups
        Whether to document the arguments of each argument group in a
        section titled after the group.

    Yields
    ------
    line
        Lines of reStructuredText.
    """
    yield parser.prog
    yield _TITLE_CHAR * len(parser.prog)
    yield ""
    yield f".. program:: {parser.prog}"
    yield ""
    yield ".. code-block:: console"
    yield ""
    yield from _text(parser.format_usage(), indent="   ", literal=True)
    if parser.description:
        yield from _text(parser.description)
    if groups:
        for group in parser._action_groups:
            actions = [a for a in group._group_actions if a.help != argparse.SUPPRESS]
            if not actions:
                continue
            title = group.title or ""
            yield title
            yield _GROUP_CHAR * len(title)
            yield ""
            if group.description:
                yield from _text(group.description)
            yield from _render_actions(parser, actions)
    else:
        yield from _render_actions(parser, parser._actions)
    if parser.epilog:
        yield from _text(parser.epilog)


class AutoprogramDirective(SphinxDirective):
    """``autoprogram`` directive that documents the command-line interface
    of a script.
    """

    has_content = False
    required_arguments = 1
    option_spec = {
        "prog": directives.unchanged_required,
        "groups": directives.flag,
    }

    def run(self) -> list[nodes.Node]:
        module_name, _, expression = self.arguments[0].partition(":")
        if not expression:
            raise self.error(
                f"autoprogram argument must be of the form module:expression, not {self.arguments[0]!r}"
            )
        try:
            parser = eval(expression, vars(importlib.import_module(module_name)))
        except Exception as e:
            raise self.error(f"autoprogram can't make the argument parser {self.arguments[0]!r}: {e}") from e
        if not isinstance(parser, argparse.ArgumentParser):
            raise self.error(f"autoprogram: {self.arguments[0]!r} isn't an argparse.ArgumentParser")
        if "prog" in self.options:
            parser.prog = self.options["prog"]

        source, _ = self.get_source_info()
        content = StringList(list(render_parser(parser, groups="groups" in self.options)), source=source)
        container = nodes.section()
        container.document = self.state.document
        nested_parse_with_titles(self.state, content, container)
        return container.children


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set up the ``lsst.sphinxutils.ext.autoprogram`` extension."""
    app.add_directive("autoprogram", AutoprogramDirective)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
