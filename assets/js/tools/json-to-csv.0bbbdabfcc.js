/* AK Premium v12 — json-to-csv (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

const jcBtn = $("jcBtn");
if (jcBtn) jcBtn.addEventListener("click", async () => {
  const input = ($("jcInput") || {}).value || "";
  if (!input.trim()) { setError("jcStatus", "Please paste a JSON list first."); return; }
  const opts = {
    delimiter: ($("jcDelimiter") || {}).value || ",",
    bom: !!($("jcBom") || {}).checked,
    expand: !!($("jcExpand") || {}).checked,
    columns: jcPickerColumns()
  };
  let data;
  try { data = JSON.parse(input); }
  catch (e) { setError("jcStatus", "That JSON could not be read. Check for a missing comma or bracket."); return; }
  if (!Array.isArray(data)) { setError("jcStatus", "Please paste a JSON list, for example [{\"name\": \"Ali\"}]."); return; }
  if (!data.length) { setError("jcStatus", "The list is empty, so there is nothing to convert."); return; }
  /* Large lists are converted in slices so the tab stays responsive. */
  let flatRows = [];
  try {
    const SLICE = 2000;
    for (let start = 0; start < data.length; start += SLICE) {
      const end = Math.min(start + SLICE, data.length);
      for (let i = start; i < end; i++) {
        const item = data[i];
        if (item === null || typeof item !== "object" || Array.isArray(item)) throw new Error("Each item in the list must be an object with named fields.");
        flatRows = flatRows.concat(jcExpandRow(item, opts.expand));
      }
      if (data.length > SLICE) {
        setStatus("jcStatus", "Working… converted " + end + " of " + data.length + " items.");
        await new Promise((resolve) => setTimeout(resolve, 0));
      }
    }
  } catch (e) { setError("jcStatus", e.message || "That JSON could not be read."); return; }
  const table = jcAssembleTable(flatRows, opts);
  if ($("jcOutput")) $("jcOutput").textContent = jcTableToCsv(table, opts);
  setStatus("jcStatus", "Done. JSON converted to CSV (" + table.rows.length + " row(s), " + table.cols.length + " column(s)).");
});

const jcCopyBtn = $("jcCopyBtn");
if (jcCopyBtn) jcCopyBtn.addEventListener("click", () => {
  const text = ($("jcOutput") || {}).textContent || "";
  if (!text || text === "Your CSV will appear here.") { setStatus("jcStatus", "Convert the JSON first, then use Copy Result."); return; }
  copyTextToClipboard(text, "jcStatus");
});

const jcDownloadBtn = $("jcDownloadBtn");
if (jcDownloadBtn) jcDownloadBtn.addEventListener("click", () => {
  const text = ($("jcOutput") || {}).textContent || "";
  if (!text || text === "Your CSV will appear here.") { setStatus("jcStatus", "Convert the JSON first, then use Download CSV."); return; }
  downloadText(text, "ak-premium-data.csv", "text/csv;charset=utf-8");
  setStatus("jcStatus", "Done. CSV downloaded.");
});

/* ---------- v40: Developer 2 advanced upgrades ---------- */

function jcExpandRow(obj, expand) {
  const MAX_ROWS = 200000;
  const expandValue = (prefix, value) => {
    if (Array.isArray(value)) {
      if (!expand) {
        const single = {};
        single[prefix] = JSON.stringify(value);
        return [single];
      }
      if (!value.length) {
        const empty = {};
        empty[prefix] = "";
        return [empty];
      }
      let rows = [];
      for (const item of value) {
        rows = rows.concat(expandValue(prefix, item));
        if (rows.length > MAX_ROWS) throw new Error("Expanding those lists makes too many rows. Turn off list expansion or use smaller data.");
      }
      return rows;
    }
    if (value !== null && typeof value === "object") {
      let rows = [{}];
      for (const key of Object.keys(value)) {
        const full = prefix ? prefix + "." + key : key;
        const parts = expandValue(full, value[key]);
        const next = [];
        for (const row of rows) {
          for (const part of parts) {
            const merged = {};
            for (const k of Object.keys(row)) merged[k] = row[k];
            for (const k of Object.keys(part)) merged[k] = part[k];
            next.push(merged);
            if (next.length > MAX_ROWS) throw new Error("Expanding those lists makes too many rows. Turn off list expansion or use smaller data.");
          }
        }
        rows = next;
      }
      return rows;
    }
    const leaf = {};
    leaf[prefix] = value === null || value === undefined ? "" : value;
    return [leaf];
  };
  return expandValue("", obj);
}

function jcAssembleTable(flatRows, opts) {
  const o = opts || {};
  let cols = [];
  for (const row of flatRows) {
    for (const key of Object.keys(row)) if (cols.indexOf(key) === -1) cols.push(key);
  }
  let labels = cols.slice();
  if (Array.isArray(o.columns) && o.columns.length) {
    const picked = o.columns.filter((c) => c && c.include !== false && cols.indexOf(c.key) !== -1);
    if (picked.length) {
      cols = picked.map((c) => c.key);
      labels = picked.map((c) => String(c.label === undefined || c.label === "" ? c.key : c.label));
    }
  }
  const rows = flatRows.map((row) => cols.map((c) => {
    const v = row[c];
    return v === null || v === undefined ? "" : String(v);
  }));
  return { cols: labels, keys: cols, rows: rows };
}

