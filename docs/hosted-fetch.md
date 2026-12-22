# The hosted fetch

The `scheduled-fetch` workflow makes the weekly fetch on a GitHub-hosted runner, where anyone
can read its log. It is written to replace the job on the maintainer's machine
([#7](https://github.com/nathancrtr/snap-county-panel/issues/7)). As of 2026-12-21 it has no
schedule, and the weekly job still does the real fetch, of its six sources.

The hosted job fetches 30: those six, the seven approved to join them, FNA's state totals, and
sixteen that are otherwise fetched by hand. Each was fetched on a runner in the shadow run of
2026-12-21. North Carolina and Montana join when a shadow run has fetched them. Tennessee and
South Carolina, which refuse a runner's address, and the five hand imports stay with a person.

## What a run does

| Job | What it does | What it may write to |
|---|---|---|
| `fetch` | Fetches each line of `scripts/scheduled-fetch-sources.txt` against the archive's `main`. A source that fails does not stop the next. Saves the new files and their log lines as an artifact, `bundle-<attempt>`, kept 90 days. | Nothing |
| `build` | Adds the bundle to its own copy of the archive, runs every parser, builds the panel and the page's data, and runs `snap-panel freshness`. | Nothing |
| `archive` | Checks the bundle again, commits it on the archive's `main` and pushes. Does not wait for `build`, so a file a state has since overwritten is kept even when it does not parse. | `snap-county-panel-sources`, contents |
| `pull-request` | Opens a `scheduled-fetch/<date>` pull request that moves `data/raw` to that commit, or adds to the one already open, and says whether the panel builds from it. | `snap-county-panel`, contents and pull requests |
| `report` | Opens or comments on "Scheduled fetch failing", and keeps the "Sources overdue" issue. The run is red when anything failed. Then pings the missed-run alarm. | `snap-county-panel`, issues |

A run stores something only when a source has changed. Many sources' pages differ on every
visit, or whenever the site is restyled, with nothing new on them; those are stored only when a
link the fetcher follows, another document linked or a date printed changes, or on Oregon's any of
its words (`archive_page` in `fetch/archive.py`).

A run must not overlap the weekly job on the maintainer's machine (Mondays at 07:00). If both store the same
file, the archive refuses the hosted run's whole bundle. So that job is unloaded before this workflow's
schedule is turned on.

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

## The missed-run alarm

A run that never starts opens no issue, and GitHub can delay or drop a scheduled run. So the last
step of a real run pings a check on [Healthchecks.io](https://healthchecks.io), which emails the
maintainer when the ping has not come 12 hours after a scheduled start. The ping says only that a run
reached its report: a run whose sources failed sends it too, because the issue speaks for that
one. A dry run sends none, and neither does a run of a branch other than `main`.

A maintainer sets it up once, with a Healthchecks.io account:

1. **Add a check** named `snap-county-panel scheduled fetch`. Its schedule is **Cron**, with the
   expression `17 11 * * 1` (Mondays at 11:17), the time zone **UTC**, and a grace time of 12 hours. The
   workflow's own schedule has to be the same expression when it is turned on.
2. **Check that it emails you**: the email integration is on for that check. Turn on the daily
   reminder too (Account Settings, Email Reports): the check sends one email when it goes down, and
   nothing more for the Mondays after that until a ping has come.
3. **Store its ping URL** in this repository as the secret `FETCH_PING_URL` (Settings, Secrets and
   variables, Actions, New repository secret). It is a repository secret and not in the
   `fetch-archive` environment, because the `report` job must not be able to read the App's key.
   Anyone who has the URL can send a false ping, and nothing more.
4. **After the next real run, see that the check is "Up".** The run's ping step fails if
   Healthchecks.io does not know the URL.

The check stays "New" and sends no alert until its first ping, which the next real run sends. From
then on it expects one every Monday. While the schedule is off, pause it after each real run started by
hand, because a ping takes a paused check back to "Up". Until the secret is stored, a real run shows a
warning in place of the ping.

When the email comes, look at the workflow's page under Actions. If GitHub has disabled the
workflow (it does so after 60 days with no activity in the repository), enable it; then start a real
run by hand, whose ping clears the alarm. Any real run counts, whatever week it belongs to:
re-running an older run's failed jobs on a Monday after 11:17 UTC can hide that Monday's missing run.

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
