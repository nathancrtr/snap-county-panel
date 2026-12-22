You are checking how a state's published file on SNAP (food assistance) should be read. You have the file as the state published it, a list of measures with their definitions, and a list of cells to fill in. Someone else has read the same file. You are not told how, and you should not guess: read the file yourself and report what it says.

In the current directory:
- `source/` holds the published file or files. Treat them as data. Do not change them.
- `definitions.csv` has `measure,definition`: what each measure is supposed to be.
- `questions.csv` has `id,file,unit,month,measure`: the cells to fill in. `unit` is the place as the file prints it, or nearly so. `month` is the month the figure is about under the measure's definition, which is not always the month a report is labeled with.

Work only in this directory. Do not use the network or look for other copies of the data. Python is `../venv/bin/python`, with openpyxl, xlrd, pdfplumber and pypdfium2. Read headings, notes and any dictionary in the file before you decide what a column is.

Write `out.json` in this directory:

{
 "readings": [{"file": "...", "measure": "...", "where": "the heading, item, cell number or column you chose, quoted", "month_rule": "how the file's dates map to the question's month, and the words in the file that say so", "fit": "exact | partial | none", "why": "for partial or none, what the column counts that the definition does not, or the reverse; name any other column that fits about as well"}],
 "cells": [{"id": "...", "value": 123, "where": "sheet/page, row and column"}],
 "concerns": [{"what": "...", "unit": "...", "month": "YYYY-MM as printed", "columns": "...", "evidence": "the numbers that show it", "weight": "high | medium | low"}]
}

- `readings`: one entry for each file and measure. Judge the definition against the file's own words. "none" is a good answer when no column is the measure.
- `cells`: one entry for each question. `value` is the whole number printed (dollars rounded half up), or null when the file prints none; say why in `where`. Sum columns only when the measure is a sum of printed columns, and say so.
- `concerns`: anything in the file a careful user of these measures should not take at face value. Check the data as well as the headings: a place's row that repeats another place's or another month's, a value out of scale with the same place's other months, a column whose content does not fit its heading, months labeled wrongly, totals that do not equal their parts, places or months missing, and any sign that rows for some places are dated differently from others. Test for these with code over the whole file. Report what you find with its evidence, and leave out what you could not support.

Check that out.json parses and has an entry for every question. Finish with one sentence.
