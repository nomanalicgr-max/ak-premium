/* AK Premium v12 — cover-letter-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Advanced Batch 5: pdf-a, repair, compare, markdown, scan, ocr ---------- */

function coverAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The basic offline letter below still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again tomorrow, or use the basic offline letter below.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the basic offline letter below.";
  if (code === "too_long") return "Your details are too long for the free AI mode (limit 2,000 characters). Please shorten the points and try again.";
  if (code === "too_short") return "Please add your job title and a few experience points first, then press the AI button.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the basic offline letter below.";
  return "The AI service could not answer just now. Please try again, or use the basic offline letter below.";
}

async function coverAiRequest(payload) {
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

function coverOfflineLetter(name, title, company, points) {
  const who = name || "Your Name";
  const role = title || "the advertised position";
  const firm = company || "your company";
  const body = points || "I have relevant experience for this role and I work carefully and on time.";
  return "Dear Hiring Manager,\n\n"
    + "I am writing to apply for the position of " + role + " at " + firm + ". "
    + "I believe my experience and skills make me a strong candidate for this role.\n\n"
    + body + "\n\n"
    + "I would welcome the chance to discuss how I can contribute to " + firm + ". "
    + "Thank you for your time and consideration.\n\n"
    + "Sincerely,\n" + who;
}
let coverLastText = "";

const coverAiBtn = $("coverAiBtn");
if (coverAiBtn) coverAiBtn.addEventListener("click", async () => {
  const name = (($("coverName") || {}).value || "").trim();
  const title = (($("coverTitle") || {}).value || "").trim();
  const company = (($("coverCompany") || {}).value || "").trim();
  const points = (($("coverPoints") || {}).value || "").trim();
  if (!title || points.length < 20) { setError("coverStatus", coverAiErrorMessage("too_short")); return; }
  const text = "Name: " + (name || "Not given") + "\nJob title: " + title + "\nCompany: " + (company || "Not given") + "\nExperience points:\n" + points;
  if (text.length > 2000) { setError("coverStatus", coverAiErrorMessage("too_long")); return; }
  coverAiBtn.disabled = true;
  setStatus("coverStatus", "Writing your cover letter with AI...");
  try {
    const out = await coverAiRequest({ tool: "cover-letter", text });
    if (out.error) { setError("coverStatus", coverAiErrorMessage(out.error)); return; }
    coverLastText = out.result;
    $("coverOutput").textContent = coverLastText;
    if ($("coverCopyBtn")) $("coverCopyBtn").style.display = "";
    setStatus("coverStatus", "Done. Cover letter shown above. Check every line is true before you send it.");
  } finally { coverAiBtn.disabled = false; }
});

const coverOfflineBtn = $("coverOfflineBtn");
if (coverOfflineBtn) coverOfflineBtn.addEventListener("click", () => {
  const name = (($("coverName") || {}).value || "").trim();
  const title = (($("coverTitle") || {}).value || "").trim();
  const company = (($("coverCompany") || {}).value || "").trim();
  const points = (($("coverPoints") || {}).value || "").trim();
  if (!title || points.length < 20) { setError("coverStatus", coverAiErrorMessage("too_short")); return; }
  coverLastText = coverOfflineLetter(name, title, company, points);
  $("coverOutput").textContent = coverLastText;
  if ($("coverCopyBtn")) $("coverCopyBtn").style.display = "";
  setStatus("coverStatus", "Done. Basic offline letter shown above, made in your browser. Edit it before you send it.");
});

const coverCopyBtn = $("coverCopyBtn");
if (coverCopyBtn) coverCopyBtn.addEventListener("click", () => {
  if (!coverLastText) { setError("coverStatus", "Write a cover letter first, then copy the result."); return; }
  copyTextToClipboard(coverLastText, "coverStatus", "Done. Result copied to clipboard.");
});

const coverClearBtn = $("coverClearBtn");
if (coverClearBtn) coverClearBtn.addEventListener("click", () => {
  ["coverName", "coverTitle", "coverCompany", "coverPoints"].forEach((id) => { if ($(id)) $(id).value = ""; });
  if ($("coverOutput")) $("coverOutput").textContent = "";
  if ($("coverCopyBtn")) $("coverCopyBtn").style.display = "none";
  coverLastText = "";
  setStatus("coverStatus", "");
});

/* More dropdown: horizontal panel, closes on selection or outside click */
