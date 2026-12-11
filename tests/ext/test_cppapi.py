"""Tests for lsst.sphinxutils.ext.cppapi (C++ API reference from Doxygen
XML).

The Doxygen XML of the test site is generated from the sources in
``tests/data/cppapi``.
"""

from __future__ import annotations

from pathlib import Path
from typing import IO

import pytest
from bs4 import BeautifulSoup
from sphinx.application import Sphinx

from lsst.sphinxutils.ext.cppapi._model import Compound, load_cpp_api, split_cpp_name
from lsst.sphinxutils.ext.cppapi._writer import GENERATED_MARKER, write_cpp_api

XML_DIR = Path(__file__).parent.parent / "roots" / "test-cppapi" / "_doxygen" / "xml"

EXCLUDE_PATTERNS = [r"(^|::)(detail|details|impl)(::|$)", r"(^|::)_"]


def load_demo() -> Compound:
    """Load the ``lsst`` namespace of the test XML."""
    (lsst,) = load_cpp_api(XML_DIR, root_namespaces=["lsst"], exclude_patterns=EXCLUDE_PATTERNS)
    return lsst


def test_split_cpp_name() -> None:
    """Names are split at ``::`` outside of template arguments."""
    assert split_cpp_name("lsst") == ["lsst"]
    assert split_cpp_name("lsst::geom::Box2I") == ["lsst", "geom", "Box2I"]
    assert split_cpp_name("a::B< c::D, 2 >::E") == ["a", "B< c::D, 2 >", "E"]


def test_load_cpp_api() -> None:
    """Only C++ namespaces and classes are loaded."""
    lsst = load_demo()
    assert lsst.name == "lsst"
    assert not lsst.has_members
    assert [n.name for n in lsst.namespaces] == ["lsst::demo"]

    (demo,) = lsst.namespaces
    assert demo.brief == "Demonstration package."
    assert demo.has_members
    # The Python class, the detail namespace, and the Python _private module
    # are left out. Nested classes (Box::Corner) are on their class's page.
    assert [(c.name, c.kind) for c in demo.classes] == [
        ("lsst::demo::Box", "class"),
        ("lsst::demo::LabeledBox", "class"),
        ("lsst::demo::Point", "class"),
        ("lsst::demo::Point< T, 2 >", "class"),
    ]
    assert demo.classes[0].brief == "An integer box."
    assert [n.name for n in demo.namespaces] == ["lsst::demo::geom"]
    assert demo.namespaces[0].short_name == "geom"


def test_load_cpp_api_missing_root() -> None:
    """Root namespaces that aren't in the XML are ignored."""
    assert load_cpp_api(XML_DIR, root_namespaces=["nonexistent", "lsst"])[0].name == "lsst"


def test_load_cpp_api_exclude() -> None:
    """Names matching exclude patterns are left out."""
    (lsst,) = load_cpp_api(XML_DIR, root_namespaces=["lsst"], exclude_patterns=[r"::geom$", r"Point"])
    (demo,) = lsst.namespaces
    assert [c.short_name for c in demo.classes] == ["Box", "LabeledBox"]
    # detail isn't excluded by these patterns
    assert [n.name for n in demo.namespaces] == ["lsst::demo::detail"]


def test_write_cpp_api(tmp_path: Path) -> None:
    """A page is written for each namespace and class."""
    lsst = load_demo()
    paths = write_cpp_api([lsst], tmp_path, intro="Intro.")
    assert sorted(p.relative_to(tmp_path).as_posix() for p in paths) == [
        "index.rst",
        "lsst/demo/Box.rst",
        "lsst/demo/LabeledBox.rst",
        "lsst/demo/Point-T-2.rst",
        "lsst/demo/Point.rst",
        "lsst/demo/geom/index.rst",
        "lsst/demo/index.rst",
        "lsst/index.rst",
    ]

    box = (tmp_path / "lsst/demo/Box.rst").read_text()
    assert box.startswith(GENERATED_MARKER)
    assert ".. cppapi-class:: lsst::demo::Box\n" in box

    demo = (tmp_path / "lsst/demo/index.rst").read_text()
    assert ".. cppapi-namespace:: lsst::demo\n" in demo
    assert ":doc:`Point\\< T, 2 > <Point-T-2>`" in demo
    assert "   Point< T, 2 > <Point-T-2>\n" in demo
    assert "   geom <geom/index>\n" in demo

    # The lsst namespace only has other namespaces
    assert "cppapi-namespace" not in (tmp_path / "lsst/index.rst").read_text()


