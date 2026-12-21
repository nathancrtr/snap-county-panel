#!/usr/bin/env python3
"""Serve a checkout's page as the deploy serves it (scripts/deploy-site.sh), for reading it
locally:

    python3 scripts/serve.py [--port 8765] [--repo <checkout>]

then open http://localhost:8765/. Each page has a path of its own since 2026-12-18
(/state/oh/), which `python3 -m http.server` cannot answer, so this serves:

- the build's data/site/html/ at the root (the pages written as HTML by `snap-panel site
  data`), and site/ beside it (the page's scripts, styles and fonts); an address of neither
  (the report form, or a page that does not exist) answers with data/site/html/404.html, the
  page's shell, under status 404, as Cloudflare's `not_found_handling: 404-page` does, and the
  script draws the page or Not found;
- the checkout's data/site/, data/raw/ and docs/ at their own paths, so the page reads its
  data and links the archived files and the methods beside it (site/links.js);
- /site/ and everything under it redirected to the root, as the deploy's _redirects does;
- a folder's address without its slash redirected to it, as Workers' html_handling does.

Standard library only, bound to 127.0.0.1."""
from __future__ import annotations

import argparse
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
         ".topojson": "application/json", ".jsonl": "application/jsonl", ".woff2": "font/woff2", ".svg": "image/svg+xml",
         ".md": "text/markdown; charset=utf-8", ".html": "text/html; charset=utf-8", ".txt": "text/plain; charset=utf-8",
         ".xml": "application/xml", ".parquet": "application/vnd.apache.parquet"}


def inside(base: Path, rel: str) -> Path | None:
    """`rel` under `base`, or None for a path that leaves it."""
    p = (base / rel).resolve()
    return p if p == base or base in p.parents else None


def resolve(repo: Path, path: str) -> tuple[int, Path | str | None]:
    """What an address answers: (200, file), (301 or 307, location) or (404, the shell)."""
    html, site = repo / "data" / "site" / "html", repo / "site"
    if path == "/site" or path.startswith("/site/"):
        return 301, path[len("/site"):] or "/"
    rel = path.lstrip("/")
    for prefix in ("/data/site/", "/data/raw/", "/docs/"):
        if path.startswith(prefix):
            p = inside((repo / prefix.strip("/")).resolve(), path[len(prefix):])
            return (200, p) if p and p.is_file() else (404, None)
    if path.startswith("/data/"):
        return 404, None
    for base in (html, site):
        if not base.exists():
            continue
        p = inside(base.resolve(), rel)
        if p is None:
            return 404, None
        if p.is_file():
            return 200, p
        if p.is_dir() and (p / "index.html").is_file():
            return (200, p / "index.html") if path.endswith("/") else (307, path + "/")
    shell = html / "404.html"
    return 404, shell if shell.is_file() else site / "index.html"


class Handler(BaseHTTPRequestHandler):
    repo: Path

    def answer(self, body: bool) -> None:
        url = urlsplit(self.path)
        status, what = resolve(self.repo, unquote(url.path))
        if status in (301, 307):
            self.send_response(status)
            self.send_header("Location", what + (f"?{url.query}" if url.query else ""))
            self.end_headers()
            return
        data = what.read_bytes() if isinstance(what, Path) else b"Not found\n"
        ctype = TYPES.get(what.suffix, mimetypes.guess_type(what.name)[0] or "application/octet-stream") if isinstance(what, Path) else "text/plain"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if body:
            self.wfile.write(data)

    def do_GET(self) -> None:
        self.answer(True)

    def do_HEAD(self) -> None:
        self.answer(False)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args()
    Handler.repo = args.repo.resolve()
    if not (Handler.repo / "data" / "site" / "html" / "index.html").is_file():
        print("no data/site/html/index.html: the pages are drawn by the script alone until `snap-panel site data` runs")
    print(f"serving {Handler.repo} at http://127.0.0.1:{args.port}/")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
