/* AK Premium v12 — hash-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

const hashBtn = $("hashBtn");

function syncHashBtn() {
  if (!hashBtn) return;
  const hasText = (($("hashInput") || {}).value || "").trim().length > 0;
  const hasFile = (($("hashFile") || {}).files || []).length > 0;
  hashBtn.disabled = !hasText && !hasFile;
}
if (hashBtn) {
  const hashInput = $("hashInput");
  if (hashInput) hashInput.addEventListener("input", syncHashBtn);
  const hashFile = $("hashFile");
  if (hashFile) hashFile.addEventListener("change", syncHashBtn);
  syncHashBtn();
  hashBtn.addEventListener("click", async () => {
    const algo = ($("hashAlgo") || {}).value || "SHA-256";
    const files = Array.prototype.slice.call(($("hashFile") || {}).files || []);
    const text = ($("hashInput") || {}).value || "";
    const hmacKey = ($("hashHmacKey") || {}).value || "";
    const isHmac = algo === "HMAC-SHA-256" || algo === "HMAC-SHA-512";
    if (!files.length && !text.trim()) { setError("hashStatus", "Type some text or choose a file first."); return; }
    if (isHmac && !hmacKey) { setError("hashStatus", "Type the HMAC key first. The key stays in your browser and is never sent anywhere."); return; }
    if (files.length > 20) { setError("hashStatus", "That is more than 20 files. Choose 20 or fewer at a time."); return; }
    for (const file of files) {
      if (file.size > 10 * 1024 * 1024) { setError("hashStatus", "The file " + file.name + " is over 10 MB. Choose a smaller file."); return; }
    }
    const progressWrap = $("hashProgressWrap");
    const progressBar = $("hashProgressBar");
    const showProgress = (done, total) => {
      if (progressWrap) progressWrap.hidden = false;
      if (progressBar) progressBar.style.width = (total ? Math.round((done / total) * 100) : 100) + "%";
    };
    setStatus("hashStatus", "Working…");
    try {
      let out;
      if (files.length) {
        const lines = [];
        for (let i = 0; i < files.length; i++) {
          const file = files[i];
          setStatus("hashStatus", "Hashing " + file.name + (files.length > 1 ? " (" + (i + 1) + " of " + files.length + ")" : "") + "…");
          const hex = await hashFileChunked(file, algo, hmacKey, showProgress);
          lines.push(files.length > 1 ? hex + "  " + file.name : hex);
        }
        out = lines.join("\n");
      } else if (algo === "BLAKE2b" || algo === "BLAKE3" || algo === "Keccak-256") {
        const hasher = await hashWasmCreate(algo);
        if (!hasher) throw new Error("The " + algo + " library did not load. Check your connection and try again.");
        hasher.init();
        hasher.update(text);
        out = hasher.digest("hex");
      } else if (isHmac) {
        out = await hmacHex(algo, hmacKey, new TextEncoder().encode(text));
      } else {
        out = await hashData(algo, algo === "MD5" ? text : new TextEncoder().encode(text));
      }
      if ($("hashOutput")) $("hashOutput").textContent = out;
      setStatus("hashStatus", "Done. " + algo + " hash generated" + (files.length > 1 ? " for " + files.length + " files." : "."));
      hashShowCompare();
    } catch (e) {
      setError("hashStatus", (e && e.message) || "The hash could not be made. Try again.");
    } finally {
      if (progressWrap) progressWrap.hidden = true;
      if (progressBar) progressBar.style.width = "0%";
    }
  });
}

const hashCopyBtn = $("hashCopyBtn");
if (hashCopyBtn) hashCopyBtn.addEventListener("click", () => {
  const text = ($("hashOutput") || {}).textContent || "";
  if (!text || text === "Your hash will appear here.") { setStatus("hashStatus", "Generate a hash first, then use Copy Hash."); return; }
  copyTextToClipboard(text, "hashStatus");
});

/* ---------- v40: Developer 2 advanced upgrades ---------- */

function hashWasmCreate(algo) {
  if (typeof window.hashwasm === "undefined") return null;
  if (algo === "BLAKE2b") return window.hashwasm.createBLAKE2b(512);
  if (algo === "BLAKE3") return window.hashwasm.createBLAKE3();
  if (algo === "Keccak-256") return window.hashwasm.createKeccak(256);
  return null;
}

async function hmacHex(algo, keyText, data) {
  const hash = algo === "HMAC-SHA-512" ? "SHA-512" : "SHA-256";
  if (!window.crypto || !window.crypto.subtle) throw new Error("HMAC needs a secure page. Open this site over HTTPS and try again.");
  const key = await window.crypto.subtle.importKey("raw", new TextEncoder().encode(String(keyText || "")), { name: "HMAC", hash }, false, ["sign"]);
  const sig = await window.crypto.subtle.sign("HMAC", key, data);
  return bytesToHex(sig);
}

function hashCompare(expected, actual) {
  const want = String(expected || "").trim().split(/\s+/)[0].replace(/^0x/i, "").toLowerCase();
  if (!want) return null;
  return want === String(actual || "").trim().toLowerCase();
}

async function hashFileChunked(file, algo, hmacKey, onProgress) {
  const CHUNK = 1024 * 1024;
  const total = file.size;
  const report = (done) => { if (onProgress) onProgress(done, total); };
  if (algo === "BLAKE2b" || algo === "BLAKE3" || algo === "Keccak-256") {
    const hasher = await hashWasmCreate(algo);
    if (!hasher) throw new Error("The " + algo + " library did not load. Check your connection and try again.");
    hasher.init();
    let done = 0;
    while (done < total) {
      const buf = await file.slice(done, Math.min(done + CHUNK, total)).arrayBuffer();
      hasher.update(new Uint8Array(buf));
      done += buf.byteLength;
      report(done);
    }
    if (total === 0) report(0);
    return hasher.digest("hex");
  }
  if (algo === "MD5") {
    if (typeof window.SparkMD5 === "undefined") throw new Error("The MD5 library did not load.");
    const spark = new window.SparkMD5.ArrayBuffer();
    let done = 0;
    while (done < total) {
      const buf = await file.slice(done, Math.min(done + CHUNK, total)).arrayBuffer();
      spark.append(buf);
      done += buf.byteLength;
      report(done);
    }
    if (total === 0) report(0);
    return spark.end();
  }
  const parts = [];
  let done = 0;
  while (done < total) {
    const buf = await file.slice(done, Math.min(done + CHUNK, total)).arrayBuffer();
    parts.push(new Uint8Array(buf));
    done += buf.byteLength;
    report(done);
  }
  if (total === 0) report(0);
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) { bytes.set(part, offset); offset += part.length; }
  if (algo === "HMAC-SHA-256" || algo === "HMAC-SHA-512") return hmacHex(algo, hmacKey, bytes);
  return hashData(algo, bytes);
}

function hashShowCompare() {
  const outEl = $("hashCompareOut");
  if (!outEl) return;
  const expected = ($("hashExpected") || {}).value || "";
  const output = ($("hashOutput") || {}).textContent || "";
  if (!expected.trim()) { outEl.textContent = "Paste an expected hash above to compare it with the result."; return; }
  if (!output || output === "Your hash will appear here.") { outEl.textContent = "Generate a hash first, then the comparison will appear here."; return; }
  const lines = output.split("\n").filter((line) => line.trim());
  for (const line of lines) {
    const hash = line.trim().split(/\s+/)[0];
    if (hashCompare(expected, hash)) {
      const name = line.trim().slice(hash.length).trim();
      outEl.textContent = "MATCH. The expected hash matches " + (name ? "the file " + name : "the generated hash") + ".";
      return;
    }
  }
  outEl.textContent = "NO MATCH. The expected hash is different from the generated hash. Check the file, the algorithm and the pasted hash.";
}

const hashExpectedInput = $("hashExpected");
if (hashExpectedInput) hashExpectedInput.addEventListener("input", hashShowCompare);
