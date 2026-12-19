import os
import sys

sys.path.insert(0, os.path.abspath("."))

project = "lssttasks test site"

extensions = ["lsst.sphinxutils.ext.lssttasks"]

exclude_patterns = ["_build"]

# As in the Documenteer configuration of the Science Pipelines documentation
default_role = "py:obj"
