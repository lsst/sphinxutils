"""Tests for lsst.sphinxutils.ext.cppapi (C++ API reference from Doxygen
XML).

The Doxygen XML of the test site is generated from the sources in
``tests/data/cppapi``.
"""

from __future__ import annotations

import copy
import shutil
from collections.abc import Callable
from io import StringIO
from pathlib import Path
from xml.etree import ElementTree

import pytest
from bs4 import BeautifulSoup
from sphinx.application import Sphinx
from sphinx.domains.cpp import CPPDomain
from sphinx.testing.util import SphinxTestApp

from lsst.sphinxutils.ext.cppapi._domain import CppApiDomain
from lsst.sphinxutils.ext.cppapi._model import (
    BaseRef,
    Compound,
    documented_namespace_members,
    load_cpp_api,
    split_cpp_name,
)
from lsst.sphinxutils.ext.cppapi._writer import GENERATED_MARKER, namespace_label, write_cpp_api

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
    box, labeled_box = demo.classes[:2]
    assert box.brief == "An integer box."
    assert box.header == "lsst/demo/Box.h"
    assert box.bases == []
    assert box.derived == [BaseRef("lsst::demo::LabeledBox", "classlsst_1_1demo_1_1_labeled_box")]
    assert labeled_box.bases == [BaseRef("lsst::demo::Box", "classlsst_1_1demo_1_1_box")]
    assert [n.name for n in demo.namespaces] == ["lsst::demo::geom"]
    assert demo.namespaces[0].short_name == "geom"


def test_documented_namespace_members() -> None:
    """Python members, explicit template instantiations, and Doxygen's
    copies of related functions aren't documented.
    """
    compounddef = ElementTree.parse(XML_DIR / "namespacelsst_1_1demo.xml").getroot().find("compounddef")
    assert compounddef is not None
    members = documented_namespace_members(compounddef)
    assert [(m.findtext("name"), m.get("id", "").split("_1a")[0]) for m in members] == [
        ("operator==", "namespacelsst_1_1demo"),
        ("add", "namespacelsst_1_1demo"),
        ("twice", "namespacelsst_1_1demo"),
    ]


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
        "hierarchy.rst",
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
    assert "``#include <lsst/demo/Box.h>``" in box

    hierarchy = (tmp_path / "hierarchy.rst").read_text()
    assert (
        "- :doc:`lsst::demo::Box <lsst/demo/Box>`\n"
        "\n"
        "  - :doc:`lsst::demo::LabeledBox <lsst/demo/LabeledBox>`\n"
    ) in hierarchy
    index = (tmp_path / "index.rst").read_text()
    assert "   Class hierarchy <hierarchy>\n" in index

    demo = (tmp_path / "lsst/demo/index.rst").read_text()
    assert ".. _cpp-api-lsst-demo:\n" in demo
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


def test_namespace_label() -> None:
    """Labels are made from the components of the namespace name."""
    assert namespace_label("lsst::afw::table") == "cpp-api-lsst-afw-table"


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
def test_cppapi_site(app: Sphinx, status: StringIO, warning: StringIO) -> None:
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
    # Members of the namespace, without the explicit instantiation of twice
    # and the class's copy of operator==
    assert ids == {
        "_CPPv4N4lsst4demoE",
        "_CPPv4N4lsst4demo3addEii",
        "_CPPv4I0EN4lsst4demo5twiceE1T1T",
        "_CPPv4N4lsst4demoeqERK3BoxRK3Box",
    }
    # Classes and the Python members and docstring are not rendered on the
    # namespace page
    assert "_CPPv4N4lsst4demo3BoxE" not in ids
    assert "version" not in demo.text
    assert "PyThing" not in demo.text
    assert "Python side" not in demo.text

    box = BeautifulSoup((outdir / "cpp-api/lsst/demo/Box.html").read_text(), "html.parser")
    box_ids = {tag["id"] for tag in box.select("dt[id]")}
    assert "_CPPv4N4lsst4demo3BoxE" in box_ids
    assert "_CPPv4N4lsst4demo3Box6CornerE" in box_ids  # nested class
    assert "_CPPv4NK4lsst4demo3Box8getWidthEv" in box_ids
    assert "_CPPv4N4lsst4demo3Box12undocumentedEv" in box_ids
    assert "_CPPv4N4lsst4demo3Box8setWidthEi" in box_ids  # protected
    assert not any("_width" in i for i in box_ids)  # private
    assert "#include <lsst/demo/Box.h>" in box.text
    # @sphinxref links in the documentation are references to labels
    widths = [a for a in box.select("a.reference.internal") if a["href"] == "../../../index.html#demo-widths"]
    assert [a.text for a in widths] == ["Box widths", "its conventions"]
    assert not box.select('a[href^="sphinx:"]')

    hierarchy = BeautifulSoup((outdir / "cpp-api/hierarchy.html").read_text(), "html.parser")
    links = [a.text for a in hierarchy.select("div.body li a")]
    assert links == ["lsst::demo::Box", "lsst::demo::LabeledBox"]

    # :cpp: roles in other pages resolve to the generated pages
    root = BeautifulSoup((outdir / "index.html").read_text(), "html.parser")
    hrefs = [a["href"] for a in root.select("a.reference.internal")]
    assert "cpp-api/lsst/demo/Box.html#_CPPv4N4lsst4demo3BoxE" in hrefs
    assert "cpp-api/lsst/demo/index.html#_CPPv4N4lsst4demo3addEii" in hrefs
    assert "cpp-api/lsst/demo/index.html#cpp-api-lsst-demo" in hrefs


