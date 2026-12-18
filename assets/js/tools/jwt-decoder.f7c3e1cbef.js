/* AK Premium v12 — jwt-decoder (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Developer tools (batch 5) ---------- */

const jwtBtn = $("jwtBtn");
if (jwtBtn) jwtBtn.addEventListener("click", () => {
  const input = ($("jwtInput") || {}).value || "";
  if (!input.trim()) { setError("jwtStatus", "Please paste a JWT token first."); return; }
  let d;
  try { d = decodeJwt(input); } catch (e) { setError("jwtStatus", e.message || "That token could not be decoded."); return; }
  let out = "Header\n" + JSON.stringify(d.header, null, 2) + "\n\nPayload\n" + JSON.stringify(d.payload, null, 2) + "\n\nSignature: " + d.signature;
  if (d.expiryDate) out += "\n\nExpires: " + d.expiryDate.toLocaleString() + jwtExpiryNote(d);
  if (d.payload && d.payload.iss) out += "\nIssuer: " + d.payload.iss;
  if (d.payload && d.payload.aud) out += "\nAudience: " + (Array.isArray(d.payload.aud) ? d.payload.aud.join(", ") : d.payload.aud);
  const warnings = jwtWarnings(d.header, d.payload, "");
  if (warnings.length) out += "\n\nWarnings:\n" + warnings.map((w) => "- " + w).join("\n");
  if ($("jwtOutput")) $("jwtOutput").textContent = out;
  setStatus("jwtStatus", "Done. Token decoded. This does not check the signature — use Verify Signature below to check it.");
});

const jwtCopyBtn = $("jwtCopyBtn");
if (jwtCopyBtn) jwtCopyBtn.addEventListener("click", () => {
  const text = ($("jwtOutput") || {}).textContent || "";
  if (!text || text === "The decoded header and payload will appear here.") { setStatus("jwtStatus", "Decode a token first, then use Copy Result."); return; }
  copyTextToClipboard(text, "jwtStatus");
});

const jwtVerifyBtn = $("jwtVerifyBtn");
if (jwtVerifyBtn) jwtVerifyBtn.addEventListener("click", async () => {
  const input = ($("jwtInput") || {}).value || "";
  const secret = ($("jwtSecret") || {}).value || "";
  const outEl = $("jwtVerifyOut");
  if (!input.trim()) { setError("jwtStatus", "Please paste a JWT token first."); return; }
  let d;
  try { d = decodeJwt(input); } catch (e) { setError("jwtStatus", e.message || "That token could not be decoded."); return; }
  const alg = d.header && d.header.alg;
  if (alg === "none") {
    if (outEl) outEl.textContent = "WARNING \u2014 this token uses alg \"none\": it has no signature at all, so it can never be verified. Do not trust it.";
    setStatus("jwtStatus", "Done. Token uses alg \"none\" \u2014 no signature to check.");
    return;
  }
  const info = jwtAlgInfo(alg);
  if (!info) {
    if (outEl) outEl.textContent = "Cannot verify \u2014 this tool checks HS256/384/512 with a secret and RS256/384/512 and ES256/384 with a public key. This token uses \"" + alg + "\", so it was decoded above but its signature was not checked.";
    setStatus("jwtStatus", "Done. Signature not checked: " + alg + " is not supported here.");
    return;
  }
  if (!secret.trim()) {
    setError("jwtStatus", info.family === "HMAC"
      ? "Paste the secret this token was signed with. The secret stays in your browser and is never sent anywhere."
      : "Paste the public key for this token (PEM or JWK). The key stays in your browser and is never sent anywhere.");
    return;
  }
  setStatus("jwtStatus", "Checking the signature...");
  let ok;
  try {
    ok = info.family === "HMAC" ? await verifyJwtHmac(input, secret, alg) : await verifyJwtPublicKey(input, secret, alg);
  } catch (e) { setError("jwtStatus", e.message || "The signature could not be checked."); return; }
  const warnings = jwtWarnings(d.header, d.payload, info.family === "HMAC" ? secret : "");
  let verdict;
  if (ok && info.family === "HMAC") verdict = "VERIFIED \u2014 the signature matches this secret, so the token is genuine for this secret.";
  else if (ok) verdict = "VERIFIED \u2014 the signature matches the public key you pasted. That only proves the holder of the matching private key signed it; it does not prove the key belongs to who you expect.";
  else verdict = "INVALID \u2014 the signature does not match " + (info.family === "HMAC" ? "this secret. The token may be fake, or the secret may be wrong." : "the public key you pasted. The token may be fake, or the key may be wrong.");
  if (warnings.length) verdict += "\n\nWarnings:\n" + warnings.map((w) => "- " + w).join("\n");
  if (outEl) outEl.textContent = verdict;
  setStatus("jwtStatus", ok ? "Done. Signature verified." : "Done. Signature does not match.");
});

/* ---------- v40: Developer 2 advanced upgrades ---------- */

