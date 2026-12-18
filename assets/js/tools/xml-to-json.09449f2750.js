/* AK Premium v12 — xml-to-json (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

const xjBtn = $("xjBtn");
if (xjBtn) xjBtn.addEventListener("click", () => {
  const input = ($("xjInput") || {}).value || "";
  if (!input.trim()) { setError("xjStatus", "Please paste some XML first."); return; }
  let out;
  try {
    out = xmlToJsonAdvanced(input, {
      attrPrefix: ($("xjAttrPrefix") || {}).value === undefined ? "@" : $("xjAttrPrefix").value,
      textKey: (($("xjTextKey") || {}).value || "").trim() || "#text",
      forceArrays: !!($("xjForceArrays") || {}).checked,
      keepComments: !!($("xjKeepComments") || {}).checked,
      stripNs: !!($("xjStripNs") || {}).checked
    });
  } catch (e) { setError("xjStatus", e.message || "That XML could not be read."); return; }
  if ($("xjOutput")) $("xjOutput").textContent = out;
  setStatus("xjStatus", "Done. XML converted to JSON.");
});

const xjCopyBtn = $("xjCopyBtn");
if (xjCopyBtn) xjCopyBtn.addEventListener("click", () => {
  const text = ($("xjOutput") || {}).textContent || "";
  if (!text || text === "Your JSON will appear here.") { setStatus("xjStatus", "Convert the XML first, then use Copy Result."); return; }
  copyTextToClipboard(text, "xjStatus");
});

/* ---------- v40: Developer 2 advanced upgrades ---------- */

function xmlNodeToJsonAdvanced(node, opts) {
  const attrPrefix = opts.attrPrefix === undefined ? "@" : opts.attrPrefix;
  const textKey = opts.textKey || "#text";
  const nameOf = (n) => {
    const raw = n.tagName || n.nodeName || "";
    if (!opts.stripNs) return raw;
    return n.localName || raw.split(":").pop();
  };
  const out = {};
  const merge = (key, value) => {
    if (opts.forceArrays) {
      if (!Array.isArray(out[key])) out[key] = out[key] === undefined ? [] : [out[key]];
      out[key].push(value);
    } else if (out[key] === undefined) out[key] = value;
    else if (Array.isArray(out[key])) out[key].push(value);
    else out[key] = [out[key], value];
  };
  const attrs = node.attributes || [];
  for (let i = 0; i < attrs.length; i++) {
    const attr = attrs[i];
    if (opts.stripNs && (attr.name === "xmlns" || attr.name.indexOf("xmlns:") === 0)) continue;
    const attrName = opts.stripNs ? (attr.localName || attr.name.split(":").pop()) : attr.name;
    out[attrPrefix + attrName] = attr.value;
  }
  const textParts = [];
  for (let i = 0; i < node.childNodes.length; i++) {
    const child = node.childNodes[i];
    if (child.nodeType === 1) merge(nameOf(child), xmlNodeToJsonAdvanced(child, opts));
    else if (child.nodeType === 3 || child.nodeType === 4) textParts.push(child.nodeValue);
    else if (child.nodeType === 8 && opts.keepComments) merge("#comment", String(child.nodeValue || "").trim());
    else if (child.nodeType === 7 && opts.keepComments) merge("?" + child.target, String(child.data || "").trim());
  }
  const text = textParts.join("").trim();
  if (Object.keys(out).length === 0) return text;
  if (text) out[textKey] = text;
  return out;
}

function xmlToJsonAdvanced(text, opts) {
  const doc = new DOMParser().parseFromString(text, "text/xml");
  const err = doc.querySelector("parsererror");
  if (err) throw new Error("That XML could not be read. Check that every tag is closed and there is one top tag.");
  const root = doc.documentElement;
  const o = opts || {};
  const rootName = o.stripNs ? (root.localName || root.tagName.split(":").pop()) : root.tagName;
  const result = {};
  result[rootName] = xmlNodeToJsonAdvanced(root, o);
  return JSON.stringify(result, null, 2);
}
