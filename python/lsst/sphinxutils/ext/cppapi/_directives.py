"""Directives that render namespaces and classes with Breathe, filtering out
content that Doxygen duplicates.
"""

from __future__ import annotations

__all__ = ["CppApiClassDirective", "CppApiNamespaceDirective", "CppApiStructDirective"]

from typing import TYPE_CHECKING, cast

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

if TYPE_CHECKING:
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


class _CppApiDirective(BaseDirective):
    """Shared implementation of the cppapi directives."""

    kind: str

    def make_filter(self) -> filter.DoxFilter:
        """Make Breathe's render filter for the compound."""
        raise NotImplementedError

    def skip(self, nstack: filter.NodeStack) -> bool:
        """Whether to leave a node out, beyond what Breathe's filter does."""
        return False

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

        render_filter = self.make_filter()
        return self.render(
            matches[0],
            project_info,
            lambda nstack: not self.skip(nstack) and render_filter(nstack),
            create_target_handler(self.options, self.env),
            NullMaskFactory(),
            self.directive_args,
        )


class CppApiNamespaceDirective(_CppApiDirective, DoxygenNamespaceDirective):
    """Render the description and members (functions, typedefs, enums, and
    variables) of a namespace.

    Unlike ``doxygennamespace``, classes and inner namespaces aren't rendered
    because they have their own pages, and members that Doxygen found in
    Python modules are skipped.
    """

    option_spec = {
        "path": unchanged_required,
        "project": unchanged_required,
    }

    def make_filter(self) -> filter.DoxFilter:
        self.options.update({"members": None, "undoc-members": None})
        return create_render_filter(self.app, "namespace", self.options)  # type: ignore[arg-type]

    def skip(self, nstack: filter.NodeStack) -> bool:
        if nstack.stack[0].tag in ("innerclass", "innernamespace"):
            return True
        node = nstack.node
        return isinstance(node, parser.Node_memberdefType) and node.location.file.endswith(".py")


class CppApiClassDirective(_CppApiDirective, DoxygenClassDirective):
    """Render a class, like ``doxygenclass``, but only with members that are
    declared by the class.
    """

    def make_filter(self) -> filter.DoxFilter:
        return filter.create_class_filter(self.app, self.arguments[0], self.options)  # type: ignore[arg-type]

    def skip(self, nstack: filter.NodeStack) -> bool:
        return _is_foreign_class_member(nstack)


class CppApiStructDirective(_CppApiDirective, DoxygenStructDirective):
    """Render a struct, like ``doxygenstruct``, but only with members that are
    declared by the struct.
    """

    def make_filter(self) -> filter.DoxFilter:
        return filter.create_class_filter(self.app, self.arguments[0], self.options)  # type: ignore[arg-type]

    def skip(self, nstack: filter.NodeStack) -> bool:
        return _is_foreign_class_member(nstack)
