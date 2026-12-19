"""Tests for lsst.sphinxutils.ext.pyrefs (resolving ambiguous Python
cross-references).
"""

from __future__ import annotations

from typing import IO

import pytest
from bs4 import BeautifulSoup
from sphinx.application import Sphinx
from sphinx.util import logging

from lsst.sphinxutils.ext.pyrefs import select_nearest_targets

TARGETS = [
    ("lsst.daf.butler.Config", 1),
    ("lsst.daf.butler._config.Config", 2),
    ("lsst.pex.config.Config", 3),
    ("lsst.pex.config.config.Config", 4),
]


def test_select_nearest_targets() -> None:
    """Targets in the package of the reference win, public and re-exported
    names first.
    """
    assert select_nearest_targets("lsst.daf.butler.datastores", TARGETS) == [TARGETS[0]]
    assert select_nearest_targets("lsst.pex.config", TARGETS) == [TARGETS[2]]


def test_select_nearest_targets_ambiguous() -> None:
    """Targets that are equally near are kept, but private names are
    dropped.
    """
    expected = [TARGETS[0], TARGETS[2], TARGETS[3]]
    assert select_nearest_targets("lsst.faro.base", TARGETS) == expected
    assert select_nearest_targets(None, TARGETS) == expected


def test_select_nearest_targets_different_objects() -> None:
    """Targets in the same package aren't merged unless one name only adds
    module components to the other.
    """
    targets = [("lsst.daf.butler.registry.Foo", 1), ("lsst.daf.butler.Bar.Foo", 2)]
    assert select_nearest_targets("lsst.daf.butler", targets) == targets
    targets = [("lsst.daf.butler.registry.Foo", 1), ("lsst.daf.butler.Foo", 2)]
    assert select_nearest_targets("lsst.daf.butler", targets) == targets[1:]


def test_select_nearest_targets_single() -> None:
    """A single target, even a private one, is kept."""
    assert select_nearest_targets("lsst.pex.config", TARGETS[1:2]) == TARGETS[1:2]
    assert select_nearest_targets("lsst.pex.config", []) == []


@pytest.mark.sphinx("html", testroot="pyrefs")
def test_pyrefs(app: Sphinx, status: IO[str], warning: IO[str]) -> None:
    """Test the pyrefs extension on a test site."""
    logging.setup(app, status, warning)
    app.builder.build_all()

    soup = BeautifulSoup((app.outdir / "index.html").read_text(), "html.parser")
    paragraphs = {p.text.split(":")[0]: p for p in soup.find_all("p") if p.text.startswith("Reference")}
    assert paragraphs["Reference from pkg_a"].a["href"] == "#pkg_a.Config"
    assert paragraphs["Reference from pkg_b"].a["href"] == "#pkg_b.Config"

    # pkg_c is equally far from both packages
    messages = [line for line in warning.getvalue().splitlines() if "more than one target" in line]
    assert len(messages) == 1
    assert "pkg_a.Config, pkg_b.Config" in messages[0]
