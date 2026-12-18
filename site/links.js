// Where the page's links to files of the checkout go (docs/site/design.md, *Links out of the
// page*): an archived source file (data/raw/...) and docs/methods.md. The same site/ is served
// from a checkout (scripts/serve.py: site/ at the root, and the checkout's data/ and docs/ at
// their own paths) and from the deploy, which serves site/ at its root and data/site/ beside it,
// and nothing else of the checkout. The deploy says so in the copy of manifest.json it uploads
// (`links.deployed`), and there the page asks nothing and links GitHub. Elsewhere the page asks
// once whether a local copy answers beside it, links that copy where one does, and otherwise
// the file on GitHub, from manifest.json's `links`. With neither there is no link.
// No DOM and no imports, so Node runs it in the tests.

/** The archive submodule's place in the checkout; every archive path starts with it. */
export const ARCHIVE_ROOT = "data/raw/";
export const METHODS = "docs/methods.md";
/** One file of each kind that is there whenever the checkout's copy is: the archive's own log,
 * and the methods document itself. */
export const PROBES = { archive: "/data/raw/fetch_log.jsonl", code: "/docs/methods.md" };
/** How long the page waits for each answer before it links GitHub instead. */
export const PROBE_MS = 1500;
const NONE = Object.freeze({ archive: false, code: false });

/** A path with each part escaped (file names carry spaces and "="). */
export const escaped = (path) => path.split("/").map(encodeURIComponent).join("/");

/** Which local copies answer beside the page: {archive, code}, each true or false. One HEAD
 * request each. A copy counts only when it answers 200 with something other than HTML (a
 * server that answers every address with the page itself has no copy), within `ms`; a request
 * that fails, or has not answered by then, counts as no copy. */
export async function localCopies(fetchFn = globalThis.fetch, ms = PROBE_MS) {
  const answers = async (url) => {
    let timer;
    const late = new Promise((resolve) => { timer = setTimeout(() => resolve(false), ms); });
    const asked = (async () => {
      try {
        const r = await fetchFn(url, { method: "HEAD", cache: "no-store", signal: AbortSignal.timeout(ms) });
        const type = (r.headers?.get?.("content-type") ?? "").toLowerCase();
        return r.status === 200 && !type.startsWith("text/html");
      } catch { return false; }
    })();
    try { return await Promise.race([asked, late]); } finally { clearTimeout(timer); }
  };
  const [archive, code] = await Promise.all([answers(PROBES.archive), answers(PROBES.code)]);
  return { archive, code };
}

/** A path of the checkout as the page links it: the local copy where it answers, else the
 * file on GitHub, else null (the name is printed without a link). */
export function repoHref(path, links, local) {
  if (!path) return null;
  const inArchive = path.startsWith(ARCHIVE_ROOT);
  if (inArchive ? local?.archive : local?.code) return `/${escaped(path)}`;
  const base = inArchive ? links?.archive : links?.code;
  return base ? base + escaped(inArchive ? path.slice(ARCHIVE_ROOT.length) : path) : null;
}

/** The line printed beside archive links, where they go to GitHub and the build gives one. */
export function archiveNote(links, local) {
  return !local?.archive && links?.archive ? links.archive_note ?? null : null;
}

/** What a page links, from the manifest's `links` (null where it did not load) and `probe`, a
 * function giving `localCopies()`'s answer, called only where the page is not the deploy:
 * {local, href(path), note()}. */
export async function linkPlan(links, probe) {
  const local = links?.deployed ? NONE : await probe();
  return { local, href: (path) => repoHref(path, links, local), note: () => archiveNote(links, local) };
}

/** `fn`, called once however often it is asked for. */
export function once(fn) {
  let p;
  return () => (p ??= fn());
}
