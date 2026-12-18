/* AK Premium v12 — text-diff-checker (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Phase 2 handlers: Developer ---------- */

function diffTokenize(text, granularity) {
  const s = String(text || "");
  if (s === "") return [];
  if (granularity === "chars") return s.split("");
  if (granularity === "words") return s.split(/\s+/).filter(Boolean);
  return s.split("\n");
}
/* Normalise one unit for comparison. The unit count never changes, so
   each normalised unit maps back to the original unit at the same spot:
   whitespace collapses inside a line, a whitespace character becomes one
   space, and lower-casing only applies when it keeps the length. */

function diffNormalizeUnit(u, opts, granularity) {
  let v = u;
  if (opts.ignoreWs) {
    if (granularity === "chars") v = /\s/.test(v) ? " " : v;
    else v = v.replace(/\s+/g, " ").trim();
  }
  if (opts.ignoreCase) {
    const low = v.toLowerCase();
    if (low.length === v.length) v = low;
  }
  return v;
}
/* Real sequence diff via diff-match-patch. Compares normalised units so
   the ignore toggles work, but returns the ORIGINAL units, so the view
   shows the text as typed. Ops: [-1 removed, 0 same, 1 added]. */

function computeTextDiff(a, b, opts) {
  if (!window.diff_match_patch) throw new Error("The diff library did not load. Check your connection and try again.");
  const o = opts || {};
  const granularity = o.granularity || "lines";
  const dmp = new window.diff_match_patch();
  const ops = [];
  let added = 0, removed = 0, unchanged = 0;
  if (granularity === "chars") {
    const unitsA = diffTokenize(a, "chars"), unitsB = diffTokenize(b, "chars");
    const normA = unitsA.map((u) => diffNormalizeUnit(u, o, "chars")).join("");
    const normB = unitsB.map((u) => diffNormalizeUnit(u, o, "chars")).join("");
    const diffs = dmp.diff_main(normA, normB, false);
    dmp.diff_cleanupSemantic(diffs);
    let i = 0, j = 0;
    diffs.forEach((d) => {
      for (let k = 0; k < d[1].length; k++) {
        if (d[0] === 0) { ops.push([0, unitsA[i]]); i++; j++; unchanged++; }
        else if (d[0] === -1) { ops.push([-1, unitsA[i]]); i++; removed++; }
        else { ops.push([1, unitsB[j]]); j++; added++; }
      }
    });
  } else {
    const unitsA = diffTokenize(a, granularity), unitsB = diffTokenize(b, granularity);
    const normA = unitsA.map((u) => diffNormalizeUnit(u, o, granularity));
    const normB = unitsB.map((u) => diffNormalizeUnit(u, o, granularity));
    const c = dmp.diff_linesToChars_(normA.join("\n"), normB.join("\n"));
    const diffs = dmp.diff_main(c.chars1, c.chars2, false);
    dmp.diff_cleanupSemantic(diffs);
    dmp.diff_charsToLines_(diffs, c.lineArray);
    let i = 0, j = 0;
    diffs.forEach((d) => {
      const parts = d[1].split("\n");
      if (parts.length && parts[parts.length - 1] === "") parts.pop();
      parts.forEach(() => {
        if (d[0] === 0) { ops.push([0, unitsA[i]]); i++; j++; unchanged++; }
        else if (d[0] === -1) { ops.push([-1, unitsA[i]]); i++; removed++; }
        else { ops.push([1, unitsB[j]]); j++; added++; }
      });
    });
  }
  return { ops, added, removed, unchanged, identical: added === 0 && removed === 0, granularity };
}
/* Highlighted HTML for the on-page view. Lines render one per row (with
   + / - markers); words and characters flow as marked-up text. */

