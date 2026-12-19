"""Tests for the lsst.sphinxutils.build._doxygen module.

Ported from documenteer's tests/test_stackdocs_doxygen.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from lsst.sphinxutils.build._doxygen import (
    DoxygenConfiguration,
    get_cpp_reference_tagfile_path,
    get_doxygen_default_conf_path,
    preprocess_package_doxygen_conf,
)
from lsst.sphinxutils.build._pkgdiscovery import Package


def test_default_doxygenconfiguration() -> None:
    """Test rendering a DoxygenConfiguration from defaults."""
    doxygenconf = DoxygenConfiguration()
    rendered = doxygenconf.render()

    assert "GENERATE_HTML = YES" in rendered
    assert "GENERATE_LATEX = NO" in rendered
    assert 'PROJECT_NAME = "LSST Applications"' in rendered
    assert "FILE_PATTERNS = *.h" in rendered
    assert "FILE_PATTERNS += *.cc" in rendered
    # Doxygen only documents the C++ APIs
    assert "*.py" not in rendered
    # Empty PROJECT_NUMBER is omitted
    assert "PROJECT_NUMBER" not in rendered
    assert "TAGFILES = " in rendered


def test_render_paths() -> None:
    """Test that path and path-list fields are rendered."""
    inputs = [Path(__file__).parent / "a", Path(__file__).parent / "b"]
    xml_output = Path(__file__).parent / "xml"
    doxygenconf = DoxygenConfiguration(inputs=inputs, xml_output=xml_output)
    rendered = doxygenconf.render().splitlines()

    assert f"INPUT = {inputs[0].resolve()}" in rendered
    assert f"INPUT += {inputs[1].resolve()}" in rendered
    assert f"XML_OUTPUT = {xml_output.resolve()}" in rendered
    # Optional path that is unset is omitted
    assert not any(line.startswith("WARN_LOGFILE") for line in rendered)


def test_bool_tag() -> None:
    """Test rendering boolean tags in a DoxygenConfiguration."""
    doxygenconf = DoxygenConfiguration()
    lines: list[str] = []
    doxygenconf._render_bool(lines, "GENERATE_XML", True)
    doxygenconf._render_bool(lines, "GENERATE_XML", False)
    assert lines[0] == "GENERATE_XML = YES"
    assert lines[1] == "GENERATE_XML = NO"


def test_path_tag() -> None:
    """Test rendering a path configuration."""
    p = Path(__file__).parent / "xml"
    doxygenconf = DoxygenConfiguration()
    lines: list[str] = []
    doxygenconf._render_path(lines, "XML_OUTPUT", p)
    assert lines[0] == f"XML_OUTPUT = {p.resolve()}"


def test_path_list_tag() -> None:
    """Test rendering a path list configuration."""
    paths = [Path(__file__).parent / "a", Path(__file__).parent / "b"]
    doxygenconf = DoxygenConfiguration()
    lines: list[str] = []
    doxygenconf._render_path_list(lines, "INPUT", paths)
    assert lines[0] == f"INPUT = {paths[0].resolve()}"
    assert lines[1] == f"INPUT += {paths[1].resolve()}"


def test_str_list_tag() -> None:
    """Test rendering a string list configuration."""
    value = [".h", ".cc"]
    doxygenconf = DoxygenConfiguration()
    lines: list[str] = []
    doxygenconf._render_str_list(lines, "FILE_PATTERNS", value)
    assert lines[0] == f"FILE_PATTERNS = {value[0]}"
    assert lines[1] == f"FILE_PATTERNS += {value[1]}"


def test_inplace_append_config() -> None:
    """Test += operation on two configurations."""
    config_a = DoxygenConfiguration(generate_html=True)
    config_b = DoxygenConfiguration(inputs=[Path(__file__).parent])

    config_a += config_b

    assert config_a.generate_html is True
    assert len(config_a.inputs) == 1


def test_add_config() -> None:
    """Test + operation on two configurations."""
    config_a = DoxygenConfiguration(generate_html=True)
    config_b = DoxygenConfiguration(inputs=[Path(__file__).parent])

    config = config_a + config_b

    assert config.generate_html is True
    assert len(config.inputs) == 1

    # file_patterns should stay the same, not grow
    assert len(config.file_patterns) == len(config_a.file_patterns)


def test_get_doxygen_default_conf_path() -> None:
    """Test get_doxygen_default_conf_path."""
    p = get_doxygen_default_conf_path()
    assert p.exists()
    assert p.is_file()


def test_sphinxref_alias() -> None:
    """Test that the default configuration defines the @sphinxref alias,
    which links to Sphinx labels from C++ documentation.
    """
    text = get_doxygen_default_conf_path().read_text()
    assert r'"sphinxref{1}=<a href=\"sphinx:\1\">\1</a>"' in text
    assert r'"sphinxref{2}=<a href=\"sphinx:\1\">\2</a>"' in text


def test_exceptsafe_alias() -> None:
    r"""Test that the @exceptsafe alias uses ``^^`` for its newline, because
    a ``\n`` command isn't allowed in the heading of a ``@par``.
    """
    text = get_doxygen_default_conf_path().read_text()
    assert '"exceptsafe=@par Exception Safety^^"' in text


def test_comment_lines(caplog: pytest.LogCaptureFixture) -> None:
    """Test that comment lines of a doxygen.conf.in are skipped silently."""
    conf = DoxygenConfiguration.from_doxygen_conf(
        conf_text="# don't whine about undocumented default constructors\nEXCLUDE_SYMBOLS = Foo\n",
        root_dir=Path("/pkg"),
    )
    assert conf.exclude_symbols == ["Foo"]
    assert caplog.records == []


def test_get_cpp_reference_tagfile_path() -> None:
    """Test get_cpp_reference_tagfile_path."""
    p = get_cpp_reference_tagfile_path()
    assert p.exists()
    assert p.is_file()


def _make_package(tmp_path: Path) -> Package:
    root = tmp_path / "pkg"
    for dirname in ("doc/html", "doc/lsst.pkg", "include", "src", "python", "tests"):
        (root / dirname).mkdir(parents=True)
    (root / "doc" / "conf.py").write_text("")
    (root / "doc" / "notes.md").write_text("# Doc notes\n")
    (root / "include" / "notes.md").write_text("# Notes\n")
    (root / "include" / "detail").mkdir()
    (root / "include" / "detail" / "notes.md").write_text("# Detail notes\n")
    (root / "python" / "module.py").write_text("")
    package = Package(root_dir=root, doc_dir=root / "doc")
    package.module_dirs["lsst.pkg"] = root / "doc" / "lsst.pkg"
    return package


def test_preprocess_package_doxygen_conf(tmp_path: Path) -> None:
    """Test the inputs and excludes added for a package."""
    package = _make_package(tmp_path)
    doc_dir = package.doc_dir
    root = package.root_dir
    conf = DoxygenConfiguration.from_doxygen_conf(
        conf_text="FILE_PATTERNS += *.md *.py\nEXAMPLE_PATH = examples src\nEXCLUDE = include/detail\n",
        root_dir=root,
    )
    preprocess_package_doxygen_conf(conf=conf, package=package)

    # The doc directory only has Sphinx documentation
    assert conf.inputs[:3] == [root / "include", root / "python", root / "src"]
    assert doc_dir not in conf.inputs
    assert root / "tests" not in conf.inputs
    assert conf.strip_from_path == conf.inputs[:3]
    assert conf.excludes == [root / "include" / "detail"]
    # The examples directory doesn't exist
    assert conf.example_paths == [root / "src"]
    # Package file patterns become explicit inputs, outside excluded dirs,
    # except for Python files
    assert conf.file_patterns == ["*.h", "*.cc"]
    assert conf.inputs[3:] == [root / "include" / "notes.md"]


def test_include_path() -> None:
    """Test the ``@INCLUDE_PATH`` configuration tag on rendering."""
    config = DoxygenConfiguration(include_paths=[get_doxygen_default_conf_path()])
    conf = config.render()

    assert "@INCLUDE_PATH" in conf
    assert "@INCLUDE = doxygen.defaults.conf" in conf
