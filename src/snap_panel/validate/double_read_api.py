"""Every call the double read makes to the Anthropic API, and the verbs that make them.

`double_read.py` holds the rest (pages, requests, results, the diff) and says
what the double read is. The rule kept here is money: `count_tokens` is free
and runs whenever a key is found; creating a batch bills, and the two verbs
that do it (`submit`, `adjudicate_submit`) print an estimate and send nothing
without `confirm`. Collecting results costs nothing.

The key is never printed.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Iterable, Iterator, Mapping

import polars as pl

from snap_panel.paths import REPO_ROOT
from snap_panel.validate import double_read as dr


def api_key(env: Mapping[str, str] | None = None, dotenv: Path | None = None) -> str | None:
    """ANTHROPIC_API_KEY from the environment, else from a `ANTHROPIC_API_KEY=...` line in the repo's .env."""
    env = os.environ if env is None else env
    if env.get("ANTHROPIC_API_KEY"):
        return env["ANTHROPIC_API_KEY"]
    candidates = [dotenv] if dotenv is not None else [REPO_ROOT / ".env", _main_checkout() / ".env"]
    for dotenv in candidates:
        if not dotenv.exists():
            continue
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("export "):
                line = line[len("export ") :].lstrip()
            if line.startswith("ANTHROPIC_API_KEY="):
                return line.split("=", 1)[1].strip().strip("'\"") or None
    return None


def _main_checkout() -> Path:
    """The checkout that owns .git. A worktree carries no .env of its own, and the key lives in the main one."""
    import subprocess

    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return REPO_ROOT
    return Path(out).parent


def client(key: str):
    import anthropic

    return anthropic.Anthropic(api_key=key)


def count_input_tokens(cl, params: dict) -> int:
    """Free: the input tokens one request would bill."""
    return cl.messages.count_tokens(
        model=params["model"], system=params["system"], messages=params["messages"], output_config=params["output_config"]
    ).input_tokens


def create_batch(cl, requests: list[dict]) -> tuple[str, str]:
    """Bills. (batch id, created_at)."""
    batch = cl.messages.batches.create(requests=requests)
    return batch.id, batch.created_at.isoformat()


def raw_results(cl, batch_id: str) -> Iterator[str]:
    """The batch's result lines as the API sent them."""
    with cl.messages.batches.with_streaming_response.results(batch_id) as resp:
        for line in resp.iter_lines():
            if line.strip():
                yield line


# ---------------------------------------------------------------- verbs