def test_cppapi_repeated_members(
    make_app: Callable[..., SphinxTestApp], rootdir: Path, tmp_path: Path
) -> None:
    """Members that Doxygen defines more than once are rendered once."""
    srcdir = tmp_path / "cppapi"
    shutil.copytree(rootdir / "test-cppapi", srcdir)
    box_path = srcdir / "_doxygen/xml/classlsst_1_1demo_1_1_box.xml"
    box_xml = ElementTree.parse(box_path)
    sectiondef = box_xml.find("compounddef/sectiondef[@kind='public-func']")
    assert sectiondef is not None
    memberdef = sectiondef.find("memberdef")
    assert memberdef is not None
    sectiondef.append(copy.deepcopy(memberdef))
    box_xml.write(box_path)

    app = make_app("html", srcdir=srcdir)
    app.build()
    assert "Duplicate C++ declaration" not in app.warning.getvalue()
    box = BeautifulSoup((Path(app.outdir) / "cpp-api/lsst/demo/Box.html").read_text(), "html.parser")
    ids = [tag["id"] for tag in box.select("dt[id]")]
    assert ids.count("_CPPv4N4lsst4demo3Box3BoxEi") == 1


@pytest.mark.parametrize("fixed", [True, False])
def test_parallel_redeclarations(
    make_app: Callable[..., SphinxTestApp],
    rootdir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fixed: bool,
) -> None:
    """Redeclarations aren't copied when parallel reads are merged, unlike
    with Sphinx's C++ domain.
    """
    srcdir = tmp_path / "cppapi"
    shutil.copytree(rootdir / "test-cppapi", srcdir)
    docnames = [f"page{i}" for i in range(60)]
    for docname in docnames:
        # The second declaration redeclares the first one.
        (srcdir / f"{docname}.rst").write_text(
            f"{docname}\n=====\n\n.. cpp:function:: void {docname}()\n\n.. cpp:function:: void {docname}()\n"
        )
    with (srcdir / "index.rst").open("a") as f:
        f.write("".join(f"   {docname}\n" for docname in docnames))

    if not fixed:
        monkeypatch.setattr(CppApiDomain, "merge_domaindata", CPPDomain.merge_domaindata)
    app = make_app("html", srcdir=srcdir, parallel=2)
    app.build()

    root = app.env.domaindata["cpp"]["root_symbol"]
    redeclarations = [s for s in root.get_all_symbols() if s.isRedeclaration]
    if fixed:
        assert len(redeclarations) == len(docnames)
    else:
        assert len(redeclarations) > len(docnames)


def test_cppapi_python_bases(make_app: Callable[..., SphinxTestApp], rootdir: Path, tmp_path: Path) -> None:
    """Base classes that Doxygen resolves to Python classes get their C++
    name back, and Python subclasses are left out.
    """
    srcdir = tmp_path / "cppapi"
    shutil.copytree(rootdir / "test-cppapi", srcdir)
    xml_dir = srcdir / "_doxygen/xml"
    labeled_box_path = xml_dir / "classlsst_1_1demo_1_1_labeled_box.xml"
    labeled_box_xml = ElementTree.parse(labeled_box_path)
    base = labeled_box_xml.find("compounddef/basecompoundref")
    assert base is not None
    base.text = "lsst.demo._continue_class.Box"
    base.set("refid", "classlsst_1_1demo_1_1_py_thing")
    labeled_box_xml.write(labeled_box_path)
    box_path = xml_dir / "classlsst_1_1demo_1_1_box.xml"
    box_xml = ElementTree.parse(box_path)
    derived = box_xml.find("compounddef/derivedcompoundref")
    assert derived is not None
    python_derived = copy.deepcopy(derived)
    python_derived.text = "lsst.demo.PyThing"
    python_derived.set("refid", "classlsst_1_1demo_1_1_py_thing")
    compounddef = box_xml.find("compounddef")
    assert compounddef is not None
    compounddef.insert(list(compounddef).index(derived) + 1, python_derived)
    box_xml.write(box_path)

    (lsst,) = load_cpp_api(xml_dir, root_namespaces=["lsst"], exclude_patterns=EXCLUDE_PATTERNS)
    labeled_box = next(c for c in lsst.namespaces[0].classes if c.short_name == "LabeledBox")
    assert labeled_box.bases == [BaseRef("Box")]

    app = make_app("html", srcdir=srcdir)
    app.build()
    assert "WARNING" not in app.warning.getvalue(), app.warning.getvalue()
    outdir = Path(app.outdir) / "cpp-api/lsst/demo"
    labeled_box_html = BeautifulSoup((outdir / "LabeledBox.html").read_text(), "html.parser")
    signature = labeled_box_html.select_one("dt#_CPPv4N4lsst4demo10LabeledBoxE")
    assert signature is not None
    assert "public Box" in " ".join(signature.get_text(" ").split())
    assert "PyThing" not in (outdir / "Box.html").read_text()
