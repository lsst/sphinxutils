.. py:currentmodule:: lsst.sphinxutils

.. _lsst.sphinxutils-cpp-api-reference:

##############################
Building the C++ API reference
##############################

The C++ API reference of the LSST Science Pipelines is part of the Sphinx site.
``stack-docs build`` runs Doxygen on the set up packages to produce XML, and the ``lsst.sphinxutils.ext.cppapi`` Sphinx extension turns that XML into a page for each C++ namespace and class.
Because these pages are rendered by Sphinx, with `Breathe <https://breathe.readthedocs.io>`_, they use the site's theme and search, and C++ symbols can be cross-referenced from any page.

.. _lsst.sphinxutils-cpp-api-doxygen:

How stack-docs runs Doxygen
===========================

``stack-docs build`` runs a single Doxygen build for the whole stack before it runs Sphinx.

Which packages are included
---------------------------

Doxygen covers every set up EUPS package with a ``doc/doxygen.conf`` or ``doc/doxygen.conf.in`` file.
This includes packages that don't have Sphinx documentation (no ``doc/manifest.yaml``) and packages that are only implicit dependencies of the documentation build, such as ``cpputils`` or ``sphgeom``.

Use ``--dox`` to build only the listed packages, and ``--skip-dox`` to leave packages out:

.. code-block:: sh

   stack-docs build --dox afw --dox geom
   stack-docs build --skip-dox ip_isr

If ``lsst_distrib`` is set up, its version is used as the Doxygen project number.

Package configuration
---------------------

By default, ``stack-docs build`` reads each package's ``doxygen.conf.in`` template (``--use-doxygen-conf-in``).
Relative paths in the template are resolved from the package's root directory.
With ``--use-doxygen-conf``, the ``doxygen.conf`` files that older versions of sconsUtils generated in package builds are used instead, if they exist; current versions of sconsUtils don't run Doxygen.

The package's ``include``, ``python``, and ``src`` directories are Doxygen inputs, and files matching ``*.h`` and ``*.cc`` are read from them.
Python files aren't read, because Python APIs are documented by each module's Python API reference; C++ files in the ``python`` directory, such as pybind11 helper headers, are.
Doxygen only documents the C++ APIs, so the ``doc`` directory isn't an input: all of a package's documentation pages, including the ones about its C++ APIs, are written for Sphinx (see :ref:`lsst.sphinxutils-cpp-api-sphinxref`).

These tags in a package's configuration are merged into the stack-wide build:

- ``INPUT``
- ``EXCLUDE``
- ``EXCLUDE_PATTERNS``
- ``EXCLUDE_SYMBOLS``
- ``IMAGE_PATH``
- ``EXAMPLE_PATH``
- ``FILE_PATTERNS``

``FILE_PATTERNS`` that a package adds, such as ``*.hpp``, only apply to that package's input directories, and patterns of Python files are ignored.

