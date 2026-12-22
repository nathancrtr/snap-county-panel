"""tests/conftest.py's cache of pdfplumber's text gives what pdfplumber gives, and each caller a
copy of its own, so no parser test reads another page's text or another test's edits."""

from pathlib import Path

import pdfplumber
from pdfplumber.page import Page

VT = sorted((Path(__file__).parent / "fixtures" / "vt").glob("*.pdf"))


def test_the_cache_gives_each_file_and_each_setting_its_own_text():
    seen = set()
    for path in VT:
        for kw in ({}, {"layout": True}):
            with pdfplumber.open(path) as pdf:
                plain = Page.extract_text.__wrapped__(pdf.pages[0], **kw)
            for _ in range(2):  # the first read may fill the cache, and the second is from it
                with pdfplumber.open(path) as pdf:
                    assert pdf.pages[0].extract_text(**kw) == plain, (path.name, kw)
            seen.add(plain)
    assert len(seen) == 2 * len(VT) >= 4  # the files and the settings do read differently


def test_a_caller_that_edits_what_it_was_given_edits_no_one_elses():
    def words():
        with pdfplumber.open(VT[0]) as pdf:
            return pdf.pages[0].extract_words()

    first = words()
    kept = [dict(w) for w in first]
    first[0]["text"] = "edited"
    del first[1:]
    assert words() == kept


def test_a_cropped_page_is_not_given_the_whole_pages_text():
    with pdfplumber.open(VT[0]) as pdf:
        page = pdf.pages[0]
        whole = page.extract_text()
        top = page.crop((0, 0, page.width, page.height / 3)).extract_text()
    assert top and top != whole and len(top) < len(whole)
