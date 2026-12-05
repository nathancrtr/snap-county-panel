// Where the page's links to files of the checkout go (docs/site/design.md, *Links out of the
// page*; decided 2026-12-04): an archived source file (data/raw/...) and docs/methods.md. The
// same site/ is served from a checkout (the root served, the page at /site/) and from the
// deploy, which holds site/ and data/site/ only. The page asks once whether a local copy
// answers beside it; where one does it links that copy, and elsewhere the file on GitHub at the
// commit the build read, from manifest.json's `links`. Neither answering, there is no link.
// No DOM and no imports, so Node runs it in the tests.

/** The archive submodule's place in the checkout; every archive path starts with it. */
export const ARCHIVE_ROOT = "data/raw/";
export const METHODS = "docs/methods.md";
/** One file of each kind that is there whenever the checkout's copy is: the archive's own log,
 * and the methods document itself. */
export const PROBES = { archive: "../data/raw/fetch_log.jsonl", code: "../docs/methods.md" };

/** A path with each part escaped (file names carry spaces and "="). */
export const escaped = (path) => path.split("/").map(encodeURIComponent).join("/");

/** Which local copies answer beside the page: {archive, code}, each true or false. A HEAD
 * request each, once per page load; on the deploy both answer 404. */
export async function localCopies(fetchFn = globalThis.fetch) {
  const answers = async (url) => {
    try { return (await fetchFn(url, { method: "HEAD", cache: "no-store" })).ok; } catch { return false; }
  };
  const [archive, code] = await Promise.all([answers(PROBES.archive), answers(PROBES.code)]);
  return { archive, code };
}

/** A path of the checkout as the page links it: the local copy where it answers, else the
 * file on GitHub, else null (the name is printed without a link). */
export function repoHref(path, links, local) {
  if (!path) return null;
  const inArchive = path.startsWith(ARCHIVE_ROOT);
  if (inArchive ? local?.archive : local?.code) return `../${escaped(path)}`;
  const base = inArchive ? links?.archive : links?.code;
  return base ? base + escaped(inArchive ? path.slice(ARCHIVE_ROOT.length) : path) : null;
}

/** The line printed beside archive links, where they go to GitHub and the build gives one. */
export function archiveNote(links, local) {
  return !local?.archive && links?.archive ? links.archive_note ?? null : null;
}