def test_write_cpp_api_updates(tmp_path: Path) -> None:
    """Unchanged pages are kept and stale generated pages are removed."""
    lsst = load_demo()
    write_cpp_api([lsst], tmp_path)
    box = tmp_path / "lsst/demo/Box.rst"
    mtime = box.stat().st_mtime_ns
    handwritten = tmp_path / "lsst/demo/notes.rst"
    handwritten.write_text("Not generated.\n")

    # Drop the geom namespace and the Point classes
    demo = lsst.namespaces[0]
    demo.namespaces = []
    demo.classes = demo.classes[:2]
    write_cpp_api([lsst], tmp_path)

    assert box.stat().st_mtime_ns == mtime  # unchanged pages aren't rewritten
    assert not (tmp_path / "lsst/demo/Point.rst").exists()
    assert not (tmp_path / "lsst/demo/geom").exists()
    assert handwritten.exists()


def test_class_page_names_case_insensitive(tmp_path: Path) -> None:
    """Page names are unique on case-insensitive file systems."""
    namespace = Compound(
        refid="ns",
        kind="namespace",
        name="ns",
        classes=[
            Compound(refid="a", kind="class", name="ns::Box"),
            Compound(refid="b", kind="struct", name="ns::box"),
            Compound(refid="c", kind="class", name="ns::Index"),
        ],
    )
    paths = write_cpp_api([namespace], tmp_path)
    assert sorted(p.name for p in paths if p.parent.name == "ns") == [
        "Box.rst",
        "Index-2.rst",
        "box-2.rst",
        "index.rst",
    ]
    assert ".. cppapi-struct:: ns::box" in (tmp_path / "ns/box-2.rst").read_text()


@pytest.mark.sphinx("html", testroot="cppapi")
def test_cppapi_site(app: Sphinx, status: IO[str], warning: IO[str]) -> None:
    """Build the test site and check the rendered C++ API reference."""
    app.build()
    warnings = warning.getvalue()
    assert "WARNING" not in warnings, warnings

    outdir = Path(app.outdir)
    index = BeautifulSoup((outdir / "cpp-api/index.html").read_text(), "html.parser")
    assert [a.text for a in index.select("table.cppapi-summary a")] == [
        "lsst",
        "lsst::demo",
        "lsst::demo::geom",
    ]

    demo = BeautifulSoup((outdir / "cpp-api/lsst/demo/index.html").read_text(), "html.parser")
    ids = {tag["id"] for tag in demo.select("dt[id]")}
    # Members of the namespace
    assert "_CPPv4N4lsst4demo3addEii" in ids
    # Classes and the Python members are not rendered on the namespace page
    assert not any("Box" in i for i in ids)
    assert "version" not in demo.text
    assert "PyThing" not in demo.text

    box = BeautifulSoup((outdir / "cpp-api/lsst/demo/Box.html").read_text(), "html.parser")
    box_ids = {tag["id"] for tag in box.select("dt[id]")}
    assert "_CPPv4N4lsst4demo3BoxE" in box_ids
    assert "_CPPv4N4lsst4demo3Box6CornerE" in box_ids  # nested class
    assert "_CPPv4NK4lsst4demo3Box8getWidthEv" in box_ids
    assert "_CPPv4N4lsst4demo3Box12undocumentedEv" in box_ids
    assert "_CPPv4N4lsst4demo3Box8setWidthEi" in box_ids  # protected
    assert not any("_width" in i for i in box_ids)  # private

    # :cpp: roles in other pages resolve to the generated pages
    root = BeautifulSoup((outdir / "index.html").read_text(), "html.parser")
    hrefs = [a["href"] for a in root.select("a.reference.internal")]
    assert "cpp-api/lsst/demo/Box.html#_CPPv4N4lsst4demo3BoxE" in hrefs
    assert "cpp-api/lsst/demo/index.html#_CPPv4N4lsst4demo3addEii" in hrefs
