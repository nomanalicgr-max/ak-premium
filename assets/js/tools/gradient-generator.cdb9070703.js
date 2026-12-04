/* AK Premium v12 — gradient-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function gradientCss(type, angle, stops) {
  const parts = stops.map((s) => s.color + " " + s.pos + "%").join(", ");
  if (type === "radial") return "radial-gradient(circle, " + parts + ")";
  return "linear-gradient(" + angle + "deg, " + parts + ")";
}

const gradType = $("gradType");
const updateGradient = () => {
  const type = $("gradType").value;
  const angle = parseInt($("gradAngle").value, 10) || 0;
  const angleLabel = $("gradAngleLabel");
  if (angleLabel) angleLabel.textContent = angle + "°";
  const stops = [{ color: $("gradColor1").value, pos: 0 }, { color: $("gradColor2").value, pos: 100 }];
  const third = $("gradThird") && $("gradThird").checked;
  const thirdRow = $("gradThirdRow");
  if (thirdRow) thirdRow.style.display = third ? "" : "none";
  if (third) {
    let pos = parseFloat($("gradPos3").value);
    if (isNaN(pos) || pos < 0 || pos > 100) pos = 50;
    stops.splice(1, 0, { color: $("gradColor3").value, pos });
  }
  const css = gradientCss(type, angle, stops);
  const preview = $("gradPreview");
  if (preview) preview.style.background = css;
  const out = $("gradCssOut");
  if (out) out.textContent = "background: " + css + ";";
};
if (gradType) {
  ["gradType", "gradAngle", "gradColor1", "gradColor2", "gradColor3", "gradPos3"].forEach((id) => {
    const el = $(id);
    /* Selects fire "change" (and range/colour inputs fire "input"); listen
       to both so the preview updates however the value changes. */
    if (el) { el.addEventListener("input", updateGradient); el.addEventListener("change", updateGradient); }
  });
  const third = $("gradThird");
  if (third) third.addEventListener("change", updateGradient);
  updateGradient();
}

const gradCopyBtn = $("gradCopyBtn");
if (gradCopyBtn) gradCopyBtn.addEventListener("click", () => {
  copyTextToClipboard($("gradCssOut").textContent, "gradStatus", "Done. CSS copied.");
});

const gradPngBtn = $("gradPngBtn");
if (gradPngBtn) gradPngBtn.addEventListener("click", () => {
  const canvas = document.createElement("canvas");
  canvas.width = 800; canvas.height = 450;
  const ctx = canvas.getContext("2d");
  if (!ctx) { setError("gradStatus", "This browser cannot draw the gradient image."); return; }
  const type = $("gradType").value;
  const angle = parseInt($("gradAngle").value, 10) || 0;
  const stops = [{ color: $("gradColor1").value, pos: 0 }, { color: $("gradColor2").value, pos: 100 }];
  if ($("gradThird") && $("gradThird").checked) {
    let pos = parseFloat($("gradPos3").value);
    if (isNaN(pos) || pos < 0 || pos > 100) pos = 50;
    stops.splice(1, 0, { color: $("gradColor3").value, pos });
  }
  let grad;
  if (type === "radial") {
    grad = ctx.createRadialGradient(400, 225, 0, 400, 225, Math.hypot(400, 225));
  } else {
    const rad = (angle * Math.PI) / 180;
    const dx = Math.sin(rad), dy = -Math.cos(rad);
    const L = 400 * Math.abs(dx) + 225 * Math.abs(dy);
    grad = ctx.createLinearGradient(400 - dx * L, 225 - dy * L, 400 + dx * L, 225 + dy * L);
  }
  if (!grad) { setError("gradStatus", "This browser cannot draw the gradient image."); return; }
  stops.forEach((s) => grad.addColorStop(s.pos / 100, s.color));
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 800, 450);
  canvasToBlob(canvas, "image/png").then((blob) => {
    if (!blob) { setError("gradStatus", "Could not make the PNG. Please try again."); return; }
    downloadBlob(blob, "ak-premium-gradient.png");
    setStatus("gradStatus", "Done. Gradient PNG downloaded.");
  });
});
/* Color Picker from Image handlers. */
