"""Tests for lsst.sphinxutils.ext.autoprogram (the autoprogram directive)."""

from __future__ import annotations

import argparse
from typing import IO

import pytest
from bs4 import BeautifulSoup
from sphinx.application import Sphinx
from sphinx.util import logging

from lsst.sphinxutils.ext.autoprogram import render_parser


def test_render_parser() -> None:
    """Test the reStructuredText for a parser without groups."""
    parser = argparse.ArgumentParser(prog="tool", description="Do things.")
    parser.add_argument("input", help="Input file.")
    parser.add_argument("-n", "--number", type=int, default=3, help="Count (default: %(default)s).")
    parser.add_argument("--dry-run", action="store_true")
    lines = list(render_parser(parser))
    assert lines[:4] == ["tool", "????", "", ".. program:: tool"]
    assert "   usage: tool [-h] [-n NUMBER] [--dry-run] input" in lines
    assert ".. option:: input" in lines
    assert ".. option:: -n NUMBER, --number NUMBER" in lines
    assert "   Count (default: 3)." in lines
    assert ".. option:: --dry-run" in lines
    assert ".. option:: -h, --help" in lines


def test_render_parser_underscores() -> None:
    """Underscores at the end of words in help texts aren't references,
    except in the usage, which is literal.
    """
    parser = argparse.ArgumentParser(prog="tool")
    parser.add_argument(
        "--prefix_", default="injected_", help="Prefix (default: %(default)s), see ``a_`` and `b`_."
    )
    lines = list(render_parser(parser))
    assert "   usage: tool [-h] [--prefix_ PREFIX_]" in lines
    assert r"   Prefix (default: injected\_), see ``a_`` and `b`_." in lines


@pytest.mark.sphinx("html", testroot="autoprogram")
def test_autoprogram(app: Sphinx, status: IO[str], warning: IO[str]) -> None:
    """Test the autoprogram directive on a test site."""
    logging.setup(app, status, warning)
    app.builder.build_all()

    # In particular, the script page has a title for the toctree
    assert warning.getvalue() == ""

    index = BeautifulSoup((app.outdir / "index.html").read_text(), "html.parser")
    assert [a.text for a in index.select("div.toctree-wrapper a")][0] == "convert.py"

    page = BeautifulSoup((app.outdir / "scripts" / "convert.html").read_text(), "html.parser")
    assert page.h1.text.rstrip("¶#") == "convert.py"
    assert [h.text.rstrip("¶#") for h in page.find_all("h2")] == [
        "positional arguments",
        "options",
        "Output options",
    ]
    options = {dt.get("id"): dt.text.strip().rstrip("¶#") for dt in page.select("dl.option > dt")}
    assert options["cmdoption-convert.py-o"] == "-o FILE, --output FILE"
    assert options["cmdoption-convert.py-arg-repo"] == "repo"
    assert "cmdoption-convert.py-hidden" not in options
    assert "Output file (default: out.fits)." in page.text
    # Help and descriptions are reStructuredText
    assert page.find("em", string="catalogs") is not None
    assert "See the user guide for more." in page.text
