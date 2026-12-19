"""Sphinx extensions for documenting LSST Science Pipelines Tasks."""

from collections.abc import Set

from sphinx.application import Sphinx
from sphinx.environment import BuildEnvironment
from sphinx.util.typing import ExtensionMetadata

from lsst.sphinxutils.version import __version__

from ._configfieldlists import (
    ConfigFieldListingDirective,
    StandaloneConfigFieldsDirective,
    SubtaskListingDirective,
)
from ._crossrefs import (
    ConfigFieldReferenceRole,
    ConfigReferenceRole,
    TaskReferenceRole,
    pending_config_xref,
    pending_configfield_xref,
    pending_task_xref,
    process_pending_config_xref_nodes,
    process_pending_configfield_xref_nodes,
    process_pending_task_xref_nodes,
)
from ._pyapisummary import TaskApiDirective
from ._topiclists import (
    CmdLineTaskListDirective,
    ConfigListDirective,
    ConfigurableListDirective,
    PipelineTaskListDirective,
    TaskListDirective,
    process_task_topic_list,
    task_topic_list,
)
from ._topics import ConfigTopicDirective, ConfigurableTopicDirective, TaskTopicDirective

_ENV_ATTRIBUTES = ("lsst_task_topics", "lsst_configfields")
"""Environment attributes, keyed by target ID, that the directives of this
extension populate.
"""


def purge_env_attributes(app: Sphinx, env: BuildEnvironment, docname: str) -> None:
    """Remove the topics and config fields of a document that is being
    re-read, during the ``env-purge-doc`` event.
    """
    for attr in _ENV_ATTRIBUTES:
        items = getattr(env, attr, None)
        if items is None:
            continue
        for key in [k for k, v in items.items() if v["docname"] == docname]:
            del items[key]


def merge_env_attributes(
    app: Sphinx, env: BuildEnvironment, docnames: Set[str], other: BuildEnvironment
) -> None:
    """Merge the topics and config fields read by a parallel reader process,
    during the ``env-merge-info`` event.
    """
    for attr in _ENV_ATTRIBUTES:
        other_items = getattr(other, attr, None)
        if not other_items:
            continue
        if not hasattr(env, attr):
            setattr(env, attr, {})
        getattr(env, attr).update({k: v for k, v in other_items.items() if v["docname"] in docnames})


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set up extensions for documenting Science Pipelines tasks."""
    for directive in (
        ConfigFieldListingDirective,
        SubtaskListingDirective,
        StandaloneConfigFieldsDirective,
        TaskApiDirective,
        TaskTopicDirective,
        ConfigurableTopicDirective,
        ConfigTopicDirective,
        TaskListDirective,
        CmdLineTaskListDirective,
        PipelineTaskListDirective,
        ConfigurableListDirective,
        ConfigListDirective,
    ):
        app.add_directive(directive.directive_name, directive)

    app.add_role("lsst-task", TaskReferenceRole())
    app.add_role("lsst-config", ConfigReferenceRole())
    app.add_role("lsst-config-field", ConfigFieldReferenceRole())

    app.add_node(pending_task_xref)
    app.add_node(pending_config_xref)
    app.add_node(pending_configfield_xref)
    app.add_node(task_topic_list)

    app.connect("doctree-resolved", process_pending_task_xref_nodes)
    app.connect("doctree-resolved", process_pending_config_xref_nodes)
    app.connect("doctree-resolved", process_pending_configfield_xref_nodes)
    app.connect("doctree-resolved", process_task_topic_list)
    app.connect("env-purge-doc", purge_env_attributes)
    app.connect("env-merge-info", merge_env_attributes)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