function jwtAlgInfo(alg) {
  const map = {
    HS256: { family: "HMAC", hash: "SHA-256" },
    HS384: { family: "HMAC", hash: "SHA-384" },
    HS512: { family: "HMAC", hash: "SHA-512" },
    RS256: { family: "RSA", hash: "SHA-256" },
    RS384: { family: "RSA", hash: "SHA-384" },
    RS512: { family: "RSA", hash: "SHA-512" },
    ES256: { family: "EC", hash: "SHA-256", curve: "P-256" },
    ES384: { family: "EC", hash: "SHA-384", curve: "P-384" }
  };
  return map[alg] || null;
}

function jwtWarnings(header, payload, secret) {
  const warnings = [];
  const h = header || {};
  const p = payload || {};
  const alg = h.alg;
  if (!alg) warnings.push("The header has no alg value, so nobody can tell how this token was signed.");
  else if (alg === "none") warnings.push("This token uses alg \"none\", so it carries no signature and can never be trusted as verified.");
  else if (!jwtAlgInfo(alg)) warnings.push("The alg \"" + alg + "\" is not one this tool can check (HS, RS and ES families only).");
  if (h.typ && String(h.typ).toUpperCase() !== "JWT") warnings.push("The typ value is \"" + h.typ + "\", not \"JWT\", which is unusual for a JWT.");
  if (typeof h.kid === "string" && /(\.\.|['";]|\/\*|--)/.test(h.kid)) warnings.push("The kid value contains characters often used in attacks (quotes, dots or comment marks). A server that trusts kid without checking can be fooled.");
  const info = jwtAlgInfo(alg);
  if (info && info.family === "HMAC" && secret && secret.length < 16) warnings.push("The secret you pasted is short (" + secret.length + " characters). Short HMAC secrets can be guessed by brute force.");
  const nowSec = Math.floor(Date.now() / 1000);
  if (typeof p.exp !== "number") warnings.push("The payload has no exp (expiry) claim, so this token may never expire.");
  if (typeof p.iat === "number" && p.iat > nowSec + 300) warnings.push("The iat (issued at) time is in the future, which can mean a wrong clock or a made-up token.");
  const yearSec = 365 * 24 * 60 * 60;
  if (typeof p.exp === "number" && typeof p.iat === "number" && p.exp - p.iat > yearSec) warnings.push("This token lives for more than a year between iat and exp. Long-lived tokens are risky if they leak.");
  else if (typeof p.exp === "number" && typeof p.iat !== "number" && p.exp - nowSec > yearSec) warnings.push("This token expires more than a year from now. Long-lived tokens are risky if they leak.");
  return warnings;
}

function jwtBase64UrlBytes(segment) {
  let s = String(segment || "").replace(/-/g, "+").replace(/_/g, "/");
  while (s.length % 4) s += "=";
  const bin = atob(s);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

async function jwtImportPublicKey(keyText, alg) {
  const info = jwtAlgInfo(alg);
  if (!info || (info.family !== "RSA" && info.family !== "EC")) throw new Error("This tool checks RS and ES signatures with a public key, and HS signatures with a secret.");
  if (!window.crypto || !window.crypto.subtle) throw new Error("This browser does not offer WebCrypto, so the signature cannot be checked here.");
  const algorithm = info.family === "RSA"
    ? { name: "RSASSA-PKCS1-v1_5", hash: info.hash }
    : { name: "ECDSA", namedCurve: info.curve };
  const text = String(keyText || "").trim();
  try {
    if (text.charCodeAt(0) === 123) { /* starts with an opening brace: JWK JSON */
      return await window.crypto.subtle.importKey("jwk", JSON.parse(text), algorithm, false, ["verify"]);
    }
    const b64 = text.replace(/-----BEGIN [^-]+-----/g, "").replace(/-----END [^-]+-----/g, "").replace(/\s+/g, "");
    const bin = atob(b64);
    const der = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) der[i] = bin.charCodeAt(i);
    return await window.crypto.subtle.importKey("spki", der, algorithm, false, ["verify"]);
  } catch (e) {
    throw new Error("That public key could not be read. Paste a PEM public key (it starts with BEGIN PUBLIC KEY) or a JWK, matching the token alg " + alg + ".");
  }
}

async function verifyJwtPublicKey(token, keyText, alg) {
  const parts = String(token || "").trim().split(".");
  if (parts.length !== 3) throw new Error("A JWT has three parts joined by two dots. Check that you pasted the whole token.");
  const info = jwtAlgInfo(alg);
  const key = await jwtImportPublicKey(keyText, alg);
  let signature;
  try { signature = jwtBase64UrlBytes(parts[2]); }
  catch (e) { throw new Error("The signature part of this token is not valid base64url text."); }
  const verifyAlgorithm = info.family === "RSA"
    ? { name: "RSASSA-PKCS1-v1_5" }
    : { name: "ECDSA", hash: info.hash };
  return window.crypto.subtle.verify(verifyAlgorithm, key, signature, new TextEncoder().encode(parts[0] + "." + parts[1]));
}
