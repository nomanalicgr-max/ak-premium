/* AK Premium v12 — yaml-to-json (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

function yamlParseError(e, text) {
  const mark = e && e.mark;
  if (!mark || typeof mark.line !== "number") return e;
  const lines = String(text || "").split("\n");
  const lineNo = mark.line + 1, colNo = mark.column + 1;
  const bad = lines[mark.line] || "";
  const reason = e.reason || e.message || "YAML error";
  return new Error("Line " + lineNo + ", column " + colNo + ": " + reason + (bad ? "\n" + bad : ""));
}

function parseYamlDocuments(text) {
  if (typeof window.jsyaml === "undefined") throw new Error("The YAML library did not load.");
  let docs;
  try { docs = window.jsyaml.loadAll(text); }
  catch (e) { throw yamlParseError(e, text); }
  if (!docs || docs.length === 0) throw new Error("No YAML document found. Paste some YAML first.");
  const clean = docs.map((d) => (d === undefined ? null : d));
  return clean.length === 1 ? clean[0] : clean;
}

const yjBtn = $("yjBtn");
if (yjBtn) yjBtn.addEventListener("click", () => {
  const input = ($("yjInput") || {}).value || "";
  if (!input.trim()) { setError("yjStatus", "Please paste some YAML first."); return; }
  if (!needLibrary(typeof window.jsyaml !== "undefined", "js-yaml", "yjStatus")) return;
  let out;
  try { out = JSON.stringify(parseYamlDocuments(input), null, 2); }
  catch (e) { setError("yjStatus", e.message || "That YAML could not be read."); return; }
  if ($("yjOutput")) $("yjOutput").textContent = out;
  setStatus("yjStatus", "Done. YAML converted to JSON.");
});

const yjCopyBtn = $("yjCopyBtn");
if (yjCopyBtn) yjCopyBtn.addEventListener("click", () => {
  const text = ($("yjOutput") || {}).textContent || "";
  if (!text || text === "Your JSON will appear here.") { setStatus("yjStatus", "Convert the YAML first, then use Copy Result."); return; }
  copyTextToClipboard(text, "yjStatus");
});

const yjValidateBtn = $("yjValidateBtn");
if (yjValidateBtn) yjValidateBtn.addEventListener("click", async () => {
  const text = ($("yjOutput") || {}).textContent || "";
  const schemaText = ($("yjSchema") || {}).value || "";
  if (!text.trim() || text === "Your JSON will appear here.") { setError("yjStatus", "Convert the YAML first, then check it against a schema."); return; }
  if (!schemaText.trim()) { setError("yjStatus", "Paste a JSON Schema in the schema box first."); return; }
  if (!window.ajv2020) { const ok = await loadLibrary("ajv2020", "yjStatus"); if (!ok) return; }
  try {
    const data = JSON.parse(text);
    const schema = JSON.parse(schemaText);
    const ajv = new window.ajv2020({ allErrors: true, strict: false });
    const validate = ajv.compile(schema);
    if (validate(data)) {
      $("yjValidateOut").textContent = "Valid against the schema.";
      setStatus("yjStatus", "Done. The JSON matches the schema (JSON Schema 2020-12).");
    } else {
      const errs = (validate.errors || []).map((er) => (er.instancePath || "(root)") + " " + er.message).join("\n");
      $("yjValidateOut").textContent = "Not valid against the schema:\n" + errs;
      setStatus("yjStatus", "Done. " + (validate.errors || []).length + " problem(s) found, see the validation box.");
    }
  } catch (e) { setError("yjStatus", "Could not validate: " + e.message); }
});