function jcBuildTable(data, opts) {
  const o = opts || {};
  if (!Array.isArray(data)) throw new Error("Please paste a JSON list, for example [{\"name\": \"Ali\"}].");
  if (!data.length) throw new Error("The list is empty, so there is nothing to convert.");
  let flatRows = [];
  for (const item of data) {
    if (item === null || typeof item !== "object" || Array.isArray(item)) throw new Error("Each item in the list must be an object with named fields.");
    flatRows = flatRows.concat(jcExpandRow(item, !!o.expand));
  }
  return jcAssembleTable(flatRows, o);
}

function jcCsvCell(value, delim) {
  const s = String(value === null || value === undefined ? "" : value);
  const needsQuotes = s.indexOf(delim) !== -1 || s.indexOf("\"") !== -1 || s.indexOf("\n") !== -1 || s.indexOf("\r") !== -1;
  return needsQuotes ? "\"" + s.replace(/"/g, "\"\"") + "\"" : s;
}

function jcTableToCsv(table, opts) {
  const o = opts || {};
  const delim = o.delimiter || ",";
  const lines = [table.cols.map((c) => jcCsvCell(c, delim)).join(delim)];
  for (const row of table.rows) lines.push(row.map((c) => jcCsvCell(c, delim)).join(delim));
  return (o.bom ? "\ufeff" : "") + lines.join("\n");
}

function jsonToCsvAdvanced(text, opts) {
  const data = JSON.parse(text);
  return jcTableToCsv(jcBuildTable(data, opts), opts);
}

function jcPickerColumns() {
  const wrap = $("jcColumns");
  if (!wrap) return null;
  const rows = wrap.querySelectorAll("[data-jc-key]");
  if (!rows.length) return null;
  const cols = [];
  rows.forEach((row) => {
    const include = row.querySelector(".jc-col-include");
    const name = row.querySelector(".jc-col-name");
    cols.push({ key: row.getAttribute("data-jc-key"), label: name ? name.value : "", include: include ? include.checked : true });
  });
  return cols;
}

const jcColumnsBtn = $("jcColumnsBtn");
if (jcColumnsBtn) jcColumnsBtn.addEventListener("click", () => {
  const input = ($("jcInput") || {}).value || "";
  const wrap = $("jcColumns");
  if (!wrap) return;
  if (!input.trim()) { setError("jcStatus", "Please paste a JSON list first, then load its columns."); return; }
  let table;
  try {
    table = jcBuildTable(JSON.parse(input), { expand: !!($("jcExpand") || {}).checked });
  } catch (e) {
    setError("jcStatus", (e && e.message) || "That JSON could not be read. Check for a missing comma or bracket.");
    return;
  }
  wrap.textContent = "";
  for (const key of table.keys) {
    const row = document.createElement("div");
    row.className = "field-row";
    row.setAttribute("data-jc-key", key);
    const label = document.createElement("label");
    const include = document.createElement("input");
    include.type = "checkbox";
    include.className = "jc-col-include";
    include.checked = true;
    label.appendChild(include);
    label.appendChild(document.createTextNode(" " + key));
    const name = document.createElement("input");
    name.type = "text";
    name.className = "jc-col-name";
    name.value = key;
    name.setAttribute("aria-label", "Header name for " + key);
    const up = document.createElement("button");
    up.type = "button";
    up.className = "btn-secondary jc-col-up";
    up.textContent = "Up";
    up.setAttribute("aria-label", "Move " + key + " earlier");
    const down = document.createElement("button");
    down.type = "button";
    down.className = "btn-secondary jc-col-down";
    down.textContent = "Down";
    down.setAttribute("aria-label", "Move " + key + " later");
    row.appendChild(label);
    row.appendChild(name);
    row.appendChild(up);
    row.appendChild(down);
    wrap.appendChild(row);
  }
  setStatus("jcStatus", "Done. " + table.keys.length + " column(s) loaded. Untick to drop one, edit the name to rename it, or use Up and Down to reorder, then press Convert to CSV.");
});

const jcColumnsWrap = $("jcColumns");
if (jcColumnsWrap) jcColumnsWrap.addEventListener("click", (event) => {
  const btn = event.target.closest ? event.target.closest("button") : null;
  if (!btn) return;
  const row = btn.closest("[data-jc-key]");
  if (!row) return;
  if (btn.classList.contains("jc-col-up") && row.previousElementSibling) jcColumnsWrap.insertBefore(row, row.previousElementSibling);
  if (btn.classList.contains("jc-col-down") && row.nextElementSibling) jcColumnsWrap.insertBefore(row.nextElementSibling, row);
});
