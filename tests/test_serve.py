"""scripts/serve.py answers a checkout's addresses as the deploy does: the build's pages and
site/ at the root, the checkout's data/ and docs/ at their paths, /site/ moved to the root, a
folder's address moved to its slash, and the page's shell under 404 for anything else."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "serve.py"
spec = importlib.util.spec_from_file_location("serve", SCRIPT)
serve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve)


def _repo(tmp_path: Path, built: bool = True) -> Path:
    files = {"site/index.html": "template", "site/app.js": "js", "site/fonts/f.woff2": "font",
             "data/site/national.json": "{}", "data/raw/fetch_log.jsonl": "log", "docs/methods.md": "methods",
             "secret.txt": "not served"}
    if built:
        files |= {"data/site/html/index.html": "home", "data/site/html/404.html": "shell",
                  "data/site/html/state/oh/index.html": "ohio", "data/site/html/robots.txt": "robots"}
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text)
    return tmp_path


def _text(answer):
    status, what = answer
    return status, (what.read_text() if isinstance(what, Path) else what)


def test_the_build_and_the_page_at_the_root(tmp_path):
    repo = _repo(tmp_path)
    r = lambda p: _text(serve.resolve(repo, p))
    assert r("/") == (200, "home")
    assert r("/state/oh/") == (200, "ohio")
    assert r("/state/oh") == (307, "/state/oh/")
    assert r("/robots.txt") == (200, "robots")
    assert r("/app.js") == (200, "js") and r("/fonts/f.woff2") == (200, "font")
    assert r("/data/site/national.json") == (200, "{}")
    assert r("/data/raw/fetch_log.jsonl") == (200, "log") and r("/docs/methods.md") == (200, "methods")
    # A page with no file of its own is the shell, under 404; so is a missing data file's address
    # under data/, which the page's loader takes as missing.
    assert r("/unit/oh/hamilton/") == (404, "shell")
    assert r("/data/site/states/zz.json") == (404, None)
    # The old address moves to the root; nothing outside the served folders answers.
    assert r("/site/") == (301, "/") and r("/site") == (301, "/") and r("/site/state/oh/") == (301, "/state/oh/")
    assert r("/secret.txt")[0] == 404 and r("/../secret.txt")[0] == 404 and r("/data/../secret.txt")[0] == 404


def test_before_a_build_the_template_answers(tmp_path):
    repo = _repo(tmp_path, built=False)
    assert _text(serve.resolve(repo, "/")) == (200, "template")
    assert _text(serve.resolve(repo, "/state/oh/")) == (404, "template")
