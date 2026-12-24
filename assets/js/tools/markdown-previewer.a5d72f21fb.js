/* AK Premium v12 — markdown-previewer (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Text & writing tools (batch 4) ---------- */

const mdInput = $("mdInput");
if (mdInput) mdInput.addEventListener("input", async () => {
  const out = $("mdOutput");
  if (!out) return;
  if (!window.marked) {
    const ok = await loadLibrary("marked", "mdStatus");
    if (ok) await loadLibrary("marked-footnote", "mdStatus");
  }
  if (!window.DOMPurify) await loadLibrary("dompurify", "mdStatus");
  if (!window.hljs) await loadLibrary("highlight", "mdStatus");
  out.innerHTML = renderMarkdown(mdInput.value);
  if (window.hljs && window.hljs.highlightElement) {
    out.querySelectorAll("pre code").forEach((el) => { try { window.hljs.highlightElement(el); } catch (e) { /* leave plain */ } });
  }
  // DOMPurify or highlight.js failing to load is a graceful downgrade
  // (raw HTML stays escaped, code stays uncoloured), so clear any load
  // error once the preview itself has rendered.
  if (out.innerHTML.trim()) setStatus("mdStatus", "");
  const stats = $("mdStats");
  if (stats) {
    const c = countWords(mdInput.value);
    stats.textContent = "Words: " + c.words + " | Reading time: " + c.readingMinutes + " min";
  }
});

const mdCopyBtn = $("mdCopyBtn");
if (mdCopyBtn) mdCopyBtn.addEventListener("click", () => {
  const out = $("mdOutput");
  if (!out || !out.innerHTML.trim()) { setStatus("mdStatus", "Type some Markdown first, then use Copy HTML."); return; }
  copyTextToClipboard(out.innerHTML, "mdStatus");
});

const mdDownloadBtn = $("mdDownloadBtn");
if (mdDownloadBtn) mdDownloadBtn.addEventListener("click", () => {
  const out = $("mdOutput");
  if (!out || !out.innerHTML.trim()) { setStatus("mdStatus", "Type some Markdown first, then use Download HTML."); return; }
  downloadText("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>Markdown preview</title></head>\n<body>\n" + out.innerHTML + "\n</body></html>", "ak-premium-markdown-preview.html", "text/html;charset=utf-8");
  setStatus("mdStatus", "Done. HTML preview downloaded.");
});

/* v50 Markdown AI: the Markdown goes to /api/ai (OpenRouter free
   models) only when the AI button is pressed. The cleaned Markdown
   goes back into the editor and the offline preview re-renders it
   in the browser. The request copy is duplicated per AI tool so it
   routes to this bundle and core does not grow. */

function mdAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The preview above still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again later, or use the offline mode on this page.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the offline mode on this page.";
  if (code === "too_long") return "This Markdown is too long for the free AI mode (limit 3,000 characters). Please shorten it, or clean it by hand above.";
  if (code === "too_short") return "Please paste some Markdown first, then press the AI button.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the offline mode on this page.";
  return "The AI service could not answer just now. Please try again, or use the offline mode on this page.";
}

async function mdAiRequest(payload) {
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

const mdAiBtn = $("mdAiBtn");
if (mdAiBtn) mdAiBtn.addEventListener("click", async () => {
  const text = (($("mdInput") || {}).value || "").trim();
  if (text.length < 20) { setError("mdAiStatus", "Please paste some Markdown first, then press the AI button."); return; }
  if (text.length > 3000) { setError("mdAiStatus", mdAiErrorMessage("too_long")); return; }
  mdAiBtn.disabled = true;
  setStatus("mdAiStatus", "Cleaning your Markdown with AI...");
  try {
    const out = await mdAiRequest({ tool: "markdown-fix", text });
    if (out.error) { setError("mdAiStatus", mdAiErrorMessage(out.error)); return; }
    const box = $("mdInput");
    if (box) {
      box.value = out.result;
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
    if ($("mdAiCopyBtn")) $("mdAiCopyBtn").style.display = "";
    setStatus("mdAiStatus", "Done. Cleaned Markdown is in the editor above and the preview has updated. Check the meaning and code blocks before using it.");
  } finally { mdAiBtn.disabled = false; }
});

const mdAiCopyBtn = $("mdAiCopyBtn");
if (mdAiCopyBtn) mdAiCopyBtn.addEventListener("click", () => {
  const text = (($("mdInput") || {}).value || "");
  if (!text.trim()) { setError("mdAiStatus", "Clean some Markdown first, then copy it."); return; }
  copyTextToClipboard(text, "mdAiStatus", "Done. Cleaned Markdown copied to clipboard.");
});
