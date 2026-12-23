# Building the panel and the page

How to rebuild everything in this repository from the archive
and keep the sources current. The README says what the
data is; this is the maintainer's document. Commands run from the repo root.

## Setup

Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```bash
uv sync               # creates .venv from the lockfile
uv run pytest -n 8    # on eight processes; the parser tests read committed fixtures; no network
```

The tests of the page's report form run `site/report.js` under Node and are
skipped without it.

The archive, every file the parsers read, is its own repository,
[snap-county-panel-sources](https://github.com/nathancrtr/snap-county-panel-sources),
mounted at `data/raw/` as a git submodule, about 1.2 GB of files (about
600 MB to clone). The
code and docs need nothing from it, the suite skips the few tests that
read it, and a rebuild needs it. Clone with it,
or add it to a clone you already have:

```bash
git clone --recurse-submodules https://github.com/nathancrtr/snap-county-panel
git submodule update --init      # in an existing clone; data/raw is empty until then
```

A commit on `main` names the archive commit it was built against; `git
submodule update` after a pull moves `data/raw/` to it.

## Build the panel and view the page

Nothing under `data/interim/`, `data/panel/` or `data/site/` is
committed. Everything the page needs is rebuilt from the
archive, without the network. Start from empty `data/interim/`,
`data/panel/` and `data/site/`, as the refresh script does: `build` takes
every interim table it finds, so one left from an earlier run enters the
panel.

```bash
# 1. FNA's state totals, then each state's archived files -> data/interim/
uv run snap-panel parse fns
for st in al az ca co ct fl ga hi ia il in ks la ma md me mi mn mo ms mt nc nj ny oh or pa sc sd tn tx ut va vt wi; do
  uv run snap-panel parse $st     # the 35 panel states; tests/test_build_doc.py checks this list
done
uv run snap-panel parse popest     # Census county population, for each unit's share
uv run snap-panel parse fns-county # FNA's county file, set beside each county's count (site data refuses without it)
uv run snap-panel parse abawd      # the waiver dates, for each state's clock month (site data refuses without it)

# 2. Reconcile every parsed state against FNA -> data/panel/
uv run snap-panel build

# 3. The page's data -> data/site/
uv run snap-panel site geo         # one TopoJSON of the units per state
uv run snap-panel site data        # the JSON the page reads

# 4. Serve the checkout as the deploy serves it
python3 scripts/serve.py           # http://127.0.0.1:8765/
```

Then open <http://127.0.0.1:8765/>. `scripts/serve.py` serves the build's
`data/site/html/` (every page but the report form written as HTML: the
home, state, county and office, applications and closures, and notes pages; the
page's shell `404.html`, `robots.txt` and `sitemap.xml`) and `site/` at the
root, the checkout's `data/site/`, `data/raw/` and `docs/` at their own
paths, and the shell under 404 at any other address, where the script draws
the page; `python3 -m http.server` cannot, since each page has a path of its
own. The page loads D3 and Observable Plot from jsDelivr, so the browser
needs a connection.

Routes (each a path with a trailing slash since 2026-12-18): `/` is the home
page, `/state/<st>/` a state (`/state/az/`), `/state/<st>/flows/` its
applications and closures (Louisiana, California, North Carolina),
`/unit/<st>/<id>/` a county or office (`/unit/il/053/`), `/notes/` the notes
on the numbers (`/notes/<st>/` a state's section) and `/report/` the report
form. `?measure=households` opens a state or county page on that measure,
and `?chart=<id>` scrolls to a section (`chart`, `rows`, `map`, `months`, `checked`);
the older chart ids, `#/known-issues` and every hash address from before
(`#/state/az`) lead to where those now are.

After a new month is parsed, rerun `build` and both `site` commands.
`site data --state az` rebuilds one state's files.

These steps write no `data/site/built-from.json`. Only
`scripts/refresh-site-data.sh`, below, writes it, naming the commit it built
from, and `scripts/deploy-site.sh` and `scripts/release.sh` refuse to run
without it. Before a deploy or a release, build with the script.

To keep the main checkout's page current without the steps above, install
the post-merge hook once:

```bash
scripts/git-hooks/install.sh
```

After each `git pull` on `main`, it runs `scripts/refresh-site-data.sh` in
the background. The script builds steps 1 to 3 in its own worktree
inside the checkout (`<checkout>/.claude/worktrees/site-build`), the state parsers six at a time,
about two minutes in all. It then swaps `data/panel/` and `data/site/` into
the checkout, so `scripts/serve.py` serves the new build without a
half-written moment. `data/site/built-from.json` names the commit it was
built from. When a pull changes nothing under `src/`, `data/raw/`, `docs/`
or `site/`, nor `pyproject.toml`, `uv.lock`, `CITATION.cff` or `.gitmodules`, it does nothing. A failed build leaves the
previous one in place and, on macOS, posts a notification. The log is
`~/Library/Logs/snap-county-panel/site-refresh-<date>.log` on macOS and under
`~/.local/state/snap-county-panel/` elsewhere. Run the script
by hand for the first build, or with `FORCE=1` to rebuild regardless.

## Keeping sources current

Each source has a `fetch` command, which archives what the state has
published, and each panel state a `parse` command, which reads the archive
into `data/interim/<st>.parquet` (Kentucky, Idaho and Oklahoma are archived
for a parser not yet written and have `fetch` only):

```bash
uv run snap-panel registry             # the sources, from docs/snap_county_data_inventory.csv
uv run snap-panel fetch fns            # FNA's data page and its state files
uv run snap-panel fetch tx && uv run snap-panel parse tx
uv run snap-panel fetch -h             # every source; `fetch <st> -h` for its options
```

Five sources are archived from files a person saves in a browser: three
sites refuse the project's downloads, and two (Michigan's and Hawaii's)
forbid scripts in their terms of use (decided 2026-12-11). For Arizona's
bulletins, Minnesota's landing page, Maine's Data & Reports page and enrollment
workbook, Michigan's Green Book search listing and Green Books, and Hawaii's
SNAP page, media listings and summaries, save the files into
`data/import/<st>/` and run `snap-panel import <st>` (`az`, `mn`, `me`, `mi`
or `hi`), which moves them into the archive. Arizona, Maine, Michigan and
Hawaii have no `fetch` command. `import mi` and `import hi` say what to save
when the folder is empty and, after an import, name what the listings hold
that is not yet archived; `docs/sources/mi.md` and `docs/sources/hi.md`,
*Hand import*, give the details.

A weekly job on the maintainer's machine (Mondays at 07:00) runs `fetch` for
Indiana, Texas, Kentucky, Idaho, Oklahoma and Virginia: five sources whose pages
overwrite files or keep only recent months, and Virginia, whose page holds
three calendar years and may drop the oldest, though no month has been seen
to leave it (others that overwrite, Vermont's and Montana's among them, are
fetched by hand; issue #7),
and opens a `scheduled-fetch/<date>` PR when one of them publishes something
new; a failure opens or comments on a "Scheduled fetch failing" issue. It is
moving to GitHub Actions; `docs/hosted-fetch.md` describes the workflow.

`snap-panel freshness` lists each source in the built panel with its newest
month and the date its next month is due, from the inventory's `lag_days`,
and exits 3 when a source is past due (`--markdown` prints the table of the
overdue ones). Run it after `build` to see what to fetch;
`docs/publication-lags.md` gives the evidence for each source's lag.

## Validation

- **Reconciliation.** `build` compares every state-month with FNA and flags
  a gap over 2 percent on persons or households (`fns_gap`). It flags and
  never drops. Each `docs/sources/<st>.md` says how that state compares.
- **The double read** (`docs/validation/double-read.md`). A language model
  reads the pages of the PDFs the parsers use that hold a county table,
  without seeing their output, and the two readings are compared cell by
  cell. It has read the candidate pages of fifteen of the sixteen states whose county
  counts come from PDFs (2026-12-22; Maine's are not read yet); issue #42 holds the pages it could not compare. `snap-panel validate double-read
  plan` is free; `submit` bills the API and refuses without `--confirm`.
- **FNA's own files.** `snap-panel validate fns-county` adds FNA's county file
  up by state against its state file and searches it for rows that print one
  another's figures. `snap-panel validate fns-vintages <date> <date>` lists
  what FNA changed between two archived copies of its state file.

## Releases

A release is a dated snapshot a reader can cite and come back to: the
Parquet, the dictionary, the fetch log and the page's data as they were on
one day, attached to a GitHub release under a tag. The page always serves
the current build; a release does not move.

```bash
# 1. in a small PR: CITATION.cff's version to today, YYYY.MM.DD, and
#    date-released to today, and CHANGELOG.md's Unreleased heading renamed
#    to that version; on the first release, with the archive repository
#    made public, also ARCHIVE_NOTE in src/snap_panel/site/words.py set to
#    None, so the page stops saying its source-file links answer "not
#    found"; merge it and let the post-merge hook rebuild, which it does
#    because CITATION.cff is one of its inputs, so built-from.json names
#    the release PR's merge
# 2. from the main checkout, clean, on main, built from HEAD
scripts/release.sh            # tag v<version>, assets, generated notes
scripts/release.sh --draft    # the same as a draft, to look at first
```

The script checks each of those conditions and stops at the first one that
fails, and refuses a version with no section in `CHANGELOG.md`; the notes
open with that section. Like the deploy, it also refuses a `manifest.json`
whose `links` do not name the code repository at HEAD and the archive at
the commit HEAD pins, so the released manifest's methods link opens the
methods of the commit the release is of. Assets: `panel.parquet`, `panel-csv.zip`, `dictionary.json`, `manifest.json`,
`fetch_log.jsonl`, `site-data.tar.gz` and `SHA256SUMS`. The notes come from
the build: FNA's data date, the panel's hash, the commit and each state's
latest month, the states with no page (`manifest.json` `no_page`, Georgia)
counted and listed beside those with one. Cut one when a month closes for most states or when a
correction changes published numbers, not on the weekly fetch.

`panel-csv.zip` is the whole panel for a reader with a spreadsheet and no
Parquet reader: one CSV per state and one for FNA's totals (decided 2026-12-22,
issue #20). One CSV of everything would be about 140 MB, and its 988,932 rows are
close to the 1,048,576 a worksheet holds. `site data` writes it on a full build
(`site/csv_zip.py`) and refuses a state whose file would pass that limit.
California's is the longest, 275,648 rows.

### Zenodo (planned 2026-11-03; both records published for release 2026.12.17)

Zenodo gives each version a DOI and one *concept DOI* that always resolves
to the latest version. It needs the repository public.

- **The code: Zenodo's GitHub integration.** Once it is turned on for this
  repository, each published GitHub release becomes a Software record
  automatically. It archives the release's source zip only, not the files
  attached to the release: the integration (`invenio-github`) downloads the
  release's `zipball_url` and nothing else (`invenio_github/api.py`, read
  2026-11-03). The repository's `.zenodo.json` (decided 2026-11-07) gives
  the code record its own title and links it to the data, and Zenodo then
  ignores `CITATION.cff` for it
  ([help.zenodo.org, Zenodo JSON file](https://help.zenodo.org/docs/vcs/describe-software/zenodo-json/),
  read 2026-12-17). It carries no `version`, so the record takes the
  release's tag, and `tests/test_zenodo_json.py` holds its creators, keywords and license
  to `CITATION.cff`'s and its relations to a known set. Once the Dataset record has a DOI, add it
  to `related_identifiers`.
- **The data: a Dataset record, uploaded by us.** Because the integration
  leaves the attachments out, each release's files (`panel.parquet`,
  `panel-csv.zip`, `dictionary.json`, `manifest.json`, `fetch_log.jsonl`, `site-data.tar.gz`,
  `SHA256SUMS`, about 50 MB) go up as a new version of one Dataset record,
  by hand or through Zenodo's REST API, with the release's version and date,
  CC BY 4.0, and a related identifier pointing to the GitHub release. A
  record holds up to 50 GB and 100 files
  ([support.zenodo.org, size limits](https://support.zenodo.org/help/en-gb/1-upload-deposit/80-what-are-the-size-limitations-of-zenodo)).
  Zenodo advises interlinking records that belong together through each
  record's *Related identifiers*
  ([one record or two](https://support.zenodo.org/help/en-gb/1-upload-deposit/68-should-i-upload-data-and-software-in-one-or-two-records)).
- **Citation.** `CITATION.cff` describes the dataset, so its `doi` is the
  Dataset record's concept DOI, and the page's cite line picks it up at the
  next build. The README gives both DOIs.

On the first release day, after the archive repository is public: turn on the
integration for this repository; reserve the Dataset record's DOI; in the
release PR, put that DOI in `.zenodo.json`'s `related_identifiers`, and the
concept DOI in `CITATION.cff`'s `doi` if Zenodo shows it before the first
publish; cut the release with `scripts/release.sh`; upload its files as the
Dataset record's first version; then, after the production deploy, add both
DOIs to the README (and `CITATION.cff`'s `doi`, if it waited) in a PR. A
README change does not rebuild the page, so a deploy after that PR needs
`FORCE=1 scripts/refresh-site-data.sh` first.

Decided 2026-11-07: the data is uploaded by hand for the first release and
by a script before the second (it needs a Zenodo API token in `.env`). The
archive of source files (about 1.2 GB) is not deposited yet; whether it is,
once or with each release, is open.

## Deploying the page

The page is served by Cloudflare as a Worker with static assets and no
script (`snap-county-panel` on Nathan's account), uploaded from the Mac:

```bash
npx wrangler login                 # once
# once: the account that holds the Worker, kept outside the repository
mkdir -p ~/.config/snap-county-panel && echo <account id> > ~/.config/snap-county-panel/cloudflare-account-id
scripts/deploy-site.sh --dry-run   # assemble the upload and check it
scripts/deploy-site.sh             # the preview: a new version under the alias `preview`, noindex
scripts/deploy-site.sh --production   # the public page: HEAD at origin/main, no noindex
```

The script uploads the checkout's `site/` at the root, the build's
`data/site/html/` over it, and `data/site/` (less `html/`) at `/data/site/`.
`data/site/html/` holds `index.html`, the home page less its finder and map,
its footer and its metadata (a description, the canonical address, what a
shared link shows and a schema.org `Dataset` record) written in as HTML for readers, search engines and
agents that run no script, and `robots.txt` and `sitemap.xml`; a full `site
data` writes them (`src/snap_panel/site/front.py`, decided 2026-12-18). The
page's address until 2026-12-18, `/site/`, and everything under it redirect
to the same path at the root (301), the hash kept by the browser. It refuses
unless `data/site/built-from.json` names HEAD (the post-merge hook keeps the
main checkout's build current) and `data/site/manifest.json`'s `links` name
the code repository at HEAD and the archive at the commit HEAD pins. In the copy of
the manifest it uploads it sets `links.deployed`, so the page links source
files and the methods to GitHub and asks for no local copy
(`docs/site/data.md`, *Links out of the site*). An upload also refuses unless it names the
Cloudflare account, by `CLOUDFLARE_ACCOUNT_ID` or the file above, so a wrangler
login that can see other accounts never has wrangler pick one. The preview is at
`preview-snap-county-panel.<account>.workers.dev`, open to anyone who has the
address since 2026-12-02 and served `noindex`. Cloudflare Access (set in the
dashboard) still restricts the Worker to Nathan, and one Access application
for the preview hostname alone lets everyone through, so every other
hostname of the Worker (each uploaded version's own address, any other
alias) redirects a request without his login to the Access sign-in.
Where the deployed Worker answers is set in `deploy/wrangler.jsonc`:
`workers_dev` is off, and `routes` holds the page's domain,
`snapcountypanel.org`, as a Workers custom domain: `scripts/deploy-site.sh
--production` attaches it, and Cloudflare creates its DNS record and
certificate. The Access rule above covers that hostname too until it is
given the same open policy as the preview. `www.snapcountypanel.org` is not the
Worker's: a proxied DNS record and a redirect rule in the domain's own Cloudflare
settings (2026-12-23) send it to the same path at `snapcountypanel.org` (301). Cloudflare serves requests for
static assets without billing them, and a Worker's assets may hold 20,000
files of up to 25 MiB each on the Free plan (Cloudflare, Workers limits and
static-assets billing, read 2026-11-07); the script checks both.

## Where things are

```text
src/snap_panel/
  commands/<st>.py    each source's fetch and parse commands
  fetch/              the archiver (archive.py) and one fetcher per source
  parse/              one parser per source
  crosswalk/          units that are not counties, and their member counties
  panel.py            reconciliation against FNA
  site/               the page's data (geo.py, data.py)
  validate/           the double read and the comparison with Pukelis's file
site/                 the page: HTML, CSS and ES modules, no build step
docs/
  snap_county_data_inventory.csv   the sources registry
  methods.md          how the panel is built and checked, state by state
  sources/            one note per state
  site/               the page's design and its review
  validation/         the double read and the Pukelis comparison
data/raw/             the archive, a submodule (nathancrtr/snap-county-panel-sources)
tests/                the suite; each parser's test reads tests/fixtures/<source>/
```

`AGENTS.md` holds the conventions and settled decisions. `docs/methods.md`
and each state's note hold the reconciliation facts.
