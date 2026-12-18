/* AK Premium v12 — url-encode-decode (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

const urlEncodeBtn = $("urlEncodeBtn");
if (urlEncodeBtn) urlEncodeBtn.addEventListener("click", () => {
  const input = ($("urlInput") || {}).value || "";
  if (!input.trim()) { setError("urlStatus", "Please type or paste some text first."); return; }
  const mode = ($("urlMode") || {}).value || "value";
  let out;
  try { out = mode === "form" ? formEncodeText(input) : urlEncodeText(input, mode); } catch (e) { setError("urlStatus", "That text could not be encoded."); return; }
  if ($("urlOutput")) $("urlOutput").textContent = out;
  setStatus("urlStatus", "Done. Text encoded.");
});

const urlDecodeBtn = $("urlDecodeBtn");
if (urlDecodeBtn) urlDecodeBtn.addEventListener("click", () => {
  const input = ($("urlInput") || {}).value || "";
  if (!input.trim()) { setError("urlStatus", "Please type or paste some text first."); return; }
  const mode = ($("urlMode") || {}).value || "value";
  let out;
  try { out = mode === "form" ? formDecodeText(input) : urlDecodeText(input); } catch (e) { setError("urlStatus", "That text could not be decoded. Check for a stray % sign or a bad code."); return; }
  if ($("urlOutput")) $("urlOutput").textContent = out;
  setStatus("urlStatus", "Done. Text decoded.");
});

const urlCopyBtn = $("urlCopyBtn");
if (urlCopyBtn) urlCopyBtn.addEventListener("click", () => {
  const text = ($("urlOutput") || {}).textContent || "";
  if (!text || text === "Your result will appear here.") { setStatus("urlStatus", "Encode or decode first, then use Copy Result."); return; }
  copyTextToClipboard(text, "urlStatus");
});

/* ---------- v40: Developer 2 advanced upgrades ---------- */

function formEncodeText(text) {
  const bytes = new TextEncoder().encode(String(text));
  let out = "";
  for (const b of bytes) {
    const ch = String.fromCharCode(b);
    if (/[A-Za-z0-9*\-._]/.test(ch)) out += ch;
    else if (b === 0x20) out += "+";
    else out += "%" + b.toString(16).toUpperCase().padStart(2, "0");
  }
  return out;
}

function formDecodeText(text) {
  return decodeURIComponent(String(text).replace(/\+/g, " "));
}

function parseQueryString(text) {
  let rest = String(text || "").trim();
  const hashAt = rest.indexOf("#");
  if (hashAt !== -1) rest = rest.slice(0, hashAt);
  let base = "";
  let query = rest;
  const qAt = rest.indexOf("?");
  if (qAt !== -1) {
    base = rest.slice(0, qAt);
    query = rest.slice(qAt + 1);
  } else if (/^[a-z][a-z0-9+.-]*:\/\//i.test(rest) || /^www\./i.test(rest)) {
    base = rest;
    query = "";
  }
  const rows = [];
  if (query) {
    for (const pair of query.split("&")) {
      if (pair === "") continue;
      const eq = pair.indexOf("=");
      const rawKey = eq === -1 ? pair : pair.slice(0, eq);
      const rawVal = eq === -1 ? "" : pair.slice(eq + 1);
      let key = rawKey;
      let val = rawVal;
      try { key = formDecodeText(rawKey); } catch (e) { key = rawKey; }
      try { val = formDecodeText(rawVal); } catch (e) { val = rawVal; }
      rows.push([key, val]);
    }
  }
  return { base: base, rows: rows };
}

function buildQueryString(base, rows) {
  const pairs = [];
  for (const row of rows || []) {
    const key = String(row[0] === null || row[0] === undefined ? "" : row[0]);
    const val = String(row[1] === null || row[1] === undefined ? "" : row[1]);
    if (key === "" && val === "") continue;
    pairs.push(formEncodeText(key) + "=" + formEncodeText(val));
  }
  const query = pairs.join("&");
  const cleanBase = String(base || "").trim();
  if (!cleanBase) return query;
  if (!query) return cleanBase;
  if (/[?&]$/.test(cleanBase)) return cleanBase + query;
  return cleanBase + (cleanBase.indexOf("?") === -1 ? "?" : "&") + query;
}

function punycodeInfo(text) {
  const input = String(text || "").trim();
  if (!input) throw new Error("Type or paste a domain or URL first.");
  const candidate = /^[a-z][a-z0-9+.-]*:\/\//i.test(input) ? input : "https://" + input;
  let url;
  try { url = new URL(candidate); }
  catch (e) { throw new Error("That does not look like a domain or URL. Try something like example.com or a full web address."); }
  if (!url.hostname) throw new Error("That address has no domain name in it.");
  return { host: url.hostname, url: url.href, isPunycode: url.hostname.indexOf("xn--") !== -1 };
}