def _say(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _state_sources() -> dict[str, str]:
    """source_id -> state FIPS for every state row of the registry."""
    from snap_panel.registry import load_registry

    return {s.source_id: s.state_fips for s in load_registry().values() if s.level == "state"}


def _need_key() -> str | None:
    key = api_key()
    if key is None:
        _say("no ANTHROPIC_API_KEY in the environment or in .env")
    return key


def _page_bytes(entries: Iterable) -> Iterator[tuple[object, bytes]]:
    """(entry, its page as a PDF) in file order, reading each file once. An entry has .path and .page."""
    by_path: dict[str, list] = defaultdict(list)
    for e in entries:
        by_path[e.path].append(e)
    for path, es in by_path.items():
        data = (REPO_ROOT / path).read_bytes()
        wanted: dict[int, list] = defaultdict(list)
        for e in es:
            wanted[e.page].append(e)
        for page, one, _ in dr.iter_pages(data):
            for e in wanted.get(page, ()):
                yield e, one


def _counted_input(cl, samples: dict[str, list[dict]]) -> dict[str, float]:
    out = {}
    for sid, params in samples.items():
        counts = [count_input_tokens(cl, p) for p in params]
        out[sid] = sum(counts) / len(counts)
    return out


def _estimate_and_print(model: str, requests_by_source: dict[str, int], samples: dict[str, list[dict]], key: str | None) -> list[dr.EstimateRow]:
    counted = {}
    if key is not None and samples:
        try:
            counted = _counted_input(client(key), samples)
        except Exception as e:  # an estimate falls back to the assumption; it never stops the run
            _say(f"count_tokens failed ({type(e).__name__}: {e}); assuming {dr.ASSUMED_INPUT_TOKENS} input tokens a page")
    rows = dr.estimate(requests_by_source, model, counted)
    print(dr.format_estimate(rows, model))
    return rows


def plan(sources: list[str] | None, all_pages: bool, out_dir: Path = dr.OUT_DIR) -> int:
    fips = _state_sources()
    unknown = [s for s in sources or () if s not in fips]
    if unknown:
        _say(f"not state sources in the registry: {', '.join(unknown)}")
        return 1
    wanted = sources or list(fips)
    files, missing = dr.pdf_files(wanted)
    if missing:
        _say(f"no data/interim/<source>.parquet for {', '.join(missing)}: run `snap-panel parse <source>` first")
        if sources:
            return 1
    if not files:
        _say("no archived PDF behind any interim file")
        return 1
    entries: list[dr.ManifestEntry] = []
    samples: dict[str, list[dict]] = defaultdict(list)
    by_source: dict[str, list[dr.SourceFile]] = defaultdict(list)
    for f in files:
        by_source[f.source_id].append(f)
    print(f"{'source':8} {'files':>6} {'pages':>7} {'candidates':>11}")
    for sid, fs in sorted(by_source.items()):
        counties = dr.county_pattern(dr.county_names(fips[sid]))
        hint = dr.PAGE_HINTS.get(sid)
        n_pages = n_cand = 0
        for f in fs:
            path = REPO_ROOT / f.path
            if not path.exists():
                _say(f"{f.path} is in the fetch log but not on disk")
                return 1
            for e, one in dr.manifest_entries(f, path.read_bytes(), counties, hint):
                entries.append(e)
                n_pages += 1
                n_cand += e.candidate
                if (all_pages or e.candidate) and len(samples[sid]) < dr.TOKEN_SAMPLE_PAGES:
                    samples[sid].append(dr.read_params(sid, one))
        print(f"{sid:8} {len(fs):>6,} {n_pages:>7,} {n_cand:>11,}")
    out = dr.write_manifest(out_dir / dr.MANIFEST, entries, replacing=by_source)
    print(f"manifest: {len(out):,} pages -> {out_dir / dr.MANIFEST}")
    to_send: dict[str, int] = defaultdict(int)
    for e in entries:
        if all_pages or e.candidate:
            to_send[e.source_id] += 1
    key = api_key()
    if key is None:
        print("no ANTHROPIC_API_KEY: estimating without count_tokens")
    _estimate_and_print(dr.READ_MODEL, dict(to_send), dict(samples), key)
    return 0


def _append_batch(out_dir: Path, record: dict) -> None:
    path = out_dir / dr.BATCHES
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def _send(out_dir: Path, key: str, requests: Iterable[dict], model: str, purpose: str) -> None:
    cl = client(key)
    for chunk in dr.chunk_requests(requests):
        ids = [r["custom_id"] for r in chunk]
        batch_id, created = create_batch(cl, chunk)
        _append_batch(out_dir, dr.batch_record(batch_id, created, model, ids, purpose))
        print(f"batch {batch_id}: {len(ids):,} requests ({ids[0]} .. {ids[-1]})")


def _result_types(out_dir: Path, batches: list[dict]) -> dict[str, str]:
    """Request id -> result type, for the batches whose results `collect` has saved."""
    return {line["custom_id"]: line.get("result", {}).get("type") for b in batches for line in dr.read_jsonl(out_dir / dr.RESULTS / f"{b['batch_id']}.jsonl")}


def submit(sources: list[str] | None, all_pages: bool, confirm: bool, out_dir: Path = dr.OUT_DIR, retry_failed: bool = False) -> int:
    """Send the pages no read batch holds. With `retry_failed`, also those whose newest request came back
    errored, expired or canceled, each under a new id (`retry_ids`); `collect` keeps the newest result."""
    manifest = dr.load_manifest(out_dir / dr.MANIFEST)
    if not manifest:
        _say(f"no {out_dir / dr.MANIFEST}: run `snap-panel validate double-read plan` first")
        return 1
    batches = dr.read_jsonl(out_dir / dr.BATCHES)
    done = {dr.page_id(cid) for cid in dr.submitted_ids(batches, "read")}
    failed = dr.retry_ids(batches, _result_types(out_dir, batches))
    chosen = [e for e in manifest if (all_pages or e.candidate) and (not sources or e.source_id in sources)]
    todo = [e for e in chosen if e.custom_id not in done or (retry_failed and e.custom_id in failed)]
    if len(todo) < len(chosen):
        print(f"{len(chosen) - len(todo):,} pages already in a read batch are not sent again")
    n_failed = sum(e.custom_id in failed for e in chosen)
    if n_failed:
        print(f"{n_failed:,} pages came back unanswered: " + ("resent under a new id" if retry_failed else "add --retry-failed to send them again"))
    if not todo:
        print("nothing to send")
        return 0
    key = _need_key()
    if key is None:
        return 1
    by_source: dict[str, int] = defaultdict(int)
    sample_entries = []
    for e in todo:
        by_source[e.source_id] += 1
        if sum(1 for s in sample_entries if s.source_id == e.source_id) < dr.TOKEN_SAMPLE_PAGES:
            sample_entries.append(e)
    samples: dict[str, list[dict]] = defaultdict(list)
    for e, one in _page_bytes(sample_entries):
        samples[e.source_id].append(dr.read_params(e.source_id, one))
    rows = _estimate_and_print(dr.READ_MODEL, dict(by_source), dict(samples), key)
    if not confirm:
        print(f"nothing sent: rerun with --confirm to send {len(todo):,} requests (about ${sum(r.usd for r in rows):.2f} at batch prices)")
        return 1
    _send(out_dir, key, (dr.read_request(e, one, failed.get(e.custom_id)) for e, one in _page_bytes(todo)), dr.READ_MODEL, "read")
    return 0


def _download(out_dir: Path, batches: list[dict]) -> list[str]:
    """Fetch the results of every ended batch not already on disk; return the ids still running."""
    pending, cl = [], None
    for b in batches:
        dest = out_dir / dr.RESULTS / f"{b['batch_id']}.jsonl"
        if dest.exists():
            continue
        if cl is None:
            key = _need_key()
            if key is None:
                raise SystemExit(1)
            cl = client(key)
        mb = cl.messages.batches.retrieve(b["batch_id"])
        c = mb.request_counts
        print(f"batch {b['batch_id']} ({b['purpose']}): {mb.processing_status}; {c.succeeded} succeeded, {c.errored} errored, {c.processing} processing, {c.expired} expired, {c.canceled} canceled")
        if mb.processing_status != "ended":
            pending.append(b["batch_id"])
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".jsonl.tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            for line in raw_results(cl, b["batch_id"]):
                fh.write(line + "\n")
        tmp.replace(dest)
        print(f"  results -> {dest}")
    return pending


def _result_lines(out_dir: Path, b: dict) -> list[dict]:
    lines = dr.read_jsonl(out_dir / dr.RESULTS / f"{b['batch_id']}.jsonl")
    got = sorted(line["custom_id"] for line in lines)
    if got != sorted(b["custom_ids"]):
        raise dr.DoubleReadError(f"batch {b['batch_id']}: {len(got)} result lines for {len(b['custom_ids'])} requests, or other ids")
    return lines


def collect(out_dir: Path = dr.OUT_DIR) -> int:
    batches = [b for b in dr.read_jsonl(out_dir / dr.BATCHES) if b["purpose"] == "read"]
    if not batches:
        _say("no read batch has been submitted")
        return 1
    pending = _download(out_dir, batches)
    if pending:
        print(f"{len(pending)} batch(es) not ended; reads.parquet is written once every batch has. Rerun collect later.")
        return 1
    manifest = {e.custom_id: e for e in dr.load_manifest(out_dir / dr.MANIFEST)}
    if not manifest:
        _say(f"{out_dir / dr.MANIFEST} is missing or empty; run `plan` first (reads.parquet follows the manifest)")
        return 1
    by_page, dropped = {}, []  # page id -> its rows; a retry's result replaces the one before it
    for b in batches:
        for line in _result_lines(out_dir, b):
            entry = manifest.get(dr.page_id(line["custom_id"]))
            if entry is None:
                # A result page the manifest no longer lists (usually a file the parsers no
                # longer use because a month's newer copy replaced it; `plan` dropped it):
                # kept in its results file, left out of reads.parquet, which follows the manifest.
                dropped.append(line["custom_id"])
                continue
            by_page[entry.custom_id] = dr.read_rows(line, entry, b["model"])
    if dropped:
        shown = ", ".join(dropped[:5]) + (", ..." if len(dropped) > 5 else "")
        print(f"{len(dropped):,} result page(s) are not in the manifest and are left out: {shown}")
    reads = dr.reads_frame([r for rows in by_page.values() for r in rows])
    reads.write_parquet(out_dir / dr.READS)
    pages = reads.group_by("source_id", "custom_id").agg(pl.col("result_type").first())
    for (sid,), part in sorted(pages.group_by("source_id"), key=lambda kv: kv[0]):
        counts = ", ".join(f"{n} {t}" for t, n in sorted(part.group_by("result_type").len().iter_rows()))
        print(f"{sid:8} {part.height:>6,} pages: {counts}")
    print(f"{reads.height:,} rows -> {out_dir / dr.READS}")
    return 0


def adjudicate_submit(confirm: bool, out_dir: Path = dr.OUT_DIR) -> int:
    if not (out_dir / dr.DIFF).exists():
        _say(f"no {out_dir / dr.DIFF}: run `snap-panel validate double-read diff` first")
        return 1
    d = pl.read_parquet(out_dir / dr.DIFF)
    reads = pl.read_parquet(out_dir / dr.READS)
    manifest = {e.custom_id: e for e in dr.load_manifest(out_dir / dr.MANIFEST)}
    targets = dr.adjudication_targets(d, reads, manifest)
    done = dr.submitted_ids(dr.read_jsonl(out_dir / dr.BATCHES), "adjudicate")
    todo = [t for t in targets if t.custom_id not in done]
    print(f"{len(targets):,} pages to reread ({d.filter(pl.col('class') == 'disagree').height:,} disagreements, "
          f"{d.filter(pl.col('class') == 'parser_only').height:,} parser_only cells); {len(targets) - len(todo):,} already sent")
    if not todo:
        return 0
    key = _need_key()
    if key is None:
        return 1
    by_source: dict[str, int] = defaultdict(int)
    sample = []
    for t in todo:
        by_source[t.source_id] += 1
        if sum(1 for s in sample if s.source_id == t.source_id) < dr.TOKEN_SAMPLE_PAGES:
            sample.append(t)

    def params(t, one):
        return dr.adjudicate_params(t.source_id, one, unit=t.unit, month=t.month, measure=t.measure)

    samples: dict[str, list[dict]] = defaultdict(list)
    for t, one in _page_bytes(sample):
        samples[t.source_id].append(params(t, one))
    rows = _estimate_and_print(dr.ADJUDICATE_MODEL, dict(by_source), dict(samples), key)
    if not confirm:
        print(f"nothing sent: rerun with --confirm to send {len(todo):,} requests (about ${sum(r.usd for r in rows):.2f} at batch prices)")
        return 1
    known = {r["custom_id"]: r for r in dr.read_jsonl(out_dir / dr.ADJUDICATION_MANIFEST)}
    known.update({t.custom_id: asdict(t) for t in todo})
    dr.write_jsonl(out_dir / dr.ADJUDICATION_MANIFEST, known.values())
    requests = ({"custom_id": t.custom_id, "params": params(t, one)} for t, one in _page_bytes(todo))
    _send(out_dir, key, requests, dr.ADJUDICATE_MODEL, "adjudicate")
    return 0


def adjudicate_collect(out_dir: Path = dr.OUT_DIR) -> int:
    batches = [b for b in dr.read_jsonl(out_dir / dr.BATCHES) if b["purpose"] == "adjudicate"]
    if not batches:
        _say("no adjudication batch has been submitted")
        return 1
    pending = _download(out_dir, batches)
    if pending:
        print(f"{len(pending)} batch(es) not ended; rerun `adjudicate collect` later.")
        return 1
    results = {}
    for b in batches:
        for line in _result_lines(out_dir, b):
            results[line["custom_id"]] = dr.parse_adjudication(line)
    targets = [dr.Target(**r) for r in dr.read_jsonl(out_dir / dr.ADJUDICATION_MANIFEST)]
    adj = dr.adjudications(targets, results)
    adj.write_parquet(out_dir / dr.ADJUDICATIONS)
    path_of = {e.raw_sha256: e.path for e in dr.load_manifest(out_dir / dr.MANIFEST)}
    (out_dir / dr.HAND_CHECK).write_text(dr.hand_check_markdown(adj, path_of), encoding="utf-8")
    for v in dr.VERDICTS:
        print(f"{v:18} {adj.filter(adj['verdict'] == v).height:>7,}")
    print(f"-> {out_dir / dr.ADJUDICATIONS}, {out_dir / dr.HAND_CHECK}")
    return 0
