"""Tests for the lsst.sphinxutils.build._doxygen module.

Ported from documenteer's tests/test_stackdocs_doxygen.py.
"""

from __future__ import annotations

from pathlib import Path

from lsst.sphinxutils.build._doxygen import (
    DoxygenConfiguration,
    get_cpp_reference_tagfile_path,
    get_doxygen_default_conf_path,
    preprocess_package_doxygen_conf,
    relocate_package_mainpage,
    render_doxygen_mainpage,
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
    assert "FILE_PATTERNS += *.py" in rendered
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


def test_get_cpp_reference_tagfile_path() -> None:
    """Test get_cpp_reference_tagfile_path."""
    p = get_cpp_reference_tagfile_path()
    assert p.exists()
    assert p.is_file()


def test_render_doxygen_mainpage() -> None:
    """Test render_doxygen_mainpage."""
    assert "\\mainpage" in render_doxygen_mainpage()

    mainpage = render_doxygen_mainpage(
        package_names=["coadd_utils", "afw"],
        mainpage_names=["coadd_utils", "afw"],
        distrib_version="g1234",
    )
    assert "lsst_distrib g1234" in mainpage
    assert "lsst::afw, lsst::coadd::utils" in mainpage
    assert "- \\subpage afw\n- \\subpage coadd_utils" in mainpage


def _make_package(tmp_path: Path) -> Package:
    root = tmp_path / "pkg"
    for dirname in ("doc/html", "doc/lsst.pkg", "include", "src", "python", "tests"):
        (root / dirname).mkdir(parents=True)
    (root / "doc" / "conf.py").write_text("")
    (root / "doc" / "main.dox").write_text("/**\n@mainpage lsst::pkg; a package\n\nText.\n*/\n")
    (root / "doc" / "notes.md").write_text("# Notes\n")
    (root / "doc" / "html" / "notes.md").write_text("# Built\n")
    package = Package(root_dir=root, doc_dir=root / "doc")
    package.module_dirs["lsst.pkg"] = root / "doc" / "lsst.pkg"
    return package


def test_preprocess_package_doxygen_conf(tmp_path: Path) -> None:
    """Test the inputs and excludes added for a package."""
    package = _make_package(tmp_path)
    doc_dir = package.doc_dir
    conf = DoxygenConfiguration.from_doxygen_conf(
        conf_text="FILE_PATTERNS += *.md\nEXAMPLE_PATH = examples\n", root_dir=package.root_dir
    )
    preprocess_package_doxygen_conf(conf=conf, package=package)

    root = package.root_dir
    assert conf.inputs[:4] == [doc_dir, root / "include", root / "python", root / "src"]
    assert root / "tests" not in conf.inputs
    assert doc_dir not in conf.strip_from_path
    assert set(conf.excludes) == {doc_dir / "conf.py", doc_dir / "html", doc_dir / "lsst.pkg"}
    assert conf.example_paths == [package.root_dir / "examples"]
    # Package file patterns become explicit inputs, outside excluded dirs
    assert conf.file_patterns == ["*.h", "*.cc", "*.py", "*.dox"]
    assert conf.inputs[4:] == [doc_dir / "notes.md"]


def test_relocate_package_mainpage(tmp_path: Path) -> None:
    """Test rewriting a package's mainpage as a named page."""
    package = _make_package(tmp_path)
    conf = DoxygenConfiguration()
    output_dir = tmp_path / "mainpages"

    assert relocate_package_mainpage(conf=conf, package_name="pkg", package=package, output_dir=output_dir)
    relocated = output_dir / "pkg" / "main.dox"
    assert "\\page pkg lsst::pkg; a package\n\nText." in relocated.read_text()
    assert conf.excludes == [package.doc_dir / "main.dox"]
    assert conf.inputs == [relocated]

    (package.doc_dir / "main.dox").unlink()
    assert not relocate_package_mainpage(
        conf=DoxygenConfiguration(), package_name="pkg", package=package, output_dir=output_dir
    )


def test_include_path() -> None:
    """Test the ``@INCLUDE_PATH`` configuration tag on rendering."""
    config = DoxygenConfiguration(include_paths=[get_doxygen_default_conf_path()])
    conf = config.render()

    assert "@INCLUDE_PATH" in conf
    assert "@INCLUDE = doxygen.defaults.conf" in conf
