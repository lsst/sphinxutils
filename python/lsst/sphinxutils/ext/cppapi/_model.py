"""Read the C++ API structure (namespaces and classes) from Doxygen XML."""

from __future__ import annotations

__all__ = ["BaseRef", "Compound", "documented_namespace_members", "load_cpp_api", "split_cpp_name"]

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

CLASS_KINDS = ("class", "struct", "union")
"""Doxygen compound kinds that get their own class page."""

HEADER_SUFFIXES = (".h", ".hh", ".hpp", ".hxx")
"""Suffixes of C++ header files."""


@dataclass
class BaseRef:
    """A base class or subclass of a class."""

    name: str
    """C++ name, as Doxygen shows it, such as ``lsst::geom::Box2I`` or
    ``ImageBase< PixelT >``.
    """

    refid: str = ""
    """Doxygen ID of the class, if Doxygen documents it."""

    prot: str = "public"
    """Access of the inheritance: ``public``, ``protected``, or
    ``private``.
    """


@dataclass
class Compound:
    """A C++ namespace or class in the Doxygen XML."""

    refid: str
    """Doxygen ID of the compound, which is also the name of its XML file."""

    kind: str
    """Doxygen compound kind: ``namespace``, ``class``, ``struct``, or
    ``union``.
    """

    name: str
    """Fully-qualified C++ name, such as ``lsst::geom::Box2I``."""

    brief: str = ""
    """Brief description, as plain text."""

    namespaces: list[Compound] = field(default_factory=list)
    """Namespaces directly inside this namespace."""

    classes: list[Compound] = field(default_factory=list)
    """Classes, structs, and unions directly inside this namespace.

    Nested classes aren't listed because Breathe renders them on the page of
    their enclosing class.
    """

    has_members: bool = False
    """Whether the namespace has functions, typedefs, enums, variables, or
    a description of its own.
    """

    header: str = ""
    """Header that declares a class, such as ``lsst/geom/Box.h``, if it's
    known.
    """

    bases: list[BaseRef] = field(default_factory=list)
    """Base classes of a class."""

    derived: list[BaseRef] = field(default_factory=list)
    """Classes that inherit from a class."""

    @property
    def short_name(self) -> str:
        """Name without the enclosing namespace, such as ``Box2I``."""
        return split_cpp_name(self.name)[-1]

    @property
    def is_empty(self) -> bool:
        """Whether a namespace has nothing to document."""
        return not (self.has_members or self.classes or self.namespaces)


def split_cpp_name(name: str) -> list[str]:
    """Split a C++ name into its ``::``-separated components, ignoring
    separators inside template arguments.

    For example, ``a::B< c::D >::E`` is split into ``a``, ``B< c::D >``, and
    ``E``.
    """
    parts: list[str] = []
    depth = 0
    start = 0
    i = 0
    while i < len(name):
        char = name[i]
        if char == "<":
            depth += 1
        elif char == ">":
            depth -= 1
        elif depth == 0 and name.startswith("::", i):
            parts.append(name[start:i])
            i += 2
            start = i
            continue
        i += 1
    parts.append(name[start:])
    return parts


def load_cpp_api(
    xml_dir: Path,
    *,
    root_namespaces: Iterable[str],
    exclude_patterns: Iterable[str] = (),
) -> list[Compound]:
    """Load the tree of C++ namespaces and classes from Doxygen XML.

    Parameters
    ----------
    xml_dir
        Directory containing the Doxygen XML output (``index.xml`` and a
        file for each compound).
    root_namespaces
        Names of the top-level namespaces to load, such as ``lsst``.
    exclude_patterns
        Regular expressions matched (with `re.search`) against fully-qualified
        namespace and class names. Matching compounds, and everything inside
        them, are skipped.

    Returns
    -------
    namespaces
        The root namespaces that were found and aren't empty, in the order
        given by ``root_namespaces``.

    Notes
    -----
    Doxygen also processes Python code, and documents Python modules and
    classes as namespaces and classes. Only compounds with
    ``language="C++"`` are loaded, and members of C++ namespaces that are
    defined in Python files are ignored.
    """
    return _CppApiLoader(xml_dir, exclude_patterns).load(root_namespaces)


