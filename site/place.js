// Where a time chart's labels go (docs/site/design.md, *Charts, maps, and tables*): the shutdown band's and each
// rule's, above the plot, and how far its time axis runs. This reads no page, so
// tests/test_site_charts.py runs it under Node.

/**
 * labels: [{text, a, b, kind: "band" | "rule", rule, mark}], where a and b are the label's x
 * span on the chart (a rule's a and b are its x) and a marked span's label carries its `mark`; ruleAts: [{x}], every rule on the chart; width: the
 * chart's; left: the plot's left edge; textWidth(text): a label's width in pixels.
 *
 * Labels go in the row just above the plot where they fit without meeting another label,
 * leaving the frame or lying across another rule. That row is level with the y axis's top
 * label, so a label there starts at or right of the plot's left edge: a rule on the edge takes
 * its label on its right. One that fits nowhere goes a row up and its rule is drawn up to it
 * (the rule's `lift`), so the two read as one; a marked span's outline is drawn up to it the
 * same way (the mark's `lift`). Returns the placed labels, each {x, anchor,
 * text, w, row}, and the highest row used.
 */
export function placeLabels({ labels, ruleAts, width, left, textWidth }) {
  const GAP = 8;
  const spanOf = (o) => (o.anchor === "end" ? [o.x - o.w, o.x] : o.anchor === "middle" ? [o.x - o.w / 2, o.x + o.w / 2] : [o.x, o.x + o.w]);
  const optionsOf = (l) => {
    const w = textWidth(l.text) + 2;
    return l.kind === "rule"
      ? [{ x: l.a - 4, anchor: "end", text: l.text, w }, { x: l.a + 4, anchor: "start", text: l.text, w }]
      : [{ x: l.a, anchor: "start", text: l.text, w }, { x: (l.a + l.b) / 2, anchor: "middle", text: l.text, w }, { x: l.b, anchor: "end", text: l.text, w }];
  };
  const ordered = [...labels].sort((p, q) => p.a - q.a);
  const layout = (raised) => {
    const row0 = [], out = [], failed = [];
    const lines = (l) => ruleAts.filter((r) => r !== l.rule).map((r) => r.x);
    const clear = (l, a, b) => a >= left && b <= width - 2 && row0.every(([c, d]) => b + GAP <= c || a - GAP >= d)
      && lines(l).every((x) => b < x - 3 || a > x + 3);
    for (const l of ordered) {
      if (raised.has(l)) continue;
      let pick = optionsOf(l).find((o) => clear(l, ...spanOf(o)));
      if (!pick && l.kind === "band") {
        // Slide the band's label into the free stretch around the band, if one is wide enough.
        const walls = [left, width - 2, ...lines(l).flatMap((x) => [x - 4, x + 4]), ...row0.flatMap(([c, d]) => [c - GAP, d + GAP])];
        const mid = (l.a + l.b) / 2;
        const lo = Math.max(...walls.filter((x) => x <= mid)), hi = Math.min(...walls.filter((x) => x >= mid));
        const w = textWidth(l.text) + 2;
        const slid = { x: Math.min(Math.max(mid - w / 2, lo), hi - w), anchor: "start", text: l.text, w };
        if (hi - lo >= w && clear(l, ...spanOf(slid))) pick = slid;
      }
      if (pick) { row0.push(spanOf(pick)); out.push({ ...pick, row: 0 }); } else failed.push(l);
    }
    return { out, failed };
  };
  const raised = new Set();
  let placed = [];
  for (let pass = 0; pass < labels.length + 1; pass++) {
    const { out, failed } = layout(raised);
    placed = out;
    if (!failed.length) break;
    raised.add(failed[failed.length - 1]);
  }
  let topRow = 0;
  const upper = [];
  for (const l of [...raised].sort((p, q) => p.a - q.a)) {
    const o = optionsOf(l).find((c) => spanOf(c)[0] >= 2 && spanOf(c)[1] <= width - 2) ?? optionsOf(l)[0];
    let row = 1;
    while (upper.some((u) => u.row === row && !(spanOf(o)[1] + GAP <= u.span[0] || spanOf(o)[0] - GAP >= u.span[1]))) row++;
    upper.push({ row, span: spanOf(o) });
    placed.push({ ...o, row });
    if (l.rule) l.rule.lift = Math.max(l.rule.lift ?? 0, row);
    if (l.mark) l.mark.lift = Math.max(l.mark.lift ?? 0, row);
    topRow = Math.max(topRow, row);
  }
  return { placed, topRow };
}

const HALF_MONTH = 15 * 864e5;
const PAD = 3 * 864e5;

/**
 * A time chart's x domain: half a month either side of its first and last months, widened to
 * hold any point drawn at a date of its own (North Carolina's weeks, each at its last day, the
 * newest past the middle of its month) with three days to spare. start, end: "YYYY-MM"; dates:
 * the points' Dates.
 */
export function timeDomain(start, end, dates = []) {
  const at = (m) => Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 1, 1);
  const lo = Math.min(at(start) - HALF_MONTH, ...dates.map((d) => +d - PAD));
  const hi = Math.max(at(end) + HALF_MONTH, ...dates.map((d) => +d + PAD));
  return [new Date(lo), new Date(hi)];
}

/** Where a home table's bar has its stretches, in percent of the axis's years: `coverage` is the
 * runs of months a state has counts for and `axis` the months the bar starts and ends at. A run
 * that ends before the axis is left out and one that starts before it is cut there. The page's
 * HTML copy places them the same way (src/snap_panel/site/front.py `_cover`). */
export function coverRuns(coverage, axis) {
  const at = (m) => +m.slice(0, 4) * 12 + +m.slice(5, 7) - 1;
  const start = at(axis.start), span = at(axis.end) + 1 - start;
  const pct = (i) => Math.max(0, (100 * (i - start)) / span);
  return coverage.filter((r) => at(r.to) >= start)
    .map((r) => ({ whole: r.whole, left: pct(at(r.from)), width: pct(at(r.to) + 1) - pct(at(r.from)) }));
}
