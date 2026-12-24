# The hosted fetch

The `scheduled-fetch` workflow makes the weekly fetch on a GitHub-hosted runner, where anyone
can read its log. It is written to replace the job on the maintainer's machine
([#7](https://github.com/nathancrtr/snap-county-panel/issues/7)). As of 2026-12-21 it has no
schedule, and the weekly job still does the real fetch, of its six sources.

The hosted job fetches 30: those six, the seven approved to join them, FNA's state totals, and
sixteen that are otherwise fetched by hand. Each was fetched on a runner in the shadow run of
2026-12-21. North Carolina and Montana join when a shadow run has fetched them. Tennessee and
South Carolina, which refuse a runner's address, and the five hand imports stay with a person.
Indiana's fetch has gained a second site since that run: `fetch in` also asks STATS Indiana
(`www.stats.indiana.edu`, from 2026-12-24), whose address has not been tried from a runner. If it
refuses, the run still stores Indiana's PDFs and reports `fetch in` as failed.

## What a run does

| Job | What it does | What it may write to |
|---|---|---|
| `fetch` | Fetches each line of `scripts/scheduled-fetch-sources.txt` against the archive's `main`. A source that fails does not stop the next. Saves the new files and their log lines as an artifact, `bundle-<attempt>`, kept 90 days. | Nothing |
| `build` | Adds the bundle to its own copy of the archive, runs every parser, builds the panel and the page's data, and runs `snap-panel freshness`. | Nothing |
| `archive` | Checks the bundle again, commits it on the archive's `main` and pushes. Does not wait for `build`, so a file a state has since overwritten is kept even when it does not parse. | `snap-county-panel-sources`, contents |
| `pull-request` | Opens a `scheduled-fetch/<date>` pull request that moves `data/raw` to that commit, or adds to the one already open, and says whether the panel builds from it. | `snap-county-panel`, contents and pull requests |
| `report` | Opens or comments on "Scheduled fetch failing", and keeps the "Sources overdue" issue. The run is red when anything failed. | `snap-county-panel`, issues |

A run stores something only when a source has changed. Many sources' pages differ on every
visit, or whenever the site is restyled, with nothing new on them; those are stored only when a
link the fetcher follows, another document linked or a date printed changes, or on Oregon's any of
its words (`archive_page` in `fetch/archive.py`).

A run must not overlap the weekly job on the maintainer's machine (Mondays at 07:00). If both store the same
file, the archive refuses the hosted run's whole bundle.

When nothing new was stored, `archive` and `pull-request` do not run, and the "unchanged" log
lines stay in the artifact. A dry run, which is what the "Run workflow" button starts unless its
box is cleared, runs `fetch` and `build` and writes its report on the run's page only.

"Sources overdue" is read from a panel that includes the files just fetched, so a month waiting
in an unmerged pull request does not count as overdue.

## Why the jobs are separate

The `fetch` job reads whatever the states' sites send, so it holds no credential. The two jobs
that push run only `scripts/hosted_fetch.py`, on the runner's own Python, with nothing installed.
Each mints a token for one repository, which is revoked when the job ends, and uses GitHub's own
actions pinned by commit.

`append` takes a bundle whole or refuses it whole. Every file must be new, sit at
`<source_id>/<date>/<name>` for a source in the registry, and match the hash and size of a log
line. The date is the run's, or, for a file from the Wayback Machine, the day it was captured. The commit is then read back from git, and may only add those files and lengthen
`fetch_log.jsonl`. The archive's `main` also refuses a force-push or a deletion (a ruleset, since
2026-12-21). These checks show that a file is the one the `fetch` job stored; they cannot show
that a site sent the right file, which is what reviewing the pull request is for.

## Setup, once

A maintainer does this before the first real run. A dry run needs none of it.

1. **Register the App.** On GitHub: Settings, Developer settings, GitHub Apps, New GitHub App.
   - Name: for example `snap-county-panel-fetch`. Commits and pull requests carry it as
     `<name>[bot]`.
   - Homepage URL: this repository's.
   - Webhook: clear **Active**.
   - Repository permissions: **Contents**, read and write; **Pull requests**, read and write.
     Leave the rest.
   - Where it can be installed: **Only on this account**.
2. **Keep its credentials.** On the App's page, copy the **Client ID** and generate a private
   key, which downloads a `.pem` file.
3. **Install it.** On the App's page, Install App, choosing **Only select repositories**:
   `snap-county-panel` and `snap-county-panel-sources`.
4. **Make the environment.** In this repository: Settings, Environments, New environment, named
   `fetch-archive`. If a real run was started before this, GitHub has made it already, with no
   protection; open that one. Under **Deployment branches**, choose selected branches and add `main`, so a
   workflow on another branch cannot read the key.
5. **Store them in that environment.** The Client ID as the variable `FETCH_APP_CLIENT_ID`, and
   the `.pem` file's whole text as the secret `FETCH_APP_PRIVATE_KEY`. Then delete the `.pem`.

If the key is ever exposed, delete it on the App's page, which stops it working, and store a new one.

## When a run fails

- **One source failed.** What the others stored is archived. Fix the fetcher, or run the workflow
  again if the site was down. A second run on one day (by UTC) fails for a source that has replaced a
  file since the first one stored it, because the archiver does not store two versions of a
  file under one date. A second run is safe otherwise. When it is refused, run again the
  next day if the first run's fetch of that source had failed partway; if it had succeeded, the
  files it found are held.
- **`archive` failed.** The files are in the run's `bundle-<attempt>` artifact. If the cause has
  passed, use **Re-run failed jobs** within 30 days, which sends the same bundle without fetching
  again; if the first push had gone through, the second adds nothing. A re-run uses the code of the
  original run, so when the fix was a change to this repository, send the bundle by hand (below).
- **Something was left out.** A fetch stopped partway can leave a file with no log line. It is in
  the artifact's `left-out.tar`, and not in the archive. Run that source's fetch again; the file
  matters only if the state has replaced it since.
- **The pull request's tests fail.** The pull request moves only `data/raw`. A new month can make a
  sentence on the page untrue, which stops the page's build, or change a value a test holds. The
  files are archived either way; correct the sentence or the test on the pull request's branch.
- **`build` failed.** The files are archived, and the pull request says which step refused them.
  When that source's fetch also failed, its files are only part of a set, and the parser refuses
  a set with fewer files than the one before: fetch it again the next day. Otherwise fix the
  parser before merging.
- **`pull-request` failed.** The archive has the commit. **Re-run failed jobs** opens the pull request.

To send a bundle by hand, from a panel checkout with the fixed code and push access to the archive:

```bash
gh run download RUN_ID --name bundle-1 --dir /tmp/bundle
git clone git@github.com:nathancrtr/snap-county-panel-sources.git /tmp/sources
python3 scripts/hosted_fetch.py append --bundle /tmp/bundle --archive /tmp/sources --push
```

It makes the same checks and prints the commit, which a pull request here then pins in `data/raw`.

A run that never starts reports nothing. GitHub can delay or drop a scheduled run, so before a
schedule is turned on, something outside Actions has to notice a week with no run
([#7](https://github.com/nathancrtr/snap-county-panel/issues/7)).
