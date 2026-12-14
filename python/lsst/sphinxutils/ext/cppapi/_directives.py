"""Directives that render namespaces and classes with Breathe, filtering out
content that Doxygen duplicates.
"""

from __future__ import annotations

__all__ = ["CppApiClassDirective", "CppApiNamespaceDirective", "CppApiStructDirective"]

from pathlib import Path
from typing import TYPE_CHECKING, cast
from xml.etree import ElementTree

from breathe import parser
from breathe.directives import BaseDirective
from breathe.directives.class_like import DoxygenClassDirective, DoxygenStructDirective
from breathe.directives.content_block import DoxygenNamespaceDirective, create_render_filter
from breathe.file_state_cache import MTimeError
from breathe.project import ProjectError
from breathe.renderer import filter
from breathe.renderer.mask import NullMaskFactory
from breathe.renderer.target import create_target_handler
from docutils.parsers.rst.directives import unchanged_required

from ._model import documented_namespace_members

if TYPE_CHECKING:
    from breathe.directives.class_like import DoxClassOptions
    from breathe.directives.content_block import DoxContentBlockOptions
    from breathe.project import ProjectOptions
    from docutils.nodes import Node


def _is_foreign_class_member(nstack: filter.NodeStack) -> bool:
    r"""Whether a node is a class member that Doxygen copied into the class
    from another compound, or a related function.

    Doxygen copies the members of a class template into its partial and
    explicit specializations, even though specializations don't have the
    members of the primary template. Members are only rendered in the
    compound whose ID is a prefix of the member's ID, so each is documented
    once.

    Related functions (``\relates``) are documented in their namespace,
    which is their actual C++ scope.
    """
    node = nstack.node
    if isinstance(node, parser.Node_sectiondefType):
        return node.kind == parser.DoxSectionKind.related
    if not isinstance(node, parser.Node_memberdefType):
        return False
    compounddef = nstack.ancestor(2)
    return isinstance(compounddef, parser.Node_compounddefType) and not node.id.startswith(
        f"{compounddef.id}_"
    )


def _fix_python_bases(compounddef: parser.Node_compounddefType) -> None:
    """Fix the Python classes in the base classes and subclasses of a class.

    Doxygen sometimes resolves the name of a C++ base class to a Python
    class with the same name, such as ``Region`` in ``lsst::sphgeom`` to
    ``lsst.sphgeom._continue_class.Region``. Sphinx can't parse a
    declaration with that name, and then puts the members of the class in a
    scope that's shared with other such classes, where they clash. These
    base classes get their unqualified name back, which is what the C++
    code has. Python subclasses are removed.

    Breathe renders base classes from the parsed XML, before it filters
    nodes, so the parsed XML is changed. Breathe caches it for other
    directives that render the same XML.
    """
    for ref in compounddef.basecompoundref:
        ref[0] = ref[0].rpartition(".")[2]
    compounddef.derivedcompoundref[:] = [ref for ref in compounddef.derivedcompoundref if "." not in ref[0]]


