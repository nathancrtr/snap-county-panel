"""The picture a link to the site shows where it is shared (site/share.png, 1200 by 630): the
dataset's name, what it holds, and the home page's map in the light theme.

    uv run python scripts/share_image.py

It reads the build (data/site/geo/us.json and national.json) and draws with Google Chrome, which
must be installed. Run it by hand when a state joins the panel or leaves it. It prints no count, so
a new month does not make it out of date.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
from html import escape
from pathlib import Path

from snap_panel.site.front import SHARE_IMAGE, SITE_NAME

ROOT = Path(__file__).resolve().parents[1]
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
FONT = ROOT / "site" / "fonts" / "ibm-plex-sans-latin-wght-normal.woff2"


def picture(geo: dict, home: dict, width: int, height: int) -> str:
    """The page Chrome draws. The states' kinds are those site/app.js buildHome gives the map."""
    held = {r["state_fips"]: "counts" if r["source_id"] else "download" if r.get("own") else "none" for r in home["states"]}
    states = "".join(f'<path class="{held[x["state_fips"]]}" d="{x["outline"]}"/>' for x in geo["states"])
    lines = "".join(f'<path d="{x["lines"]}"/>' for x in geo["states"] if x.get("lines") and held[x["state_fips"]] == "counts")
    edges = "".join(f'<path d="{x["outline"]}"/>' for x in geo["states"])
    font = base64.b64encode(FONT.read_bytes()).decode()
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: Plex; font-weight: 400 600; src: url(data:font/woff2;base64,{font}) format("woff2"); }}
body {{ margin: 0; width: {width}px; height: {height}px; background: #fff; color: #1b1c1e; font-family: Plex; position: relative; overflow: hidden; }}
.words {{ position: absolute; left: 64px; top: 62px; width: 430px; }}
.name {{ font-size: 30px; font-weight: 600; color: #173f74; margin: 0 0 34px; }}
h1 {{ font-size: 52px; line-height: 1.1; font-weight: 600; margin: 0 0 30px; }}
.what {{ font-size: 27px; line-height: 1.4; margin: 0; color: #5d5f63; }}
.at {{ position: absolute; left: 64px; bottom: 52px; font-size: 25px; margin: 0; color: #1d5fb4; }}
svg {{ position: absolute; left: 522px; top: 104px; width: 646px; }}
.counts {{ fill: #2a78d6; }} .none {{ fill: #dfe1e5; }} .download {{ fill: url(#h); }}
.lines {{ fill: none; stroke: #fff; stroke-width: .35; stroke-opacity: .55; }} .edges {{ fill: none; stroke: #fff; stroke-width: 1.1; }}
</style><div class="words"><p class="name">{escape(SITE_NAME)}</p><h1>How many people receive SNAP, by county</h1>
<p class="what">Monthly counts from the states’ own reports, checked against the federal ones</p></div>
<p class="at">snapcountypanel.org</p>
<svg viewBox="{" ".join(map(str, geo["view_box"]))}"><defs><pattern id="h" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
<rect width="5" height="5" fill="#dfe1e5"/><rect width="1.7" height="5" fill="#2a78d6"/></pattern></defs>
{states}<g class="lines">{lines}</g><g class="edges">{edges}</g></svg>"""


def main() -> None:
    file, width, height, _ = SHARE_IMAGE
    data = ROOT / "data" / "site"
    page = picture(json.loads((data / "geo" / "us.json").read_text()), json.loads((data / "national.json").read_text())["home"], width, height)
    out = ROOT / "site" / file
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "share.html").write_text(page, encoding="utf-8")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", f"--user-data-dir={tmp}/profile",
                        f"--window-size={width},{height}", "--virtual-time-budget=3000", f"--screenshot={out}", f"file://{tmp}/share.html"],
                       check=True, capture_output=True, timeout=60)
    print(f"{out.relative_to(ROOT)}: {out.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
