/* AK Premium v12 — gst-vat-calculator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function gstCalc(amount, ratePct, mode, furtherTax) {
  const r2 = (n) => Math.round(n * 100) / 100;
  const rate = ratePct / 100;
  let base, tax;
  if (mode === "inclusive") { base = r2(amount / (1 + rate)); tax = r2(amount - base); }
  else { base = r2(amount); tax = r2(base * rate); }
  const further = furtherTax ? r2(base * 0.04) : 0;
  const total = r2(base + tax + further);
  return { base, tax, further, total };
}

const gstRate = $("gstRate");
if (gstRate) gstRate.addEventListener("change", () => {
  const row = $("gstCustomRow");
  if (row) row.style.display = gstRate.value === "custom" ? "" : "none";
});

const gstBtn = $("gstBtn");
if (gstBtn) gstBtn.addEventListener("click", () => {
  const amount = parseFloat($("gstAmount").value);
  if (isNaN(amount) || amount < 0) { setError("gstStatus", "Please enter an amount of 0 or more."); return; }
  const mode = $("gstMode").value;
  let rate;
  if ($("gstRate").value === "custom") {
    rate = parseFloat($("gstCustomRate").value);
    if (isNaN(rate) || rate < 0 || rate > 100) { setError("gstStatus", "Please enter a custom rate between 0 and 100."); return; }
  } else { rate = parseFloat($("gstRate").value); }
  const further = !!($("gstFurther") && $("gstFurther").checked);
  const r = gstCalc(amount, rate, mode, further);
  let out = "Rate: " + rate + "%\nBase price: " + r.base.toFixed(2) + "\nGST: " + r.tax.toFixed(2);
  if (further) out += "\nFurther tax (4%): " + r.further.toFixed(2);
  out += "\nTotal: " + r.total.toFixed(2);
  $("gstOutput").textContent = out;
  setStatus("gstStatus", "Done. GST calculated at " + rate + "%.");
});
/* Gradient Generator handlers. */