function diffRenderHtml(result, view) {
  const ops = result.ops;
  if (result.identical) return "<p>No differences found.</p>";
  if (result.granularity === "lines") {
    if (view === "side") {
      const rows = [];
      let i = 0;
      while (i < ops.length) {
        if (ops[i][0] === 0) { rows.push([ops[i][1], false, ops[i][1], false]); i++; continue; }
        const del = [], add = [];
        while (i < ops.length && ops[i][0] === -1) { del.push(ops[i][1]); i++; }
        while (i < ops.length && ops[i][0] === 1) { add.push(ops[i][1]); i++; }
        const n = Math.max(del.length, add.length);
        for (let k = 0; k < n; k++) rows.push([k < del.length ? del[k] : "", k < del.length, k < add.length ? add[k] : "", k < add.length]);
      }
      return rows.map((r) =>
        '<div style="display:grid;grid-template-columns:1fr 1fr">' +
        '<div style="padding:2px 6px;white-space:pre-wrap;word-break:break-word' + (r[1] ? ';background:#fee2e2;text-decoration:line-through' : '') + '">' + escapeHtml(r[0]) + '</div>' +
        '<div style="padding:2px 6px;white-space:pre-wrap;word-break:break-word' + (r[3] ? ';background:#dcfce7' : '') + '">' + escapeHtml(r[2]) + '</div>' +
        '</div>').join("");
    }
    return ops.map((o) => {
      const t = escapeHtml(o[1]);
      if (o[0] === 1) return '<div style="background:#dcfce7">+ ' + t + '</div>';
      if (o[0] === -1) return '<div style="background:#fee2e2;text-decoration:line-through">- ' + t + '</div>';
      return '<div>  ' + t + '</div>';
    }).join("");
  }
  const sep = result.granularity === "words" ? " " : "";
  const flow = (keep) => {
    let html = "";
    ops.forEach((o) => {
      if (keep === "left" && o[0] === 1) return;
      if (keep === "right" && o[0] === -1) return;
      const t = escapeHtml(o[1]) + sep;
      if (o[0] === 1) html += '<ins style="background:#dcfce7;text-decoration:none">' + t + '</ins>';
      else if (o[0] === -1) html += '<del style="background:#fee2e2">' + t + '</del>';
      else html += t;
    });
    return html;
  };
  if (view === "side") {
    return '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">' +
      '<div style="white-space:pre-wrap;word-break:break-word">' + flow("left") + '</div>' +
      '<div style="white-space:pre-wrap;word-break:break-word">' + flow("right") + '</div></div>';
  }
  return '<div style="white-space:pre-wrap;word-break:break-word">' + flow("both") + '</div>';
}
/* Plain-text export: unified +/- lines, or inline [+added+] / [-removed-]
   markers for word and character mode. */

function diffToPlainText(result) {
  const ops = result.ops;
  if (result.granularity === "lines") {
    return ops.map((o) => (o[0] === 1 ? "+ " : o[0] === -1 ? "- " : "  ") + o[1]).join("\n");
  }
  const sep = result.granularity === "words" ? " " : "";
  let out = "";
  ops.forEach((o) => {
    if (o[0] === 1) out += "[+" + o[1] + "+]" + sep;
    else if (o[0] === -1) out += "[-" + o[1] + "-]" + sep;
    else out += o[1] + sep;
  });
  return out;
}
/* Standalone HTML file with the same highlighted diff, so it can be
   shared or printed without this site. */

function diffToHtmlDoc(result) {
  const body = diffRenderHtml(result, "unified");
  return "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<title>Text diff</title>\n<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;line-height:1.6}ins{background:#dcfce7;text-decoration:none}del{background:#fee2e2}</style>\n</head>\n<body>\n<h1>Text diff</h1>\n<p>" + result.added + " added, " + result.removed + " removed, " + result.unchanged + " unchanged.</p>\n" + body + "\n</body>\n</html>\n";
}

function diffCurrentOptions() {
  return {
    granularity: ($("diffGranularity") || {}).value || "lines",
    ignoreWs: !!($("diffIgnoreWs") && $("diffIgnoreWs").checked),
    ignoreCase: !!($("diffIgnoreCase") && $("diffIgnoreCase").checked)
  };
}

async function diffRunCurrent() {
  const a = ($("diffOriginal") || {}).value || "", b = ($("diffChanged") || {}).value || "";
  if (!a && !b) { setError("diffStatus", "Paste some text in both boxes first."); return null; }
  if (!window.diff_match_patch) { const ok = await loadLibrary("diff-match-patch", "diffStatus"); if (!ok || !window.diff_match_patch) return null; }
  try { return computeTextDiff(a, b, diffCurrentOptions()); }
  catch (e) { setError("diffStatus", e.message); return null; }
}

const diffBtn = $("diffBtn");
if (diffBtn) diffBtn.addEventListener("click", async () => {
  const result = await diffRunCurrent();
  if (!result) return;
  const view = ($("diffView") || {}).value || "unified";
  const out = $("diffOutput");
  if (out) out.innerHTML = diffRenderHtml(result, view);
  setStatus("diffStatus", result.identical ? "Done. No differences found." : "Done. " + result.added + " added, " + result.removed + " removed, " + result.unchanged + " unchanged.");
});

const diffTxtBtn = $("diffTxtBtn");
if (diffTxtBtn) diffTxtBtn.addEventListener("click", async () => {
  const result = await diffRunCurrent();
  if (!result) return;
  downloadText(diffToPlainText(result) + "\n", "ak-premium-diff.txt", "text/plain;charset=utf-8");
  setStatus("diffStatus", "Done. Diff downloaded as text.");
});

const diffHtmlBtn = $("diffHtmlBtn");
if (diffHtmlBtn) diffHtmlBtn.addEventListener("click", async () => {
  const result = await diffRunCurrent();
  if (!result) return;
  downloadText(diffToHtmlDoc(result), "ak-premium-diff.html", "text/html;charset=utf-8");
  setStatus("diffStatus", "Done. Diff downloaded as HTML.");
});
