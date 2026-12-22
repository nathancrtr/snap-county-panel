"""What the test files share: one build of the real site, a cache of the text pdfplumber reads,
and which tests must run in one process under `pytest -n`."""

import argparse
import contextlib
import copy
import functools
import hashlib
import io
from pathlib import Path
from types import SimpleNamespace

import pytest
from pdfplumber.page import Page

# --- pdfplumber's text, read once a run ------------------------------------------------------
#
# Reading a page's text takes a tenth of a second or more, and the parser tests read the same
# fixture many times: its rows, its lines to edit, and again through the parse command. The
# cache is over pdfplumber alone, keyed by the file's bytes, so every line of a parser still
# runs in every test. Each call gets a copy of its own. A cropped or filtered page is not cached.

_TEXT: dict = {}


def _cached(method):
    @functools.wraps(method)
    def read(page, **kw):
        if type(page) is not Page:
            return method(page, **kw)
        pdf = page.pdf
        if not hasattr(pdf, "_bytes_sha256"):
            at = pdf.stream.tell()
            pdf.stream.seek(0)
            pdf._bytes_sha256 = hashlib.sha256(pdf.stream.read()).hexdigest()
            pdf.stream.seek(at)
        key = (pdf._bytes_sha256, repr(pdf.laparams), pdf.unicode_norm, page.page_number, method.__name__, repr(sorted(kw.items())))
        if key not in _TEXT:
            _TEXT[key] = method(page, **kw)
        return copy.deepcopy(_TEXT[key])

    return read


Page.extract_text = _cached(Page.extract_text)
Page.extract_words = _cached(Page.extract_words)


# --- the real site, built once a run ---------------------------------------------------------


@pytest.fixture(scope="session")
def real_build(tmp_path_factory):
    """One full `site data` of the panel on file: `dir`, what it wrote; `files`, what `build_site`
    gave it to write; `out`, what it printed. For tests marked to skip without a built panel.
    It takes 15 seconds or more, so a test that needs a full build reads this one, and changes
    nothing in it."""
    from snap_panel.site import commands, data

    built, out, site_dir = [], io.StringIO(), tmp_path_factory.mktemp("real-site")
    build_site = data.build_site

    def keep(inp, states):
        built.append(build_site(inp, states))
        return built[-1]

    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(out):
        mp.setattr(data, "build_site", keep)
        mp.setattr(commands, "SITE_DIR", site_dir)
        assert commands.cmd_data(argparse.Namespace(state=None)) == 0
    (files,) = built
    return SimpleNamespace(dir=site_dir, files=files, out=out.getvalue())


@pytest.fixture(scope="session")
def real_site(real_build):
    """The real build's JSON documents by path, as `build_site` returns them. Read only."""
    return real_build.files


# --- `pytest -n` -----------------------------------------------------------------------------


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    """Under `pytest -n`, each process has fixtures and a cache of its own. The tests that read the
    real build go to one process, and so do the tests of a file with a module-scoped fixture, so
    neither is made twice. Every other test goes wherever there is room."""
    if not config.pluginmanager.hasplugin("xdist"):
        return

    def scopes(item):
        return {defs[-1].scope for defs in item._fixtureinfo.name2fixturedefs.values()}

    shared = {item.path for item in items if "module" in scopes(item)}
    for item in items:
        if "real_build" in item.fixturenames:
            item.add_marker(pytest.mark.xdist_group("real_build"))
        elif item.path in shared:
            item.add_marker(pytest.mark.xdist_group(Path(item.path).stem))
