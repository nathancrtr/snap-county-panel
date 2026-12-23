"""The home page's picture of one state's report (docs/site/design.md, *The home page*): the top of
South Carolina's archived one-page report, cropped, with where three figures stand on it.

    uv run python scripts/source_example.py data/raw/sc/2026-12-03/2026-10_october-2026-snap-tab13.pdf 2026-10

writes site/source-example.png and docs/site/source-example.json. The figures are read from the
report's own text and never typed, and `site data` refuses the record when the panel no longer
holds them from that file. Run it by hand to show another month.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
PLACE, UNIT = "Charleston", "sc:45019"
BELOW = "Darlington"  # the last row of the crop
DPI = 190


def rows_of(words: list[dict], first: str) -> list[list[dict]]:
    """Each line of the page that opens with a word, its words left to right."""
    out = []
    for w in words:
        if w["text"] == first:
            line = sorted((x for x in words if abs(x["top"] - w["top"]) < 3), key=lambda x: x["x0"])
            if line[0] is w:
                out.append(line)
    return out


def main(pdf: Path, month: str) -> None:
    with pdfplumber.open(pdf) as doc:
        page = doc.pages[0]
        words = page.extract_words()
        (place,), (low,) = rows_of(words, PLACE), rows_of(words, BELOW)
        (total,) = [r for r in rows_of(words, "State") if r[1]["text"] == "Total"]
        # The month's columns are households, persons and benefits, after a name of one word and of two.
        value, state_total = place[2], total[3]
        after = min(w["top"] for w in words if w["top"] > low[0]["bottom"])
        box = (max(0, min(w["x0"] for w in words) - 14), max(0, min(w["top"] for w in words) - 10),
               min(page.width, max(w["x1"] for w in words) + 14), (low[0]["bottom"] + after) / 2)
        image = page.crop(box).to_image(resolution=DPI).original.convert("L").quantize(16)
    wide, high = box[2] - box[0], box[3] - box[1]

    def mark(kind: str, w: dict) -> dict:
        return {"kind": kind, "left": round(100 * (w["x0"] - box[0] - 3) / wide, 2), "top": round(100 * (w["top"] - box[1] - 2.5) / high, 2),
                "width": round(100 * (w["x1"] - w["x0"] + 6) / wide, 2), "height": round(100 * (w["bottom"] - w["top"] + 5) / high, 2)}

    image.save(ROOT / "site" / "source-example.png", "PNG", optimize=True)
    record = {
        "source_id": "sc", "state": "South Carolina", "report": "one-page report", "place": f"{PLACE} County", "source_unit_id": UNIT,
        "month": month, "value": int(value["text"].replace(",", "")), "state_total": int(state_total["text"].replace(",", "")),
        "path": pdf.resolve().relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "image": "/source-example.png", "width": image.width, "height": image.height,
        "marks": [mark("place", place[0]), mark("place", value), mark("total", state_total)],
    }
    (ROOT / "docs" / "site" / "source-example.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
