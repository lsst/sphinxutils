"""Tests for lsst.sphinxutils.ext.lssttasks (task topic directives)."""

from __future__ import annotations

from typing import IO

import pytest
from bs4 import BeautifulSoup
from sphinx.application import Sphinx
from sphinx.util import logging

pytest.importorskip("lsst.pex.config")
pytest.importorskip("lsst.pipe.base")


@pytest.mark.sphinx("html", testroot="lssttasks")
def test_lssttasks(app: Sphinx, status: IO[str], warning: IO[str]) -> None:
    """Test the lssttasks extension on a test site."""
    logging.setup(app, status, warning)
    app.builder.build_all()

    # Every directive is registered and every topic page is in a toctree.
    assert warning.getvalue() == ""

    env = app.env
    assert {k: v["type"] for k, v in env.lsst_task_topics.items()} == {
        "lsst-task-lssttasks-example-exampletask": "Task",
        "lsst-config-lssttasks-example-standaloneconfig": "Config",
    }

    index_soup = BeautifulSoup((app.outdir / "index.html").read_text(), "html.parser")
    links = {a.text: a.get("href") for a in index_soup.select("dl dt a")}
    assert links == {
        "ExampleTask": "tasks/lssttasks_example.ExampleTask.html",
        "StandaloneConfig": "configs/lssttasks_example.StandaloneConfig.html",
    }
    # Roles link to the topic pages.
    hrefs = [a.get("href", "") for a in index_soup.find_all("a")]
    assert any(h.startswith("tasks/lssttasks_example.ExampleTask.html#") for h in hrefs)
    assert any(h.startswith("configs/lssttasks_example.StandaloneConfig.html#") for h in hrefs)

    task_html = (app.outdir / "tasks" / "lssttasks_example.ExampleTask.html").read_text()
    assert "threshold" in task_html
    assert "Detection threshold." in task_html
    # The subtask has no topic page, so it links to its API reference
    # instead, without a warning. Links in field docs are rendered too.
    assert "Helper subtask." in task_html
    task_soup = BeautifulSoup(task_html, "html.parser")
    helper_href = "../api.html#lssttasks_example.HelperTask"
    assert len([a for a in task_soup.find_all("a") if a.get("href") == helper_href]) == 2
    # Field types are cross-references to the types of the fields and their
    # items.
    assert "Bands to process with" in task_html
    field_types = [x.text for x in task_soup.select("code.xref")]
    assert {"float", "str", "Field", "ListField", "DictField", "ConfigurableField"} <= set(field_types)

    config_html = (app.outdir / "configs" / "lssttasks_example.StandaloneConfig.html").read_text()
    assert "Size in pixels." in config_html


@pytest.mark.sphinx("html", testroot="lssttasks")
def test_lssttasks_purge(app: Sphinx, status: IO[str], warning: IO[str]) -> None:
    """Test that a topic is dropped when its document is re-read."""
    app.builder.build_all()
    assert "lsst-task-lssttasks-example-exampletask" in app.env.lsst_task_topics
    app.emit("env-purge-doc", app.env, "tasks/lssttasks_example.ExampleTask")
    assert "lsst-task-lssttasks-example-exampletask" not in app.env.lsst_task_topics
