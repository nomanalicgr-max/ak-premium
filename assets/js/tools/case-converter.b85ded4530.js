/* AK Premium v12 — case-converter (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Phase 2 handlers: Developer ---------- */

function splitCaseWords(text) {
  const parts = String(text || "").split(/[^A-Za-z0-9]+/).filter(Boolean);
  const words = [];
  parts.forEach((p) => {
    p.replace(/([A-Z]+)([A-Z][a-z])/g, "$1 $2").replace(/([a-z0-9])([A-Z])/g, "$1 $2").split(" ").forEach((w) => { if (w) words.push(w); });
  });
  return words;
}
/* A word typed in ALL CAPS counts as a known short form only when it is
   on the list (NASA, VAT, FBR, KPI and similar). Anything else in capitals
   is cased normally, so a shouty heading still becomes a proper title. */

function isAcronymWord(w) {
  const known = " NASA IBM FBI CIA HTML CSS URL API PDF JSON XML SQL VAT NTN CNIC NADRA FBR GPS USB CPU GPU HTTP HTTPS WWW UK US USA EU UN BBC CNN KPI MIS SKU POS ERP CRM HR IT CEO CFO ATM SIM PIN OTP SMS TV DVD LED FAQ DIY ASAP VIP GST PKR USD GBP AED FY ";
  const letters = String(w).replace(/[^A-Za-z]/g, "");
  if (letters.length < 2 || letters.length > 5) return false;
  if (letters !== letters.toUpperCase()) return false;
  return known.indexOf(" " + letters + " ") !== -1;
}
/* Smart Title Case: small words (and, of, the) stay lower case unless
   first or last; short ALL-CAPS words keep their capitals. */

function toSmartTitleCase(text) {
  const small = " a an the and but or nor for so yet at by in of on to up via per as with from ";
  const words = String(text || "").split(/(\s+)/);
  let wi = -1;
  const total = words.filter((w) => /\S/.test(w)).length;
  return words.map((w) => {
    if (!/\S/.test(w)) return w;
    wi++;
    if (isAcronymWord(w)) return w;
    const low = w.toLowerCase();
    if (small.indexOf(" " + low.replace(/[^a-z]/g, "") + " ") !== -1 && wi !== 0 && wi !== total - 1) return low;
    return low.charAt(0).toUpperCase() + low.slice(1);
  }).join("");
}
/* Sentence case that keeps short ALL-CAPS words (NASA) as typed and only
   capitalises the first word of each sentence. */

function toSmartSentenceCase(text) {
  const s = String(text || "");
  let out = "", atStart = true;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (/[A-Za-z]/.test(ch)) {
      let j = i;
      while (j < s.length && /[A-Za-z]/.test(s[j])) j++;
      const word = s.slice(i, j);
      if (isAcronymWord(word)) out += word;
      else if (atStart) out += word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
      else out += word.toLowerCase();
      atStart = false;
      i = j - 1;
    } else {
      out += ch;
      if (/[.!?]/.test(ch)) atStart = true;
    }
  }
  return out;
}

function convertCaseAdvanced(text, mode) {
  if (mode === "upper" || mode === "lower") return convertCase(text, mode);
  if (mode === "title") return toSmartTitleCase(text);
  if (mode === "sentence") return toSmartSentenceCase(text);
  const words = splitCaseWords(text);
  if (!words.length) return String(text || "");
  const cap = (w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  const low = words.map((w) => w.toLowerCase());
  if (mode === "camel") return low.map((w, i) => (i === 0 ? w : cap(w))).join("");
  if (mode === "pascal") return low.map(cap).join("");
  if (mode === "snake") return low.join("_");
  if (mode === "kebab") return low.join("-");
  if (mode === "constant") return words.map((w) => w.toUpperCase()).join("_");
  if (mode === "dot") return low.join(".");
  return String(text || "");
}
document.querySelectorAll("[data-case-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const out = convertCaseAdvanced($("caseInput").value, btn.dataset.caseMode);
    if ($("caseOutput")) $("caseOutput").textContent = out;
    setStatus("caseStatus", "Done.");
  });
});

const caseCopyBtn = $("caseCopyBtn");
if (caseCopyBtn) caseCopyBtn.addEventListener("click", () => {
  const text = $("caseOutput") ? $("caseOutput").textContent : "";
  if (!text || text.startsWith("Converted text")) { setStatus("caseStatus", "Convert text first, then use Copy."); return; }
  copyTextToClipboard(text, "caseStatus");
});
/* SHA-1 (FIPS 180-1), synchronous, so UUID v5 needs no async crypto.
   sha1Hex takes text; sha1Bytes takes raw bytes (v5 hashes the namespace
   bytes plus the UTF-8 name). */
