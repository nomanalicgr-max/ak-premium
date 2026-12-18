/* AK Premium v12 — csv-to-json (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Phase 2 handlers: Developer ---------- */

function csvInferValue(raw) {
  if (raw === undefined || raw === null) return null;
  const v = String(raw);
  if (v === "") return null;
  const low = v.toLowerCase();
  if (low === "true") return true;
  if (low === "false") return false;
  if (low === "null" || low === "none" || low === "n/a" || low === "na") return null;
  if (/^-?(0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?$/.test(v) && v.replace(/[-.eE+]/g, "").length <= 15) {
    const n = Number(v);
    if (isFinite(n)) return n;
  }
  return v;
}
/* "user.name" -> {user: {name: value}}. A clash with a plain "user"
   field keeps the first value and drops the conflicting part. */

function csvNestObject(obj) {
  const out = {};
  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  Object.keys(obj).forEach((key) => {
    const parts = String(key).split(".").filter((p) => p !== "");
    if (parts.length < 2) { if (!has(out, key)) out[key] = obj[key]; return; }
    let cur = out;
    for (let i = 0; i < parts.length - 1; i++) {
      if (!has(cur, parts[i])) cur[parts[i]] = {};
      else if (typeof cur[parts[i]] !== "object" || cur[parts[i]] === null) return;
      cur = cur[parts[i]];
    }
    if (!has(cur, parts[parts.length - 1])) cur[parts[parts.length - 1]] = obj[key];
  });
  return out;
}
/* CSV -> JSON via PapaParse: delimiter auto-detect, multiline quoted
   fields, header transform, type inference and dotted-header nesting.
   Throws a plain message naming the row when the CSV is broken.
   Headers are read as a plain row (header: false) and transformed once
   here: PapaParse runs a preview pass for auto-detect, so a transform
   callback would run twice and a dedupe would rename headers wrongly. */

function csvToJsonAdvanced(text, opts) {
  if (!window.Papa) throw new Error("The CSV parser did not load. Check your connection and try again.");
  const o = opts || {};
  const headerStyle = o.headerStyle || "none";
  const parse = window.Papa.parse(String(text || ""), {
    header: false,
    skipEmptyLines: "greedy",
    delimiter: o.delimiter && o.delimiter !== "auto" ? o.delimiter : undefined
  });
  if ((parse.errors || []).length) {
    const first = parse.errors[0];
    throw new Error("Row " + (first.row !== undefined ? first.row + 1 : "?") + ": " + (first.message || "the CSV could not be read."));
  }
  const rawRows = parse.data || [];
  if (!rawRows.length) throw new Error("CSV needs a header row and at least one data row.");
  const seen = {};
  const has = (k) => Object.prototype.hasOwnProperty.call(seen, k);
  const fields = rawRows[0].map((h) => {
    let out = h == null ? "" : String(h);
    if (headerStyle === "trim" || headerStyle === "snake") out = out.trim();
    if (headerStyle === "snake") out = out.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
    if (headerStyle === "dedupe") {
      const base = out;
      let n = 1;
      while (has(out)) { n++; out = base + "_" + n; }
    }
    seen[out] = true;
    return out;
  });
  if (!fields.length || fields.some((f) => !String(f || "").trim())) throw new Error("The first row must be a valid header row.");
  const rows = rawRows.slice(1).map((row, idx) => {
    if (!Array.isArray(row)) throw new Error("Row " + (idx + 2) + " could not be read.");
    if (row.length > fields.length) throw new Error("Row " + (idx + 2) + " has more fields than the header. Please fix that row.");
    if (row.length < fields.length) throw new Error("Row " + (idx + 2) + " has " + row.length + " field(s) but the header has " + fields.length + ". Please fix that row.");
    const obj = {};
    fields.forEach((k, j) => { obj[k] = o.inferTypes ? csvInferValue(row[j]) : (row[j] === undefined ? null : row[j]); });
    return o.nested ? csvNestObject(obj) : obj;
  });
  return { rows, fields, delimiter: parse.meta.delimiter || "," };
}

const csvJsonBtn = $("csvJsonBtn");
if (csvJsonBtn) csvJsonBtn.addEventListener("click", async () => {
  let text = ($("csvJsonText").value || "").trim();
  const file = ($("csvJsonFile").files || [])[0];
  if (file) { try { text = await file.text(); } catch (e) { setError("csvJsonStatus", "Could not read this CSV file."); return; } }
  if (!text) { setError("csvJsonStatus", "Paste some CSV text or choose a .csv file first."); return; }
  if (!window.Papa) { const ok = await loadLibrary("papaparse", "csvJsonStatus"); if (!ok || !window.Papa) return; }
  let result;
  try {
    result = csvToJsonAdvanced(text, {
      delimiter: ($("csvJsonDelim") || {}).value || "auto",
      headerStyle: ($("csvJsonHeader") || {}).value || "none",
      inferTypes: !!($("csvJsonTypes") && $("csvJsonTypes").checked),
      nested: !!($("csvJsonNested") && $("csvJsonNested").checked)
    });
  } catch (e) { setError("csvJsonStatus", e.message); return; }
  if (!result.rows.length) { setError("csvJsonStatus", "CSV needs a header row and at least one data row."); return; }
  const json = JSON.stringify(result.rows, null, 2);
  if ($("csvJsonOutput")) $("csvJsonOutput").textContent = json;
  const delim = result.delimiter === "\t" ? "tab" : result.delimiter;
  setStatus("csvJsonStatus", "Done. " + result.rows.length + " row(s) converted (delimiter: " + delim + ").");
});

const csvJsonCopyBtn = $("csvJsonCopyBtn");
if (csvJsonCopyBtn) csvJsonCopyBtn.addEventListener("click", () => {
  const text = $("csvJsonOutput") ? $("csvJsonOutput").textContent : "";
  if (!text || text.startsWith("JSON output")) { setStatus("csvJsonStatus", "Convert CSV first, then use Copy."); return; }
  copyTextToClipboard(text, "csvJsonStatus");
});

const csvJsonDownloadBtn = $("csvJsonDownloadBtn");
if (csvJsonDownloadBtn) csvJsonDownloadBtn.addEventListener("click", () => {
  const text = $("csvJsonOutput") ? $("csvJsonOutput").textContent : "";
  if (!text || text.startsWith("JSON output")) { setStatus("csvJsonStatus", "Convert CSV first, then download."); return; }
  downloadText(text, "ak-premium-data.json", "application/json;charset=utf-8");
  setStatus("csvJsonStatus", "Done. JSON downloaded.");
});
/* One compare unit: a line, a word, or a single character. Word mode
   splits on whitespace, so spacing never shows as a change there. */
