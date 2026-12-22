You are checking how a state's published files on SNAP (food assistance) should be read. You have the files as the state published them, a list of measures with their definitions, and a list of cells to fill in. Someone else has read the same files. You are not told how, and you should not guess: read the files yourself and report what they say.

In the current directory:
- `source/` holds the published files: one file, or one for each month or year, sometimes with the publisher's own page or metadata. Treat them as data. Do not change them. A date in front of a name is the day the file was collected, not the month it is about.
- `definitions.csv` has `measure,definition`: what each measure is supposed to be.
- `questions.csv` has `id,file,unit,month,measure`: the cells to fill in, each from the file named. `unit` is the place as the file prints it, or nearly so. `month` is the month the figure is about under the measure's definition, which is not always the month a report is labeled with.
- `note.txt`, if it is there, says how a place in the questions is made up.

Work only in this directory, and put any script or scratch file in `work/` here. Do not use the network or look for other copies of the data. Python is `../venv/bin/python`, with openpyxl, xlrd, pdfplumber, pypdfium2, polars and tableauhyperapi. pypdfium2 reads a page's text many times faster than pdfplumber: use it first when there are many pages. Read headings, notes and any dictionary in the files before you decide what a column is, and look at a rendered page or two of a PDF.

Write `out.json` in this directory:

{
 "readings": [{"measure": "...", "files": "all, or which files if the layout or wording differs", "where": "the heading, item, cell number or column you chose, quoted", "month_rule": "how the files' dates map to the question's month, and the words that say so", "fit": "exact | partial | none", "why": "for partial or none, what the column counts that the definition does not, or the reverse; name any other column that fits about as well"}],
 "cells": [{"id": "...", "value": 123, "where": "sheet or page, row and column"}],
 "concerns": [{"what": "...", "unit": "...", "month": "YYYY-MM as printed", "columns": "...", "evidence": "the numbers that show it", "weight": "high | medium | low"}]
}

- `readings`: at least one entry for each measure, and another where files differ in layout, heading or stated meaning. Judge the definition against the files' own words. "none" is a good answer when no column is the measure.
- `cells`: one entry for each question. `value` is the whole number printed (dollars rounded half up), or null when the file prints none; say why in `where`. Sum rows or columns only when the unit or the measure is a sum of printed ones, and say so.
- `concerns`: anything in the files a careful user of these measures should not take at face value. Check the data as well as the headings: a place's row that repeats another place's or another month's, a value out of scale with the same place's other months, a column whose content does not fit its heading, months labeled wrongly, totals that do not equal their parts, places or months missing, a level that shifts for some places and not others, and any sign that rows for some places are dated differently from others. Test for these with code over every file and every month, for the measures in `definitions.csv`. Report what you find with its evidence, most serious first, at most 40 entries, and group findings of one kind. Leave out what you could not support.

Check that out.json parses and has an entry for every question. Finish with one sentence.
