/* AK Premium v12 — base64 (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Phase 1 handlers: Developer ---------- */

function base64UrlEncodeText(text) {
  return base64EncodeText(text).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function base64UrlDecodeText(text) {
  const clean = String(text || "").replace(/\s/g, "").replace(/-/g, "+").replace(/_/g, "/");
  return base64DecodeText(clean + "=".repeat((4 - (clean.length % 4)) % 4));
}
/* Uint8Array -> standard Base64, built in 32 KB chunks so a multi-MB file
   never blows the call stack (String.fromCharCode.apply has an arg limit). */

function base64EncodeBytes(bytes) {
  let binary = "";
  const CHUNK = 0x8000;
  for (let i = 0; i < bytes.length; i += CHUNK) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
  }
  return btoa(binary);
}
/* Base64 (either alphabet) -> Uint8Array, for the decoded-file download. */

function base64ToBytes(text) {
  const clean = String(text || "").replace(/\s/g, "").replace(/-/g, "+").replace(/_/g, "/");
  const padded = clean + "=".repeat((4 - (clean.length % 4)) % 4);
  if (!padded || padded.length % 4 === 1 || !/^[A-Za-z0-9+/]*={0,2}$/.test(padded)) throw new Error("Invalid Base64 text.");
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

const base64EncodeBtn = $("base64EncodeBtn");
if (base64EncodeBtn) base64EncodeBtn.addEventListener("click", () => {
  const url = $("base64Variant") && $("base64Variant").value === "url";
  try {
    $("base64Output").textContent = url ? base64UrlEncodeText($("base64Input").value) : base64EncodeText($("base64Input").value);
    setStatus("base64Status", url ? "Done. Text encoded as Base64URL." : "Done. Text encoded.");
  } catch (e) { setError("base64Status", "Could not encode this text."); }
});

const base64DecodeBtn = $("base64DecodeBtn");
if (base64DecodeBtn) base64DecodeBtn.addEventListener("click", () => {
  const url = $("base64Variant") && $("base64Variant").value === "url";
  try {
    $("base64Output").textContent = url ? base64UrlDecodeText($("base64Input").value) : base64DecodeText($("base64Input").value);
    setStatus("base64Status", url ? "Done. Base64URL decoded." : "Done. Text decoded.");
  } catch (e) { setError("base64Status", "Invalid Base64: " + e.message); }
});

const base64FileBtn = $("base64FileBtn");
if (base64FileBtn) base64FileBtn.addEventListener("click", async () => {
  const file = ($("base64File").files || [])[0];
  if (!file) { setError("base64Status", "Choose a file first."); return; }
  if (file.size > 10 * 1024 * 1024) { setError("base64Status", "That file is over the 10 MB limit. Pick a smaller file."); return; }
  try {
    const bytes = new Uint8Array(await readAsArrayBuffer(file));
    const b64 = base64EncodeBytes(bytes);
    const url = $("base64Variant") && $("base64Variant").value === "url";
    const safe = url ? b64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "") : b64;
    $("base64Output").textContent = "data:" + (file.type || "application/octet-stream") + ";base64," + safe;
    setStatus("base64Status", "Done. " + file.name + " encoded (" + file.size + " bytes). Use Copy Result to copy the data URI.");
  } catch (e) { setError("base64Status", "Could not read this file."); }
});

const base64DownloadBtn = $("base64DownloadBtn");
if (base64DownloadBtn) base64DownloadBtn.addEventListener("click", () => {
  const input = ($("base64Input").value || "").trim();
  if (!input) { setError("base64Status", "Decode some Base64 first, then download the file."); return; }
  let bytes;
  try { bytes = base64ToBytes(input); } catch (e) { setError("base64Status", "Invalid Base64: " + e.message); return; }
  const raw = (($("base64FileName") || {}).value || "decoded.bin").trim() || "decoded.bin";
  const safe = raw.replace(/[\\/:*?"<>|]/g, "_");
  downloadBlob(new Blob([bytes], { type: "application/octet-stream" }), safe);
  setStatus("base64Status", "Done. Decoded file downloaded (" + bytes.length + " bytes).");
});

const base64CopyBtn = $("base64CopyBtn");
if (base64CopyBtn) base64CopyBtn.addEventListener("click", () => {
  const text = $("base64Output") ? $("base64Output").textContent : "";
  if (!text || text.startsWith("Result will")) { setStatus("base64Status", "Encode or decode text first, then use Copy."); return; }
  copyTextToClipboard(text, "base64Status");
});
