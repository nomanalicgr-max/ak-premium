/* AK Premium v12 — lorem-ipsum-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Text & writing tools (batch 4) ---------- */

const loremBtn = $("loremBtn");
if (loremBtn) loremBtn.addEventListener("click", () => {
  const result = loremIpsum(($("loremUnit") || {}).value, ($("loremCount") || {}).value, {
    shuffle: !!($("loremShuffle") || {}).checked,
    seed: ($("loremSeed") || {}).value || "",
    classic: !!($("loremClassic") || {}).checked,
    format: ($("loremFormat") || {}).value || "plain",
    targetWords: ($("loremTargetWords") || {}).value || ""
  });
  if ($("loremOutput")) $("loremOutput").textContent = result.text;
  setStatus("loremStatus", "Done. Generated " + result.words + " words.");
});

const loremCopyBtn = $("loremCopyBtn");
if (loremCopyBtn) loremCopyBtn.addEventListener("click", () => {
  const text = ($("loremOutput") || {}).textContent || "";
  if (!text || text.startsWith("Placeholder text")) { setStatus("loremStatus", "Generate the text first, then use Copy Text."); return; }
  copyTextToClipboard(text, "loremStatus");
});

/* v50 Lorem Ipsum AI: only the topic goes to /api/ai (OpenRouter
   free models) when the AI button is pressed. An empty topic uses
   the offline lorem ipsum with no AI call. The request copy is
   duplicated per AI tool so it routes to this bundle and core does
   not grow. The AI button is secondary, so the file-button gate
   never applies to it. */

function loremAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The offline lorem ipsum above still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again later, or use the offline mode on this page.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the offline mode on this page.";
  if (code === "too_long") return "This topic is too long for the free AI mode (limit 200 characters). Please shorten it, or use the offline generator above.";
  if (code === "too_short") return "Please write a topic first, or use the offline lorem ipsum.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the offline mode on this page.";
  return "The AI service could not answer just now. Please try again, or use the offline mode on this page.";
}

async function loremAiRequest(payload) {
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

const loremAiTopic = $("loremAiTopic");
if (loremAiTopic) loremAiTopic.addEventListener("input", () => {
  const count = $("loremAiCount");
  if (count) count.textContent = loremAiTopic.value.length.toLocaleString("en-US") + " / 200 characters";
});

const loremAiBtn = $("loremAiBtn");
if (loremAiBtn) loremAiBtn.addEventListener("click", async () => {
  const topic = (($("loremAiTopic") || {}).value || "").trim();
  if (!topic) {
    if ($("loremBtn")) $("loremBtn").click();
    setStatus("loremAiStatus", "No topic given, so offline lorem ipsum was generated above. Type a topic to use AI.");
    return;
  }
  if (topic.length < 3) { setError("loremAiStatus", "Please write a slightly longer topic first, or clear it to use the offline lorem ipsum."); return; }
  if (topic.length > 200) { setError("loremAiStatus", loremAiErrorMessage("too_long")); return; }
  const unit = ($("loremUnit") || {}).value || "paragraphs";
  const count = parseInt(($("loremCount") || {}).value || "3", 10) || 3;
  loremAiBtn.disabled = true;
  setStatus("loremAiStatus", "Writing dummy text with AI...");
  try {
    const out = await loremAiRequest({ tool: "lorem-topic", text: topic, count, unit });
    if (out.error) { setError("loremAiStatus", loremAiErrorMessage(out.error)); return; }
    if ($("loremOutput")) $("loremOutput").textContent = out.result;
    setStatus("loremAiStatus", "Done. Dummy placeholder text shown above. It is not real information, so replace it before publishing.");
  } finally { loremAiBtn.disabled = false; }
});
