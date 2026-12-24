# New York (ny) — source verification

Written 2026-11-14 from the project's code for this state (under
`src/snap_panel/`: the fetcher `fetch/ny.py`, the parser `parse/ny.py`, the crosswalk `crosswalk/ny.py`),
the inventory row, the archived files and the panel. Using the data does
not require reading the code.

## 1. Index and file URLs

- The source is the dataset "Supplemental Nutrition Assistance Program
  (SNAP) Caseloads and Expenditures: Beginning 2002", published by the Office
  of Temporary and Disability Assistance (OTDA) on the state's open-data
  portal: https://data.ny.gov/d/dq6j-8u8z.
- `fetch ny` stores the whole dataset as one CSV
  (`https://data.ny.gov/api/v3/views/dq6j-8u8z/export.csv`)
  and its metadata (`https://data.ny.gov/api/views/dq6j-8u8z.json`), which
  carries the date the rows were last updated.
- The CSV came from `.../api/views/dq6j-8u8z/rows.csv?accessType=DOWNLOAD`
  until 2026-12-03, when that address answered 410: the portal's vendor
  deprecated it on 2026-10-07 and removes it on 2026-12-16. The export that
  replaces it has the same header and rows, with every field quoted and
  counts grouped in threes ("16,746" where the old file had 16746). The
  parser reads both shapes and refuses a count grouped any other way. Every
  value the panel held from the old export came out the same from the new
  one. The vendor's machine-format address (`query.csv`) needs an app token.
- OTDA's own caseload pages (otda.ny.gov/resources/caseload/) refused
  connections on 2026-10-02. The open-data copy is the source of record.

## 2. Format

One CSV, one row per district and month, from January 2002. The columns are
the year, month name, month number, district code, district name, and nine
counts: households, persons and benefit dollars, each in total, for the cases
OTDA labels "Temporary Assistance" and for the rest. Temporary Assistance (TA)
is the state's cash assistance, and the labeled columns hold more than that.
The dataset's overview says they "include cases where all the recipients in the
case are either recipients of Temporary Assistance or Supplemental Security
Income" (`NYSOTDA_SNAPCaseload_Overview.pdf`, page 2, attached to the dataset
on data.ny.gov; read 2026-12-04). A case whose members all receive SSI and no
cash assistance is in the TA columns, and the non-TA columns leave it out. The
overview does not say where a case with some members on TA and others on
neither falls. District codes are not consistently zero-padded.

Rechecked 2026-12-04: the sentence is word for word on page 2 of a copy of
`NYSOTDA_SNAPCaseload_Overview.pdf` (144,876 bytes, SHA-256
1dd80e4571feb06c6fd5924a09497c838d74170ebfbf2385bfe700c126a50f6a), read
2026-12-04. The archive does not hold the PDF. The dataset's archived metadata
(`data/raw/ny/<date>/dq6j-8u8z.meta.json`) names it as an attachment and does
not carry its text.

## 3. Geography

58 social services districts. The 57 counties outside New York City are each
a district. New York City, district code 66, is one district covering its
five counties, and its row has no county FIPS code; `crosswalk/ny.py` lists
the five. The CSV has no statewide row.

## 4. Measures

| Column | Panel measure |
| --- | --- |
| Total SNAP Households, Persons, Benefits | `households`, `persons`, `benefits_usd` |
| Temporary Assistance SNAP Households, Persons, Benefits | `households_ta`, `persons_ta`, `benefits_usd_ta` |
| Non-Temporary Assistance SNAP Households, Persons, Benefits | `households_non_ta`, `persons_non_ta`, `benefits_usd_non_ta` |

The TA and non-TA measures follow OTDA's labels (section 2); `households_ta` is
not a count of households on cash assistance.

The parser checks each total against TA plus non-TA and flags a row
`component_mismatch` where they differ; one row does (New York City's
households, July 2005). Benefits
are whole dollars. July 2025, statewide: 1,736,611 households, 2,940,513
persons, $642,616,075.

## 5. Months

January 2002 to July 2026 in the build of 2026-11-14. FNA's monthly series
starts in October 2019, so the months before it carry `fns_missing` and are
not compared.

## 6. Hazards

- The dataset is replaced in place when OTDA adds a month. Each fetch is a
  vintage; a fetch whose bytes match the last copy is logged and not stored
  again. The metadata carries download and view counters, so from 2026-12-22 it
  is archived only beside a new copy of the export.
- A district absent from a month that other months have would make the
  month partial (`partial_month` on every row, `not_reported` on the absent
  district). No month so far is partial.
- The parser refuses a changed header, a repeated district and month, a
  count that is not a whole number, an empty file, and a county that no
  district covers.
- **Suppression:** none found, and none would show. The dataset and its archived
  metadata say nothing about withheld counts, no cell is blank from January 2002 on, and
  the districts sum to FNA's persons and households exactly in all 84 months FNA has
  published. The smallest figures are Hamilton County's: 160 households, 228 persons and
  24 households in the Temporary Assistance columns. Checked 2026-12-24 by searching the
  text of every archived file for wording about withheld counts, and by the smallest
  figures printed.
- **Which copy is read.** `parse ny` reads the newest archived copy of the export for
  every month, so a month OTDA restates carries the restated figures.

## Against FNA

Persons and households equal FNA's figures exactly in every month FNA
publishes (October 2019 to July 2026). That is expected rather than
reassuring: FNA's figure is the state's own report, so the comparison
confirms that the two files hold one count.

Benefit dollars run about 1 percent above FNA's (median 1.014), and by more
than 2 percent in 25 of 82 months, almost all from 2021 to early 2024. No month falls outside the
0.95 to 1.60 guard. OTDA's figure is every non-canceled issuance in the
month. The reading the evidence best supports is that FNA's figure is net of
returns and expungements and leaves out some replacements; neither FNA nor
most states document it. `docs/notes/ny-benefits-gap.md` traces the
difference month by month.
