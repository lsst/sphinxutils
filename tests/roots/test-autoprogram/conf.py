import os
import sys

sys.path.insert(0, os.path.abspath("."))

project = "autoprogram test site"

extensions = ["lsst.sphinxutils.ext.autoprogram"]

exclude_patterns = ["_build"]
