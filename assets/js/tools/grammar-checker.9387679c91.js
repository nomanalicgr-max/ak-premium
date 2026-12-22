/* AK Premium v12 — grammar-checker (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Advanced Batch 5: pdf-a, repair, compare, markdown, scan, ocr ---------- */

function grammarAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The basic offline check below still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again tomorrow, or use the basic offline check below.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the basic offline check below.";
  if (code === "too_long") return "This text is too long for the free AI mode (limit 2,000 characters). Please shorten it, or use the basic offline check below.";
  if (code === "too_short") return "Please paste a longer text to check.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the basic offline check below.";
  return "The AI service could not answer just now. Please try again, or use the basic offline check below.";
}

async function grammarAiRequest(payload) {
  let res;
  try {
    res = await fetch("/api/ai", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  } catch (e) { return { error: "network" }; }
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  if (res.ok && data && typeof data.result === "string" && data.result) return { result: data.result };
  return { error: (data && data.error) || "ai_unavailable" };
}
/* Basic offline check: simple issues only (double spaces, missing
   capital at a sentence start, repeated words, space before
   punctuation). This is not a full grammar check and the page
   says so plainly. */

function grammarOfflineCheck(text) {
  const src = String(text || "");
  const issues = [];
  const doubles = src.match(/[^\S\n]{2,}/g);
  if (doubles) issues.push("Double spaces: " + doubles.length + " place(s) with extra spaces between words.");
  const beforePunct = src.match(/\s+[,.!?;:]/g);
  if (beforePunct) issues.push("Space before punctuation: " + beforePunct.length + " place(s), such as a space before a full stop or comma.");
  const repeated = src.match(/\b([A-Za-z]+)\s+\1\b/gi);
  if (repeated) issues.push("Repeated word(s): " + repeated.slice(0, 5).join(", ") + (repeated.length > 5 ? " and more" : "") + ".");
  const lowerStarts = src.match(/(^|[.!?]\s+)[a-z]/g);
  if (lowerStarts) issues.push("Missing capital: " + lowerStarts.length + " sentence(s) start with a small letter.");
  return issues;
}

const grammarText = $("grammarText");
if (grammarText) grammarText.addEventListener("input", () => {
  const count = $("grammarCount");
  if (count) count.textContent = grammarText.value.length.toLocaleString("en-US") + " / 2,000 characters";
});
let grammarLastText = "";

const grammarAiBtn = $("grammarAiBtn");
if (grammarAiBtn) grammarAiBtn.addEventListener("click", async () => {
  const text = (($("grammarText") || {}).value || "").trim();
  if (text.length < 20) { setError("grammarStatus", "Please paste a longer text to check."); return; }
  if (text.length > 2000) { setError("grammarStatus", grammarAiErrorMessage("too_long")); return; }
  grammarAiBtn.disabled = true;
  setStatus("grammarStatus", "Checking grammar with AI...");
  try {
    const out = await grammarAiRequest({ tool: "grammar", text });
    if (out.error) { setError("grammarStatus", grammarAiErrorMessage(out.error)); return; }
    grammarLastText = out.result;
    $("grammarOutput").textContent = grammarLastText;
    if ($("grammarCopyBtn")) $("grammarCopyBtn").style.display = "";
    setStatus("grammarStatus", "Done. Corrected text and changes shown above. Check names, numbers and meaning before using it.");
  } finally { grammarAiBtn.disabled = false; }
});

const grammarOfflineBtn = $("grammarOfflineBtn");
if (grammarOfflineBtn) grammarOfflineBtn.addEventListener("click", () => {
  const text = (($("grammarText") || {}).value || "").trim();
  if (text.length < 20) { setError("grammarStatus", "Please paste a longer text to check."); return; }
  const issues = grammarOfflineCheck(text);
  grammarLastText = issues.length
    ? "Basic offline check found " + issues.length + " issue(s):\n" + issues.map((s) => "- " + s).join("\n")
    : "No basic issues found. This basic check only looks for double spaces, missing capitals, repeated words and space before punctuation. It does not fix grammar or spelling, so use the AI mode for a full check.";
  $("grammarOutput").textContent = grammarLastText;
  if ($("grammarCopyBtn")) $("grammarCopyBtn").style.display = "";
  setStatus("grammarStatus", issues.length
    ? "Done. Basic offline check shown above (" + issues.length + " issue(s) found in your browser). This is not a full grammar check."
    : "Done. No basic issues found in your browser. This is not a full grammar check.");
});

const grammarCopyBtn = $("grammarCopyBtn");
if (grammarCopyBtn) grammarCopyBtn.addEventListener("click", () => {
  if (!grammarLastText) { setError("grammarStatus", "Check some text first, then copy the result."); return; }
  copyTextToClipboard(grammarLastText, "grammarStatus", "Done. Result copied to clipboard.");
});

const grammarClearBtn = $("grammarClearBtn");
if (grammarClearBtn) grammarClearBtn.addEventListener("click", () => {
  if ($("grammarText")) $("grammarText").value = "";
  if ($("grammarCount")) $("grammarCount").textContent = "0 / 2,000 characters";
  if ($("grammarOutput")) $("grammarOutput").textContent = "";
  if ($("grammarCopyBtn")) $("grammarCopyBtn").style.display = "none";
  grammarLastText = "";
  setStatus("grammarStatus", "");
});

/* v49 Cover Letter Generator: name, job title, company and experience
   points go to /api/ai (Gemini proxy) only when the AI button is
   pressed. The basic offline letter fills a template in the browser.
   The request copy is duplicated per AI tool so it routes to this
   bundle and core does not grow. No file input, so the file-button
   gate never applies here. */