class _CppApiLoader:
    def __init__(self, xml_dir: Path, exclude_patterns: Iterable[str]) -> None:
        self._xml_dir = xml_dir
        self._exclude = [re.compile(p) for p in exclude_patterns]
        # Namespace refids by name, from the index
        self._namespace_ids: dict[str, str] = {}
        index = ElementTree.parse(xml_dir / "index.xml").getroot()
        for compound in index.iterfind("compound"):
            if compound.get("kind") == "namespace":
                name = compound.findtext("name", default="")
                self._namespace_ids.setdefault(name, compound.get("refid", ""))

    def load(self, root_namespaces: Iterable[str]) -> list[Compound]:
        roots = []
        for name in root_namespaces:
            refid = self._namespace_ids.get(name)
            if refid is None or self._is_excluded(name):
                continue
            namespace = self._load_namespace(refid, parent_name="")
            if namespace is not None:
                roots.append(namespace)
        return roots

    def _is_excluded(self, name: str) -> bool:
        return any(p.search(name) for p in self._exclude)

    def _parse(self, refid: str) -> ElementTree.Element | None:
        path = self._xml_dir / f"{refid}.xml"
        if not path.is_file():
            return None
        compounddef = ElementTree.parse(path).getroot().find("compounddef")
        if compounddef is None or compounddef.get("language") != "C++":
            return None
        return compounddef

    def _load_namespace(self, refid: str, parent_name: str) -> Compound | None:
        compounddef = self._parse(refid)
        if compounddef is None:
            return None
        name = compounddef.findtext("compoundname", default="")
        # Anonymous namespaces have the name of their enclosing namespace.
        if parent_name and not name.startswith(f"{parent_name}::"):
            return None

        namespace = Compound(
            refid=refid,
            kind="namespace",
            name=name,
            brief=_plain_text(compounddef.find("briefdescription")),
            has_members=(
                _has_content(compounddef.find("briefdescription"))
                or _has_content(compounddef.find("detaileddescription"))
                or bool(documented_namespace_members(compounddef))
            ),
        )
        for ref in compounddef.iterfind("innerclass"):
            if ref.get("prot", "public") != "public" or self._is_excluded(ref.text or ""):
                continue
            cls = self._load_class(ref.get("refid", ""))
            if cls is not None:
                namespace.classes.append(cls)
        for ref in compounddef.iterfind("innernamespace"):
            if self._is_excluded(ref.text or ""):
                continue
            child = self._load_namespace(ref.get("refid", ""), parent_name=name)
            if child is not None and not child.is_empty:
                namespace.namespaces.append(child)

        namespace.classes.sort(key=lambda c: c.name.lower())
        namespace.namespaces.sort(key=lambda n: n.name.lower())
        return namespace

    def _load_class(self, refid: str) -> Compound | None:
        compounddef = self._parse(refid)
        if compounddef is None or compounddef.get("kind") not in CLASS_KINDS:
            return None
        location = compounddef.find("location")
        header = location.get("file", "") if location is not None else ""
        # Doxygen strips the package's include directory from the path, but
        # some packages have headers in other include directories.
        if header.startswith("include/") or "/include/" in header:
            header = header.rpartition("include/")[2]
        return Compound(
            refid=refid,
            kind=compounddef.get("kind", "class"),
            name=compounddef.findtext("compoundname", default=""),
            brief=_plain_text(compounddef.find("briefdescription")),
            header=header if header.endswith(HEADER_SUFFIXES) else "",
            bases=[_base_ref(ref) for ref in compounddef.iterfind("basecompoundref")],
            derived=[
                _base_ref(ref)
                for ref in compounddef.iterfind("derivedcompoundref")
                if "." not in (ref.text or "")
            ],
        )


def documented_namespace_members(compounddef: ElementTree.Element) -> list[ElementTree.Element]:
    r"""Select the members of a namespace that are documented on its page.

    Parameters
    ----------
    compounddef
        The ``compounddef`` element of a namespace.

    Returns
    -------
    memberdefs
        The ``memberdef`` elements of the documented members.

    Notes
    -----
    Left out are:

    - Members that aren't public, or that are defined in a Python module
      that Doxygen merged into the namespace.
    - Explicit template instantiations, which Doxygen documents as
      functions but aren't valid declarations.
    - Doxygen's copies of functions that are related to a class (with
      ``\relates`` or a friend declaration), which have the ID of the
      class and duplicate the namespace's own declaration.
    """
    prefix = f"{compounddef.get('id', '')}_"
    memberdefs = list(compounddef.iterfind("sectiondef/memberdef"))
    own_signatures = {_signature(m) for m in memberdefs if m.get("id", "").startswith(prefix)}
    return [
        m
        for m in memberdefs
        if _is_cpp_member(m)
        and not _is_explicit_instantiation(m)
        and (m.get("id", "").startswith(prefix) or _signature(m) not in own_signatures)
    ]


def _base_ref(ref: ElementTree.Element) -> BaseRef:
    """Read a base class or subclass of a C++ class.

    Doxygen sometimes resolves the name of a C++ base class to a Python
    class with the same name, such as ``lsst.sphgeom._continue_class.Region``.
    Such references get the unqualified name, and no ID.
    """
    name = ref.text or ""
    if "." in name:
        return BaseRef(name=name.rpartition(".")[2], prot=ref.get("prot", "public"))
    return BaseRef(name=name, refid=ref.get("refid", ""), prot=ref.get("prot", "public"))


def _signature(memberdef: ElementTree.Element) -> tuple[str, str]:
    """Name and arguments of a namespace member."""
    return memberdef.findtext("name", default=""), memberdef.findtext("argsstring", default="")


def _is_explicit_instantiation(memberdef: ElementTree.Element) -> bool:
    """Whether a member is an explicit template instantiation, such as
    ``template int f<int>(int);``.
    """
    definition = memberdef.findtext("definition", default="")
    return definition.startswith("template ") and memberdef.find("templateparamlist") is None


def _is_cpp_member(memberdef: ElementTree.Element) -> bool:
    """Whether a namespace member is public and is defined in C++ code, not
    in a Python module that Doxygen merged into the namespace.
    """
    if memberdef.get("prot", "public") != "public":
        return False
    location = memberdef.find("location")
    return location is None or not location.get("file", "").endswith(".py")


def _has_content(element: ElementTree.Element | None) -> bool:
    return bool(_plain_text(element))


def _plain_text(element: ElementTree.Element | None) -> str:
    """Text of a Doxygen description, with whitespace collapsed."""
    if element is None:
        return ""
    return " ".join("".join(element.itertext()).split())
