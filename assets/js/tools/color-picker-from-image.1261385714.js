/* AK Premium v12 — color-picker-from-image (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function rgbToHexStr(r, g, b) {
  const h = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0");
  return "#" + h(r) + h(g) + h(b);
}

const cpFile = $("cpFile");
if (cpFile) cpFile.addEventListener("change", () => {
  const f = cpFile.files && cpFile.files[0];
  if (!f) return;
  loadImageFromFile(f).then((img) => {
    const canvas = $("cpCanvas");
    const ctx = canvas.getContext("2d");
    if (!ctx) { setError("cpStatus", "This browser cannot draw the photo."); return; }
    const scale = Math.min(1, 640 / img.naturalWidth);
    canvas.width = Math.round(img.naturalWidth * scale);
    canvas.height = Math.round(img.naturalHeight * scale);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    window.__cpImgW = canvas.width;
    window.__cpImgH = canvas.height;
    setStatus("cpStatus", "Done. Photo loaded. Click anywhere on it to pick a colour.");
  }).catch(() => { setError("cpStatus", "Could not read that photo. Try a PNG or JPG file."); });
});

const cpCanvas = $("cpCanvas");
if (cpCanvas) cpCanvas.addEventListener("click", (e) => {
  const canvas = $("cpCanvas");
  const ctx = canvas.getContext("2d");
  if (!ctx) { setError("cpStatus", "This browser cannot read the photo."); return; }
  const rect = canvas.getBoundingClientRect();
  const sx = rect.width ? canvas.width / rect.width : 1;
  const sy = rect.height ? canvas.height / rect.height : 1;
  const x = Math.floor((e.clientX - rect.left) * sx);
  const y = Math.floor((e.clientY - rect.top) * sy);
  if (x < 0 || y < 0 || x >= canvas.width || y >= canvas.height) return;
  const px = ctx.getImageData(x, y, 1, 1).data;
  const hex = rgbToHexStr(px[0], px[1], px[2]);
  const hsl = hexToHsl(hex);
  window.__cpHex = hex;
  const sw = $("cpPreview");
  if (sw) { sw.style.background = hex; sw.style.border = "1px solid #888"; }
  $("cpValues").textContent = "Hex: " + hex + "\nRGB: " + px[0] + ", " + px[1] + ", " + px[2] + "\nHSL: " + hsl.h + ", " + hsl.s + "%, " + hsl.l + "%";
  const list = $("cpPicked");
  if (list) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.textContent = hex;
    chip.style.background = hex;
    chip.style.minHeight = "32px";
    chip.style.margin = "2px";
    chip.style.padding = "2px 6px";
    chip.style.color = hsl.l > 60 ? "#111" : "#fff";
    chip.addEventListener("click", () => { copyTextToClipboard(hex, "cpStatus", "Done. " + hex + " copied."); });
    list.appendChild(chip);
    while (list.children.length > 12) list.removeChild(list.firstChild);
  }
  setStatus("cpStatus", "Done. Picked " + hex + ".");
});

const cpCopyBtn = $("cpCopyBtn");
if (cpCopyBtn) cpCopyBtn.addEventListener("click", () => {
  if (!window.__cpHex) { setError("cpStatus", "Click the photo first to pick a colour."); return; }
  copyTextToClipboard(window.__cpHex, "cpStatus", "Done. " + window.__cpHex + " copied.");
});
/* Favicon Generator handlers. */