class _CppApiDirective(BaseDirective):
    """Shared implementation of the cppapi directives.

    Members that Doxygen defines more than once in a compound, which happens
    when it reads the same header through two paths, are only rendered once.
    """

    kind: str

    xml_dir: Path
    """Doxygen XML directory of the project."""

    def make_filter(self) -> filter.DoxFilter:
        """Make Breathe's render filter for the compound."""
        raise NotImplementedError

    def skip(self, nstack: filter.NodeStack) -> bool:
        """Whether to leave a node out, beyond what Breathe's filter does."""
        return False

    def prepare(self, compounddef: parser.Node_compounddefType) -> None:
        """Change the parsed XML of the compound before it's rendered."""

    def run(self) -> list[Node]:
        name = self.arguments[0]
        try:
            project_info = self.project_info_factory.create_project_info(cast("ProjectOptions", self.options))
        except ProjectError as e:
            return self.create_warning(None, kind=self.kind).warn(f"{self.name}: {e}")

        try:
            d_index = self.get_doxygen_index(project_info)
        except MTimeError as e:
            return self.create_warning(None, kind=self.kind).warn(f"{self.name}: {e}")

        matches = list(filter.compound_finder_filter(name, self.kind, d_index))
        if not matches:
            warning = self.create_warning(project_info, name=name, kind=self.kind)
            return warning.warn(f'{self.name}: Cannot find {self.kind} "{{name}}" {{tail}}')

        self.xml_dir = Path(project_info.project_path())
        compound = matches[0][0].value
        assert isinstance(compound, parser.Node_CompoundType)
        for compounddef in self.dox_parser.parse_compound(compound.refid, project_info).root.compounddef:
            self.prepare(compounddef)
        render_filter = self.make_filter()
        # First memberdef node with each ID
        first_members: dict[str, object] = {}

        def is_repeated(nstack: filter.NodeStack) -> bool:
            node = nstack.node
            if not isinstance(node, parser.Node_memberdefType):
                return False
            return first_members.setdefault(node.id, node) is not node

        return self.render(
            matches[0],
            project_info,
            lambda nstack: not self.skip(nstack) and not is_repeated(nstack) and render_filter(nstack),
            create_target_handler(self.options, self.env),
            NullMaskFactory(),
            self.directive_args,
        )


class CppApiNamespaceDirective(_CppApiDirective, DoxygenNamespaceDirective):
    """Render the description and members (functions, typedefs, enums, and
    variables) of a namespace.

    Unlike ``doxygennamespace``, classes and inner namespaces aren't rendered
    because they have their own pages, only members selected by
    `documented_namespace_members` are rendered, and Python docstrings are
    left out of the description.
    """

    option_spec = {
        "path": unchanged_required,
        "project": unchanged_required,
    }

    def make_filter(self) -> filter.DoxFilter:
        # IDs of the documented members, by namespace ID
        self._documented_ids: dict[str, set[str]] = {}
        self.options.update({"members": None, "undoc-members": None})
        return create_render_filter(self.app, "namespace", cast("DoxContentBlockOptions", self.options))

    def skip(self, nstack: filter.NodeStack) -> bool:
        if nstack.stack[0].tag in ("innerclass", "innernamespace"):
            return True
        node = nstack.node
        if nstack.stack[0].tag == "verbatim":
            # Doxygen adds the docstring of a Python module to the
            # description of the namespace as a verbatim block.
            return not any(isinstance(item.value, parser.Node_memberdefType) for item in nstack.stack)
        if not isinstance(node, parser.Node_memberdefType):
            return False
        compounddef = nstack.ancestor(2)
        if not isinstance(compounddef, parser.Node_compounddefType):
            return False
        if compounddef.id not in self._documented_ids:
            xml = ElementTree.parse(self.xml_dir / f"{compounddef.id}.xml").getroot().find("compounddef")
            members = documented_namespace_members(xml) if xml is not None else []
            self._documented_ids[compounddef.id] = {m.get("id", "") for m in members}
        return node.id not in self._documented_ids[compounddef.id]


class CppApiClassDirective(_CppApiDirective, DoxygenClassDirective):
    """Render a class, like ``doxygenclass``, but only with members that are
    declared by the class.
    """

    def make_filter(self) -> filter.DoxFilter:
        return filter.create_class_filter(self.app, self.arguments[0], cast("DoxClassOptions", self.options))

    def skip(self, nstack: filter.NodeStack) -> bool:
        return _is_foreign_class_member(nstack)

    def prepare(self, compounddef: parser.Node_compounddefType) -> None:
        _fix_python_bases(compounddef)


class CppApiStructDirective(_CppApiDirective, DoxygenStructDirective):
    """Render a struct, like ``doxygenstruct``, but only with members that are
    declared by the struct.
    """

    def make_filter(self) -> filter.DoxFilter:
        return filter.create_class_filter(self.app, self.arguments[0], cast("DoxClassOptions", self.options))

    def skip(self, nstack: filter.NodeStack) -> bool:
        return _is_foreign_class_member(nstack)

    def prepare(self, compounddef: parser.Node_compounddefType) -> None:
        _fix_python_bases(compounddef)
