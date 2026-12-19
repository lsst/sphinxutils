"""C++ domain that merges the results of parallel builds without duplicating
symbols.
"""

from __future__ import annotations

__all__ = ["CppApiDomain"]

from collections.abc import Set
from typing import Any

from sphinx.domains.cpp import CPPDomain
from sphinx.domains.cpp._symbol import Symbol


class CppApiDomain(CPPDomain):
    """Sphinx's C++ domain, with a fix for merging parallel reads.

    When Sphinx reads documents in parallel, each process starts with the
    symbols that are already known, and its symbols are merged into the main
    process's afterwards. The merge adds every symbol that redeclares
    another one, such as a declaration that couldn't be parsed or a
    duplicate declaration, without checking which document it's from. The
    redeclarations that are already known are added again for each process,
    and copies of copies are added in the next merges, so a few
    redeclarations can grow to hundreds of thousands of symbols.

    Before merging, this domain removes the redeclarations that aren't from
    the documents that the process read.
    """

    def merge_domaindata(self, docnames: Set[str], otherdata: dict[str, Any]) -> None:
        _remove_foreign_redeclarations(otherdata["root_symbol"], docnames)
        super().merge_domaindata(docnames, otherdata)


def _remove_foreign_redeclarations(root: Symbol, docnames: Set[str]) -> None:
    """Remove the redeclarations that aren't from the given documents from a
    symbol tree.
    """
    stack = [root]
    while stack:
        symbol = stack.pop()
        foreign = {id(c) for c in symbol._children if c.isRedeclaration and c.docname not in docnames}
        if foreign:
            symbol._children = [c for c in symbol._children if id(c) not in foreign]
            symbol._anonChildren = [c for c in symbol._anonChildren if id(c) not in foreign]
        stack.extend(symbol._children)
