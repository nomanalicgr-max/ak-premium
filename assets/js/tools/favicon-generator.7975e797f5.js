/* AK Premium v12 — favicon-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function faviconPackIco(parts) {
  const n = parts.length;
  const header = 6 + n * 16;
  let total = header;
  for (let i = 0; i < n; i++) total += parts[i].bytes.length;
  const buf = new Uint8Array(total), dv = new DataView(buf.buffer);
  dv.setUint16(0, 0, true); dv.setUint16(2, 1, true); dv.setUint16(4, n, true);
  let off = header;
  for (let i = 0; i < n; i++) {
    const p = parts[i], e = 6 + i * 16;
    buf[e] = p.size >= 256 ? 0 : p.size; buf[e + 1] = p.size >= 256 ? 0 : p.size;
    buf[e + 2] = 0; buf[e + 3] = 0;
    dv.setUint16(e + 4, 1, true); dv.setUint16(e + 6, 32, true);
    dv.setUint32(e + 8, p.bytes.length, true); dv.setUint32(e + 12, off, true);
    buf.set(p.bytes, off); off += p.bytes.length;
  }
  return new Blob([buf], { type: "image/x-icon" });
}

const favFile = $("favFile");
const drawFavSize = (size) => {
  const canvas = document.createElement("canvas");
  canvas.width = size; canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) return Promise.resolve(null);
  ctx.drawImage(window.__favImg, 0, 0, size, size);
  return canvasToBlob(canvas, "image/png");
};
if (favFile) favFile.addEventListener("change", () => {
  const f = favFile.files && favFile.files[0];
  if (!f) return;
  loadImageFromFile(f).then((img) => {
    window.__favImg = img;
    [16, 32, 48].forEach((size) => {
      const cv = $("favPrev" + size);
      if (!cv) return;
      const ctx = cv.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(img, 0, 0, size, size);
    });
    setStatus("favStatus", "Done. Logo loaded. Check the previews, then download.");
  }).catch(() => { setError("favStatus", "Could not read that logo. Try a PNG or JPG file."); });
});

const favIcoBtn = $("favIcoBtn");
if (favIcoBtn) favIcoBtn.addEventListener("click", async () => {
  if (!window.__favImg) { setError("favStatus", "Choose a logo first."); return; }
  const parts = [];
  for (const size of [16, 32, 48]) {
    const blob = await drawFavSize(size);
    if (!blob) { setError("favStatus", "Could not make the " + size + " pixel icon. Please try again."); return; }
    const bytes = new Uint8Array(await blob.arrayBuffer());
    parts.push({ size, bytes });
  }
  const ico = faviconPackIco(parts);
  downloadBlob(ico, "favicon.ico");
  setStatus("favStatus", "Done. favicon.ico downloaded (16, 32 and 48 pixels).");
});

const favPngBtn = $("favPngBtn");
if (favPngBtn) favPngBtn.addEventListener("click", async () => {
  if (!window.__favImg) { setError("favStatus", "Choose a logo first."); return; }
  if (!needLibrary(!!window.JSZip, "JSZip", "favStatus")) return;
  const zip = new window.JSZip();
  for (const size of [16, 32, 48, 180]) {
    const blob = await drawFavSize(size);
    if (!blob) { setError("favStatus", "Could not make the " + size + " pixel icon. Please try again."); return; }
    zip.file(size === 180 ? "apple-touch-icon.png" : "favicon-" + size + "x" + size + ".png", blob);
  }
  const out = await zip.generateAsync({ type: "blob" });
  downloadBlob(out, "ak-premium-favicons.zip");
  setStatus("favStatus", "Done. Favicon PNGs downloaded as a ZIP.");
});
/* Random Number Generator handlers. */
