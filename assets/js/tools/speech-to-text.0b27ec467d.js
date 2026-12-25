/* AK Premium v12 — speech-to-text (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

function sttFormatTime(seconds) {
  const s = Math.max(0, Math.floor(seconds || 0));
  const m = Math.floor(s / 60);
  return (m < 10 ? "0" + m : String(m)) + ":" + (s % 60 < 10 ? "0" + (s % 60) : String(s % 60));
}
// Transcript file lines: one "[mm:ss] words" line per final result.

function sttSegmentsToText(segments) {
  return (segments || []).map((seg) => "[" + sttFormatTime(seg.t) + "] " + seg.text).join("\n");
}

const sttStartBtn = $("sttStartBtn");
if (sttStartBtn) sttStartBtn.addEventListener("click", () => {
  const Ctor = sttRecognitionCtor();
  if (!Ctor) { setError("sttStatus", "Your browser does not support speech recognition. Try Chrome or Edge on desktop or Android."); return; }
  if (window.__sttListening) return;
  let rec;
  try {
    rec = new Ctor();
  } catch (e) {
    setError("sttStatus", "Speech recognition could not start on this device. Try again.");
    return;
  }
  rec.lang = ($("sttLang") || {}).value || "en-US";
  rec.continuous = true;
  rec.interimResults = true;
  window.__sttRec = rec;
  window.__sttListening = true;
  window.__sttSegments = [];
  window.__sttStartTime = Date.now();
  if ($("sttTranscript")) $("sttTranscript").textContent = "";
  if ($("sttInterim")) $("sttInterim").textContent = "";
  sttStartBtn.disabled = true;
  if ($("sttStopBtn")) $("sttStopBtn").disabled = false;
  setStatus("sttStatus", "Listening… Speak now.");
  rec.onresult = (event) => {
    let interim = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const res = event.results[i];
      if (res.isFinal) {
        const el = $("sttTranscript");
        if (el) el.textContent = (el.textContent || "") + res[0].transcript;
        (window.__sttSegments = window.__sttSegments || []).push({ t: (Date.now() - (window.__sttStartTime || Date.now())) / 1000, text: res[0].transcript });
      } else interim += res[0].transcript;
    }
    if ($("sttInterim")) $("sttInterim").textContent = interim;
  };
  rec.onerror = (event) => {
    window.__sttListening = false;
    window.__sttRec = null;
    sttStartBtn.disabled = false;
    if ($("sttStopBtn")) $("sttStopBtn").disabled = true;
    const code = (event && event.error) || "";
    if (code === "not-allowed" || code === "service-not-allowed") setError("sttStatus", "Microphone access was blocked. Allow the microphone for this site and try again.");
    else if (code === "no-speech") setError("sttStatus", "No speech was heard. Check your microphone and speak again.");
    else if (code === "network") setError("sttStatus", "The speech service could not be reached. Check your connection and try again.");
    else if (code === "aborted") setStatus("sttStatus", "Listening stopped.");
    else setError("sttStatus", "Speech recognition stopped with an error. Try again.");
  };
  rec.onend = () => {
    const was = window.__sttListening;
    window.__sttListening = false;
    window.__sttRec = null;
    sttStartBtn.disabled = false;
    if ($("sttStopBtn")) $("sttStopBtn").disabled = true;
    if (was) setStatus("sttStatus", "Stopped listening. Press Start Listening to dictate again.");
  };
  try {
    rec.start();
  } catch (e) {
    window.__sttListening = false;
    window.__sttRec = null;
    sttStartBtn.disabled = false;
    if ($("sttStopBtn")) $("sttStopBtn").disabled = true;
    setError("sttStatus", "Speech recognition could not start on this device. Try again.");
  }
});

const sttStopBtn = $("sttStopBtn");
if (sttStopBtn) sttStopBtn.addEventListener("click", () => {
  window.__sttListening = false;
  if (window.__sttRec) { try { window.__sttRec.stop(); } catch (e) {} }
  sttStartBtn.disabled = false;
  sttStopBtn.disabled = true;
  setStatus("sttStatus", "Stopped listening. Press Start Listening to dictate again.");
});

const sttCopyBtn = $("sttCopyBtn");
if (sttCopyBtn) sttCopyBtn.addEventListener("click", () => {
  const text = ($("sttTranscript") || {}).textContent || "";
  if (!text.trim()) { setStatus("sttStatus", "Listen first, then use Copy Transcript."); return; }
  copyTextToClipboard(text, "sttStatus");
});

/* v51 stt AI: only the extracted text goes to /api/ai when the
   AI button is pressed, never the file. The request copy is
   duplicated per AI tool so it routes to this bundle and core
   does not grow. */

function sttAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The offline mode on this page still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again later, or use the offline mode on this page.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the offline mode on this page.";
  if (code === "too_long") return "This text is too long for the free AI mode (limit 6,000 characters). Please use a shorter document, or use the offline mode on this page.";
  if (code === "too_short") return "Please dictate a transcript first, then press the AI button.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the offline mode on this page.";
  return "The AI service could not answer just now. Please try again, or use the offline mode on this page.";
}

async function sttAiRequest(payload) {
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

const sttAiBtn = $("sttAiBtn");
if (sttAiBtn) sttAiBtn.addEventListener("click", async () => {
  let text = String(($("sttTranscript") || {}).textContent || "").trim();
  if (text.startsWith("Your transcript will appear")) text = "";
  if (text.length < 20) { setError("sttAiStatus", "Please dictate a transcript first, then press the AI button."); return; }
  const truncated = text.length > 6000;
  if (truncated) text = text.slice(0, 6000);
  sttAiBtn.disabled = true;
  setStatus("sttAiStatus", "Cleaning your transcript with AI...");
  try {
    const out = await sttAiRequest({ tool: "transcript-clean", text });
    if (out.error) { setError("sttAiStatus", sttAiErrorMessage(out.error)); return; }
    if ($("sttAiOutput")) $("sttAiOutput").textContent = out.result;
    if ($("sttAiCopyBtn")) $("sttAiCopyBtn").style.display = "";
    setStatus("sttAiStatus", "Done. Cleaned transcript and summary shown below." + (truncated ? " Only the first 6,000 characters were sent to AI, so the rest was not included." : ""));
  } finally { sttAiBtn.disabled = false; }
});

const sttAiCopyBtn = $("sttAiCopyBtn");
if (sttAiCopyBtn) sttAiCopyBtn.addEventListener("click", () => {
  const text = ($("sttAiOutput") || {}).textContent || "";
  if (!text) { setError("sttAiStatus", "Use the AI button first, then copy the result."); return; }
  copyTextToClipboard(text, "sttAiStatus", "Done. Result copied to clipboard.");
});

const sttDownloadBtn = $("sttDownloadBtn");
if (sttDownloadBtn) sttDownloadBtn.addEventListener("click", () => {
  const segments = window.__sttSegments || [];
  if (!segments.length) { setStatus("sttStatus", "Listen first, then use Download Transcript."); return; }
  downloadText(sttSegmentsToText(segments) + "\n", "ak-premium-transcript.txt", "text/plain;charset=utf-8");
  setStatus("sttStatus", "Done. Transcript downloaded (" + segments.length + " line" + (segments.length === 1 ? "" : "s") + " with timestamps).");
});
/* JSON -> YAML with style options. Multi-document mode dumps each item of
   a top-level JSON list as its own document, joined by --- separators.
   Comments cannot be preserved: JSON has no comments to carry over, so
   nothing the input could hold is lost. */
