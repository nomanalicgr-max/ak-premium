/* AK Premium v12 — json-to-yaml (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

function dumpYamlDocuments(text, opts) {
  if (typeof window.jsyaml === "undefined") throw new Error("The YAML library did not load.");
  const data = JSON.parse(text);
  const o = opts || {};
  const dumpOpts = { indent: o.indent === 4 ? 4 : 2 };
  if (o.sortKeys) dumpOpts.sortKeys = true;
  if (o.quotes === "single") { dumpOpts.quotingType = "'"; dumpOpts.forceQuotes = true; }
  else if (o.quotes === "double") { dumpOpts.quotingType = '"'; dumpOpts.forceQuotes = true; }
  if (o.multiDoc && Array.isArray(data)) {
    return data.map((item) => window.jsyaml.dump(item, dumpOpts).replace(/\n$/, "")).join("\n---\n") + "\n";
  }
  return window.jsyaml.dump(data, dumpOpts);
}

const jyBtn = $("jyBtn");
if (jyBtn) jyBtn.addEventListener("click", () => {
  const input = ($("jyInput") || {}).value || "";
  if (!input.trim()) { setError("jyStatus", "Please paste some JSON first."); return; }
  if (!needLibrary(typeof window.jsyaml !== "undefined", "js-yaml", "jyStatus")) return;
  let out;
  try {
    out = dumpYamlDocuments(input, {
      indent: parseInt(($("jyIndent") || {}).value || "2", 10),
      quotes: ($("jyQuotes") || {}).value || "auto",
      sortKeys: !!($("jySortKeys") && $("jySortKeys").checked),
      multiDoc: !!($("jyMultiDoc") && $("jyMultiDoc").checked)
    });
  } catch (e) { setError("jyStatus", "That JSON could not be read. Check for a missing comma or bracket."); return; }
  if ($("jyOutput")) $("jyOutput").textContent = out;
  setStatus("jyStatus", "Done. JSON converted to YAML.");
});

const jyCopyBtn = $("jyCopyBtn");
if (jyCopyBtn) jyCopyBtn.addEventListener("click", () => {
  const text = ($("jyOutput") || {}).textContent || "";
  if (!text || text === "Your YAML will appear here.") { setStatus("jyStatus", "Convert the JSON first, then use Copy Result."); return; }
  copyTextToClipboard(text, "jyStatus");
});
/* YAML -> JSON. loadAll reads every document: one document returns the
   value itself (as before), several return a JSON list. Errors are
   enriched with the line, column and the offending line from the YAML. */