Wrappers in ``python/*.cc`` (pybind11 code, which Doxygen can't parse correctly) and Meson build directories (``build-*``, which have copies of headers) are always excluded.

Doxygen outputs
---------------

Doxygen writes its XML to ``_doxygen/xml`` and a tag file to ``_doxygen/doxygen.tag`` in the root documentation project (``pipelines_lsst_io``).
Doxygen's own HTML output isn't generated, because Sphinx renders the C++ API reference.
The XML directory is emptied before Doxygen runs, so that it doesn't keep the XML of namespaces, classes, or pages that a previous build had.

Set the ``DOXYGEN`` environment variable to the path of a ``doxygen`` executable to use one that isn't on the ``PATH``:

.. code-block:: sh

   DOXYGEN=/opt/doxygen/bin/doxygen stack-docs build

Use ``--disable-doxygen`` to skip running Doxygen, and reuse the XML of a previous build.

.. _lsst.sphinxutils-cpp-api-extension:

Rendering the reference with Sphinx
===================================

Enable the extension in the ``conf.py`` file of the root documentation project and link to the reference's home page from a toctree:

.. code-block:: python
   :caption: conf.py

   extensions.append("lsst.sphinxutils.ext.cppapi")

.. code-block:: rst
   :caption: index.rst

   .. toctree::

      cpp-api/index

When the Sphinx build starts, the extension writes these pages into the ``cpp-api`` directory:

- ``cpp-api/index``: the home page, with a table of all namespaces.
  Namespaces outside ``lsst``, such as astshim's ``ast``, are in its "Other namespaces" section, and aren't in the site's navigation (see ``cppapi_other_namespaces``).
- ``cpp-api/hierarchy``: the trees of classes that have subclasses.
- A page for each namespace, such as ``cpp-api/lsst/afw/table/index``, with its functions, type aliases, enums, and variables, and tables of its inner namespaces and classes.
- A page for each class, struct, and union, such as ``cpp-api/lsst/geom/Box2I``, with the header that declares it and its public and protected members.

Pages are only rewritten when their content changes, so Sphinx doesn't re-read unchanged pages, and pages of namespaces and classes that are no longer in the XML are deleted.
``stack-docs clean`` removes the whole ``cpp-api`` directory.

If the Doxygen XML isn't found, the extension logs a warning, and the home page says that the C++ API reference isn't available in the build.

Cross-referencing C++ APIs
--------------------------

C++ symbols are in Sphinx's C++ domain, so they can be referenced with the ``cpp`` roles from any page:

.. code-block:: rst

   See :cpp:class:`lsst::geom::Box2I` and :cpp:func:`lsst::afw::table::makeMergedSchema`.

Each namespace page has a label named after the namespace, such as ``cpp-api-lsst-afw-table`` for ``lsst::afw::table``:

.. code-block:: rst

   See the :ref:`lsst::afw::table <cpp-api-lsst-afw-table>` namespace.

.. _lsst.sphinxutils-cpp-api-sphinxref:

Linking to Sphinx pages from C++ documentation
----------------------------------------------

Documentation that isn't about a single C++ API, such as an overview of a package or a tutorial, is written as a Sphinx page in the package's ``doc`` directory, not as a Doxygen page.
Doxygen's ``\ref`` command can't link to these pages.
Instead, use the ``@sphinxref`` alias, which the stack-wide Doxygen configuration defines, with the label of a section of a Sphinx page:

.. code-block:: cpp

   /**
    * A table schema.
    *
    * See @sphinxref{lsst.afw.table-field-names} for the conventions of field names,
    * and @sphinxref{lsst.afw.table-field-names,the field name conventions} for a link with its own text.
    */

``@sphinxref{label}`` is rendered like ``:ref:`label``` (with the title of the label's section) and ``@sphinxref{label,text}`` like ``:ref:`text <label>```.
Escape commas in the link text as ``\,``.
The alias writes a link to a ``sphinx:<label>`` URL, which the ``lsst.sphinxutils.ext.cppapi`` extension turns into a reference to the label, so it only makes sense in the C++ API reference.
A link to a label that doesn't exist is reported as a warning.

Parallel builds
---------------

The C++ API reference has many pages, so it's faster to build the site with parallel Sphinx processes.
Use ``-j`` (``--jobs``) with a number of processes, or ``auto`` to use all cores:

.. code-block:: sh

   stack-docs build -j auto

The extension replaces Sphinx's C++ domain with one that fixes how the C++ symbols from parallel processes are merged.
Without this fix, the symbols that are declared more than once grow with each merge and can make parallel builds slow and run out of memory.

Configuration
-------------

``cppapi_xml_dir``
   Doxygen XML directory, relative to the Sphinx source directory.
   Default: ``"_doxygen/xml"``, where ``stack-docs build`` puts it.

``cppapi_output_dir``
   Directory for the generated pages, relative to the Sphinx source directory.
   Default: ``"cpp-api"``.
   Link to ``<cppapi_output_dir>/index`` from a toctree.

``cppapi_root_namespaces``
   Top-level namespaces in the reference and the site's navigation.
   Default: ``["lsst"]``.

``cppapi_other_namespaces``
   Top-level namespaces that are in the reference, but not in the site's navigation.
   They're listed in the "Other namespaces" section of the reference's home page.
   Default: ``["ast"]``, the namespace of astshim, whose classes are part of afw's API.

``cppapi_exclude_patterns``
   Regular expressions for fully-qualified names of namespaces and classes to leave out, along with everything inside them.
   Default: ``detail``, ``details``, and ``impl`` namespaces, and names that start with ``_``.

What the reference leaves out
-----------------------------

Doxygen's XML has content that doesn't belong in a C++ API reference, or that it duplicates.
The extension leaves out:

- Explicit template instantiations, which Doxygen documents as functions.
- Members that Doxygen copies from a class template into its specializations.
- Members that Doxygen defines more than once, when it reads the same header through two paths.
- Related functions (``\relates``) in class pages.
  They're documented in their namespace, which is their C++ scope.
