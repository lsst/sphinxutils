"""Sphinx extension that resolves ambiguous Python cross-references to the
target nearest to the referencing object.

Type annotations that are only imported for type checking, such as
``config: Config``, reach Sphinx as bare names. The Science Pipelines have
several classes with the same name (``lsst.daf.butler.Config`` and
``lsst.pex.config.Config``, for example), and some are documented under both
their public and their private module, so Sphinx can't pick a target and
warns.

This extension picks, among the targets that Sphinx finds:

1. The targets in the package that shares the longest module prefix with
   the module of the reference.
2. Of those, the targets whose names don't have a private (``_``)
   component, if there are any.
3. Of those, the target with the shortest name, if the others only add
   module components to it: these are the same object, documented where
   it's defined and where a package re-exports it, like
   ``lsst.pex.config.config.Config`` and ``lsst.pex.config.Config``.

If more than one target remains, Sphinx warns as usual.
"""

from __future__ import annotations

__all__ = ["LsstPythonDomain", "select_nearest_targets"]

from typing import TYPE_CHECKING, Any

from sphinx.domains.python import PythonDomain
from sphinx.util.typing import ExtensionMetadata

from ..version import __version__

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment


def _common_prefix_length(a: list[str], b: list[str]) -> int:
    n = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        n += 1
    return n


def _is_subsequence(short: list[str], long: list[str]) -> bool:
    remaining = iter(long)
    return all(part in remaining for part in short)


def select_nearest_targets[T](modname: str | None, matches: list[tuple[str, T]]) -> list[tuple[str, T]]:
    """Select the targets of an ambiguous cross-reference that are nearest to
    the module of the reference.

    Parameters
    ----------
    modname
        Module of the reference, if any.
    matches
        The targets that Sphinx found, as (name, object entry) tuples.

    Returns
    -------
    matches
        The selected targets, in their original order.
    """
    if len(matches) < 2:
        return matches
    if modname:
        parts = modname.split(".")
        lengths = [_common_prefix_length(parts, name.split(".")) for name, _ in matches]
        nearest = max(lengths)
        if nearest > 0:
            matches = [m for m, n in zip(matches, lengths, strict=True) if n == nearest]
    public = [m for m in matches if not any(part.startswith("_") for part in m[0].split("."))]
    matches = public or matches
    shortest = min(matches, key=lambda m: len(m[0].split(".")))
    short_parts = shortest[0].split(".")
    if all(_is_subsequence(short_parts, name.split(".")) for name, _ in matches):
        return [shortest]
    return matches


class LsstPythonDomain(PythonDomain):
    """Python domain that resolves ambiguous cross-references with
    `select_nearest_targets`.
    """

    def find_obj(
        self,
        env: BuildEnvironment,
        modname: str,
        classname: str,
        name: str,
        type: str | None,
        searchmode: int = 0,
    ) -> list[tuple[str, Any]]:
        matches = super().find_obj(env, modname, classname, name, type, searchmode)
        return select_nearest_targets(modname, matches)


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set up the ``lsst.sphinxutils.ext.pyrefs`` extension."""
    app.add_domain(LsstPythonDomain, override=True)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
