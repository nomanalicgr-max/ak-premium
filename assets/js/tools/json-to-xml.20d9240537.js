/* AK Premium v12 — json-to-xml (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

const jxBtn = $("jxBtn");
if (jxBtn) jxBtn.addEventListener("click", () => {
  const input = ($("jxInput") || {}).value || "";
  if (!input.trim()) { setError("jxStatus", "Please paste some JSON first."); return; }
  let out;
  try {
    out = jsonToXmlAdvanced(input, {
      root: ($("jxRoot") || {}).value || "root",
      indent: ($("jxIndent") || {}).value || "2",
      declaration: !!($("jxDecl") || {}).checked,
      encoding: ($("jxEncoding") || {}).value || "UTF-8",
      namespace: ($("jxNs") || {}).value || ""
    });
  } catch (e) {
    if (e && e.message && e.message.indexOf("attribute") !== -1) setError("jxStatus", e.message);
    else setError("jxStatus", "That JSON could not be read. Check for a missing comma or bracket.");
    return;
  }
  if ($("jxOutput")) $("jxOutput").textContent = out;
  setStatus("jxStatus", "Done. JSON converted to XML.");
});

const jxCopyBtn = $("jxCopyBtn");
if (jxCopyBtn) jxCopyBtn.addEventListener("click", () => {
  const text = ($("jxOutput") || {}).textContent || "";
  if (!text || text === "Your XML will appear here.") { setStatus("jxStatus", "Convert the JSON first, then use Copy Result."); return; }
  copyTextToClipboard(text, "jxStatus");
});

/* ---------- v40: Developer 2 advanced upgrades ---------- */

function xmlCdataSection(text) {
  /* CDATA content cannot contain the closing marker, so split it the
     standard way across two sections. */
  return "<![CDATA[" + String(text).split("]]>").join("]]]]><![CDATA[>") + "]]>";
}

function xmlElementFromJson(value, tag, opts, depth) {
  const indent = (opts && opts.indent) || "";
  const pretty = indent !== "";
  const pad = indent.repeat(depth);
  const padIn = indent.repeat(depth + 1);
  const nl = pretty ? "\n" : "";
  if (value === null || value === undefined) return pad + "<" + tag + " />";
  if (Array.isArray(value)) {
    return value.map((item) => xmlElementFromJson(item, "item", opts, depth)).join(nl);
  }
  if (typeof value === "object") {
    let attrs = "";
    let text = null;
    let cdata = null;
    const children = [];
    for (const key of Object.keys(value)) {
      const v = value[key];
      if (key.charAt(0) === "@") {
        if (v !== null && typeof v === "object") throw new Error("The attribute " + key + " must be a simple value, not a list or object.");
        /* Attribute names may hold a namespace colon (xmlns:ex), so the
           colon survives here even though element names drop it. */
        let attrName = key.slice(1).replace(/[^a-zA-Z0-9_.:-]/g, "_");
        if (!/^[a-zA-Z_]/.test(attrName)) attrName = "field_" + attrName;
        attrs += " " + attrName + "=\"" + escapeXml(v === null || v === undefined ? "" : String(v)) + "\"";
      } else if (key === "#cdata") {
        cdata = String(v === null || v === undefined ? "" : v);
      } else if (key === "#text") {
        text = String(v === null || v === undefined ? "" : v);
      } else if (Array.isArray(v)) {
        for (const item of v) children.push(xmlElementFromJson(item, "item", opts, depth + 1));
      } else {
        children.push(xmlElementFromJson(v, xmlTagName(key), opts, depth + 1));
      }
    }
    const open = "<" + tag + attrs;
    if (!children.length && text === null && cdata === null) return pad + open + " />";
    if (!children.length && cdata === null) return pad + open + ">" + escapeXml(text) + "</" + tag + ">";
    if (!children.length && text === null) return pad + open + ">" + xmlCdataSection(cdata) + "</" + tag + ">";
    const parts = [];
    if (text !== null && text !== "") parts.push(padIn + escapeXml(text));
    if (cdata !== null) parts.push(padIn + xmlCdataSection(cdata));
    for (const child of children) parts.push(child);
    return pad + open + ">" + nl + parts.join(nl) + nl + pad + "</" + tag + ">";
  }
  return pad + "<" + tag + ">" + escapeXml(String(value)) + "</" + tag + ">";
}

function jsonToXmlAdvanced(text, opts) {
  const o = opts || {};
  const data = JSON.parse(text);
  const rootTag = xmlTagName(String(o.root || "root").trim() || "root");
  const indent = o.indent === "tab" ? "\t" : o.indent === "4" ? "    " : o.indent === "none" ? "" : "  ";
  const inner = { indent: indent };
  let nsAttr = "";
  const ns = String(o.namespace || "").trim();
  if (ns) {
    const eq = ns.indexOf("=");
    if (eq > 0) nsAttr = " xmlns:" + xmlTagName(ns.slice(0, eq).trim()) + "=\"" + escapeXml(ns.slice(eq + 1).trim()) + "\"";
    else nsAttr = " xmlns=\"" + escapeXml(ns) + "\"";
  }
  let body;
  if (Array.isArray(data)) {
    if (!data.length) body = "<" + rootTag + nsAttr + " />";
    else {
      const nl = indent ? "\n" : "";
      const items = data.map((item) => xmlElementFromJson(item, "item", inner, 1)).join(nl);
      body = "<" + rootTag + nsAttr + ">" + nl + items + nl + "</" + rootTag + ">";
    }
  } else if (data !== null && typeof data === "object") {
    const copy = {};
    for (const key of Object.keys(data)) copy[key] = data[key];
    if (nsAttr) {
      const nsKey = "@" + nsAttr.trim().split("=")[0];
      if (copy[nsKey] === undefined) copy[nsKey] = nsAttr.split("\"")[1];
    }
    body = xmlElementFromJson(copy, rootTag, inner, 0);
  } else if (data === null || data === undefined) {
    body = "<" + rootTag + nsAttr + " />";
  } else {
    body = "<" + rootTag + nsAttr + ">" + escapeXml(String(data)) + "</" + rootTag + ">";
  }
  if (o.declaration) {
    const enc = o.encoding === "UTF-16" ? "UTF-16" : "UTF-8";
    return "<?xml version=\"1.0\" encoding=\"" + enc + "\"?>\n" + body;
  }
  return body;
}
