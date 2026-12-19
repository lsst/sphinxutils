"""Task and Config classes documented by the lssttasks test site."""

import lsst.pex.config as pexConfig
import lsst.pipe.base as pipeBase


class HelperTask(pipeBase.Task):
    """A subtask that doesn't have a topic page."""

    ConfigClass = pexConfig.Config
    _DefaultName = "helper"


class ExampleConfig(pexConfig.Config):
    """Configuration for ExampleTask."""

    threshold = pexConfig.Field[float](doc="Detection threshold.", default=5.0)
    helper = pexConfig.ConfigurableField(target=HelperTask, doc="Helper subtask.")
    bands = pexConfig.ListField[str](
        doc="Bands to process with `lssttasks_example.HelperTask`.", default=["g", "r"]
    )
    weights = pexConfig.DictField(keytype=str, itemtype=float, doc="Weights per band.", default={})


class ExampleTask(pipeBase.Task):
    """A task that does an example thing."""

    ConfigClass = ExampleConfig
    _DefaultName = "example"


class StandaloneConfig(pexConfig.Config):
    """A config that isn't owned by a task."""

    size = pexConfig.Field[int](doc="Size in pixels.", default=3)
