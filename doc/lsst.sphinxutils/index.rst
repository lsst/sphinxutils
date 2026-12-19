.. py:currentmodule:: lsst.sphinxutils

.. _lsst.sphinxutils:

################
lsst.sphinxutils
################

``lsst.sphinxutils`` builds the documentation of the LSST Science Pipelines (`pipelines.lsst.io <https://pipelines.lsst.io>`_) from the ``pipelines_lsst_io`` repository and the documentation of the set up packages.
It provides the ``stack-docs`` and ``package-docs`` command-line tools and Sphinx extensions, such as ``lsst.sphinxutils.ext.cppapi``, which renders the C++ API reference from Doxygen XML.

.. _lsst.sphinxutils-using:

Using lsst.sphinxutils
======================

.. toctree::
   :maxdepth: 1

   cpp-api-reference

.. _lsst.sphinxutils-contributing:

Contributing
============

``lsst.sphinxutils`` is developed at https://github.com/lsst-dm/sphinxutils.
You can find Jira issues for this module under the `sphinxutils <https://jira.lsstcorp.org/issues/?jql=project%20%3D%20DM%20AND%20component%20%3D%20sphinxutils>`_ component.

.. If there are topics related to developing this module (rather than using it), link to this from a toctree placed here.

.. .. toctree::
..    :maxdepth: 1

.. .. _lsst.sphinxutils-scripts:

.. Script reference
.. ================

.. .. TODO: Add an item to this toctree for each script reference topic in the scripts subdirectory.

.. .. toctree::
..    :maxdepth: 1

.. .. _lsst.sphinxutils-pyapi:

Python API reference
====================

.. automodapi:: lsst.sphinxutils
   :no-main-docstr:
   :no-inheritance-diagram:
