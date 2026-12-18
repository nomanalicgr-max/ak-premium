/* AK Premium v12 — uuid-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Phase 2 handlers: Developer ---------- */

function sha1Bytes(bytes) {
  const input = bytes instanceof Uint8Array ? bytes : new TextEncoder().encode(String(bytes));
  const ml = input.length * 8;
  const padded = new Uint8Array(Math.ceil((input.length + 9) / 64) * 64);
  padded.set(input);
  padded[input.length] = 0x80;
  const dv = new DataView(padded.buffer);
  dv.setUint32(padded.length - 8, Math.floor(ml / 4294967296));
  dv.setUint32(padded.length - 4, ml >>> 0);
  let h0 = 0x67452301, h1 = 0xEFCDAB89, h2 = 0x98BADCFE, h3 = 0x10325476, h4 = 0xC3D2E1F0;
  const w = new Uint32Array(80);
  const rotl = (x, n) => ((x << n) | (x >>> (32 - n))) >>> 0;
  for (let off = 0; off < padded.length; off += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(off + i * 4);
    for (let i = 16; i < 80; i++) w[i] = rotl(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    let a = h0, b = h1, c = h2, d = h3, e = h4;
    for (let i = 0; i < 80; i++) {
      let f, k;
      if (i < 20) { f = (b & c) | (~b & d); k = 0x5A827999; }
      else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1; }
      else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDC; }
      else { f = b ^ c ^ d; k = 0xCA62C1D6; }
      const t = (rotl(a, 5) + f + e + k + w[i]) >>> 0;
      e = d; d = c; c = rotl(b, 30); b = a; a = t;
    }
    h0 = (h0 + a) >>> 0; h1 = (h1 + b) >>> 0; h2 = (h2 + c) >>> 0; h3 = (h3 + d) >>> 0; h4 = (h4 + e) >>> 0;
  }
  const out = new Uint8Array(20);
  const od = new DataView(out.buffer);
  [h0, h1, h2, h3, h4].forEach((h, i) => od.setUint32(i * 4, h));
  return out;
}

function sha1Hex(text) {
  return Array.from(sha1Bytes(text)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function randomBytes(n) {
  if (typeof crypto !== "undefined" && crypto.getRandomValues) return crypto.getRandomValues(new Uint8Array(n));
  throw new Error("Secure random numbers are not available in this browser.");
}

function uuidFromBytes(bytes, version) {
  bytes[6] = (bytes[6] & 0x0f) | (version << 4);
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes).map((b) => b.toString(16).padStart(2, "0")).join("");
  return hex.slice(0, 8) + "-" + hex.slice(8, 12) + "-" + hex.slice(12, 16) + "-" + hex.slice(16, 20) + "-" + hex.slice(20);
}
/* UUID v7 (RFC 9562): 48-bit Unix millisecond timestamp, then random bits.
   IDs made later sort after IDs made earlier. */

function uuidV7() {
  const ms = BigInt(Date.now());
  const bytes = new Uint8Array(16);
  bytes[0] = Number((ms >> 40n) & 0xffn); bytes[1] = Number((ms >> 32n) & 0xffn);
  bytes[2] = Number((ms >> 24n) & 0xffn); bytes[3] = Number((ms >> 16n) & 0xffn);
  bytes[4] = Number((ms >> 8n) & 0xffn); bytes[5] = Number(ms & 0xffn);
  bytes.set(randomBytes(10), 6);
  return uuidFromBytes(bytes, 7);
}
/* UUID v1 (RFC 9562): 60-bit timestamp in 100 ns steps since 15 Oct 1582,
   a random clock sequence and a random node (multicast bit set, so it is
   never mistaken for a real network card address). */

function uuidV1() {
  const ts = (BigInt(Date.now()) * 10000n) + 0x01B21DD213814000n;
  const bytes = new Uint8Array(16);
  const low = Number(ts & 0xffffffffn);
  bytes[0] = (low >>> 24) & 0xff; bytes[1] = (low >>> 16) & 0xff; bytes[2] = (low >>> 8) & 0xff; bytes[3] = low & 0xff;
  const mid = Number((ts >> 32n) & 0xffffn);
  bytes[4] = (mid >>> 8) & 0xff; bytes[5] = mid & 0xff;
  const hi = Number((ts >> 48n) & 0xfffn);
  bytes[6] = (hi >>> 8) & 0x0f; bytes[7] = hi & 0xff;
  const rnd = randomBytes(8);
  bytes[8] = rnd[0] & 0x3f; bytes[9] = rnd[1];
  bytes[10] = rnd[2] | 0x01;
  bytes.set(rnd.subarray(3), 11);
  return uuidFromBytes(bytes, 1);
}

function uuidNamespace(name) {
  if (name === "url") return "6ba7b811-9dad-11d1-80b4-00c04fd430c8";
  if (name === "oid") return "6ba7b812-9dad-11d1-80b4-00c04fd430c8";
  if (name === "x500") return "6ba7b814-9dad-11d1-80b4-00c04fd430c8";
  return "6ba7b810-9dad-11d1-80b4-00c04fd430c8";
}
/* UUID v5 (RFC 9562): SHA-1 of the namespace bytes plus the UTF-8 name.
   The same namespace and name always give the same ID. */

function uuidV5(namespace, name) {
  const ns = uuidNamespace(namespace).replace(/-/g, "");
  const nsBytes = new Uint8Array(16);
  for (let i = 0; i < 16; i++) nsBytes[i] = parseInt(ns.slice(i * 2, i * 2 + 2), 16);
  const nameBytes = new TextEncoder().encode(String(name || ""));
  const input = new Uint8Array(16 + nameBytes.length);
  input.set(nsBytes); input.set(nameBytes, 16);
  return uuidFromBytes(sha1Bytes(input).subarray(0, 16), 5);
}
/* ULID: 26 Crockford base32 characters (no I, L, O or U), 48-bit
   millisecond timestamp plus 80 random bits. Sorts by time like v7. */

function generateUlid() {
  const alphabet = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
  let t = BigInt(Date.now());
  const tChars = [];
  for (let i = 0; i < 10; i++) { tChars.push(alphabet[Number(t & 31n)]); t >>= 5n; }
  let r = 0n;
  randomBytes(10).forEach((b) => { r = (r << 8n) | BigInt(b); });
  const rChars = [];
  for (let i = 0; i < 16; i++) { rChars.push(alphabet[Number(r & 31n)]); r >>= 5n; }
  return tChars.reverse().join("") + rChars.reverse().join("");
}
/* Nano ID: 21 characters from A-Za-z0-9_-, secure random, URL-safe. */

function generateNanoId(size) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-";
  const n = size || 21;
  const bytes = randomBytes(n);
  let out = "";
  for (let i = 0; i < n; i++) out += alphabet[bytes[i] & 63];
  return out;
}

function renderUuids() {
  try {
    const kind = ($("uuidKind") || {}).value || "v4";
    let count = parseInt(($("uuidCount") || {}).value || "1", 10);
    if (isNaN(count) || count < 1) count = 1;
    if (count > 100) count = 100;
    const list = [];
    for (let i = 0; i < count; i++) {
      if (kind === "v7") list.push(uuidV7());
      else if (kind === "v1") list.push(uuidV1());
      else if (kind === "v5") {
        const name = ($("uuidName") || {}).value || "";
        if (!name.trim()) throw new Error("Type a name for UUID v5.");
        list.push(uuidV5(($("uuidNamespace") || {}).value || "dns", name));
      }
      else if (kind === "ulid") list.push(generateUlid());
      else if (kind === "nanoid") list.push(generateNanoId(21));
      else list.push(generateUuid());
    }
    if ($("uuidOutput")) $("uuidOutput").textContent = list.join("\n");
    setStatus("uuidStatus", "Done. " + count + " ID(s) generated.");
  } catch (e) { setError("uuidStatus", e.message || "Secure random numbers are not available in this browser."); }
}

const uuidKind = $("uuidKind");
if (uuidKind) uuidKind.addEventListener("change", () => {
  const row = $("uuidV5Row");
  if (row) row.style.display = uuidKind.value === "v5" ? "" : "none";
});

const uuidBtn = $("uuidBtn");
if (uuidBtn) uuidBtn.addEventListener("click", () => renderUuids());

const uuidCopyBtn = $("uuidCopyBtn");
if (uuidCopyBtn) uuidCopyBtn.addEventListener("click", () => {
  const text = $("uuidOutput") ? $("uuidOutput").textContent : "";
  if (!text || text.startsWith("Your UUID")) { setStatus("uuidStatus", "Generate an ID first, then use Copy."); return; }
  copyTextToClipboard(text, "uuidStatus");
});

const uuidDownloadBtn = $("uuidDownloadBtn");
if (uuidDownloadBtn) uuidDownloadBtn.addEventListener("click", () => {
  const text = $("uuidOutput") ? $("uuidOutput").textContent : "";
  if (!text || text.startsWith("Your UUID")) { setStatus("uuidStatus", "Generate an ID first, then download."); return; }
  downloadText(text + "\n", "ak-premium-ids.txt", "text/plain;charset=utf-8");
  setStatus("uuidStatus", "Done. IDs downloaded.");
});
/* Guess a JSON value from CSV text: numbers, true/false and null become
   real JSON values; anything else stays text. Leading-zero codes (007)
   and very long digit strings stay text, so postcodes and card numbers
   are never mangled by number rounding. */