function urlQsAddRow(key, val) {
  const wrap = $("urlQsRows");
  if (!wrap) return;
  const row = document.createElement("div");
  row.className = "field-row url-qs-row";
  const keyInput = document.createElement("input");
  keyInput.type = "text";
  keyInput.className = "url-qs-key";
  keyInput.placeholder = "Name, for example q";
  keyInput.setAttribute("aria-label", "Query name");
  keyInput.value = key || "";
  const valInput = document.createElement("input");
  valInput.type = "text";
  valInput.className = "url-qs-val";
  valInput.placeholder = "Value, for example data analyst";
  valInput.setAttribute("aria-label", "Query value");
  valInput.value = val || "";
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "btn-secondary url-qs-remove";
  remove.textContent = "Remove";
  row.appendChild(keyInput);
  row.appendChild(valInput);
  row.appendChild(remove);
  wrap.appendChild(row);
}

function urlQsReadRows() {
  const wrap = $("urlQsRows");
  if (!wrap) return [];
  const rows = [];
  wrap.querySelectorAll(".url-qs-row").forEach((row) => {
    const key = row.querySelector(".url-qs-key");
    const val = row.querySelector(".url-qs-val");
    rows.push([key ? key.value : "", val ? val.value : ""]);
  });
  return rows;
}

const urlQsAddBtn = $("urlQsAddBtn");
if (urlQsAddBtn) urlQsAddBtn.addEventListener("click", () => { urlQsAddRow("", ""); });

const urlQsRowsWrap = $("urlQsRows");
if (urlQsRowsWrap) urlQsRowsWrap.addEventListener("click", (event) => {
  const btn = event.target.closest ? event.target.closest(".url-qs-remove") : null;
  if (!btn) return;
  const row = btn.closest(".url-qs-row");
  if (row) row.remove();
});

const urlQsParseBtn = $("urlQsParseBtn");
if (urlQsParseBtn) urlQsParseBtn.addEventListener("click", () => {
  const input = ($("urlInput") || {}).value || "";
  if (!input.trim()) { setError("urlStatus", "Paste a URL or query string in the top box first, then press Parse Into Rows."); return; }
  const parsed = parseQueryString(input);
  if ($("urlQsBase")) $("urlQsBase").value = parsed.base;
  const wrap = $("urlQsRows");
  if (wrap) {
    wrap.textContent = "";
    if (parsed.rows.length) parsed.rows.forEach((row) => urlQsAddRow(row[0], row[1]));
    else urlQsAddRow("", "");
  }
  setStatus("urlStatus", "Done. Found " + parsed.rows.length + " name and value pair(s). Edit the rows, then press Build URL.");
});

const urlQsBuildBtn = $("urlQsBuildBtn");
if (urlQsBuildBtn) urlQsBuildBtn.addEventListener("click", () => {
  const base = ($("urlQsBase") || {}).value || "";
  const built = buildQueryString(base, urlQsReadRows());
  if (!built) { setError("urlStatus", "Add at least one name and value pair, or a base address, first."); return; }
  if ($("urlQsOutput")) $("urlQsOutput").textContent = built;
  setStatus("urlStatus", "Done. URL built from the rows.");
});

const urlQsCopyBtn = $("urlQsCopyBtn");
if (urlQsCopyBtn) urlQsCopyBtn.addEventListener("click", () => {
  const text = ($("urlQsOutput") || {}).textContent || "";
  if (!text || text === "Your built URL will appear here.") { setStatus("urlStatus", "Build a URL first, then use Copy Built URL."); return; }
  copyTextToClipboard(text, "urlStatus");
});

const urlDomainBtn = $("urlDomainBtn");
if (urlDomainBtn) urlDomainBtn.addEventListener("click", () => {
  const input = ($("urlDomain") || {}).value || "";
  let info;
  try { info = punycodeInfo(input); }
  catch (e) { setError("urlStatus", e.message || "That domain could not be read."); return; }
  const lines = ["Domain (ASCII / Punycode): " + info.host, "Full address: " + info.url];
  if (!info.isPunycode) lines.push("This domain is already plain ASCII, so no Punycode form is needed.");
  if ($("urlDomainOut")) $("urlDomainOut").textContent = lines.join("\n");
  setStatus("urlStatus", "Done. Punycode form shown below.");
});
