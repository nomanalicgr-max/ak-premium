/* AK Premium v12 — quotation-maker (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function parseQuoteItems(text) {
  const lines = String(text || "").split("\n").map((s) => s.trim()).filter(Boolean);
  if (!lines.length) return { error: "Please add at least one item, one per line as: Item name, quantity, price." };
  const items = [];
  for (const line of lines) {
    const parts = line.split(",").map((s) => s.trim());
    if (parts.length !== 3 || !parts[0]) return { error: "Invalid item line: \"" + line + "\". Use: Item name, quantity, price." };
    const qty = parseFloat(parts[1]);
    const price = parseFloat(parts[2]);
    if (isNaN(qty) || qty <= 0 || isNaN(price) || price < 0) return { error: "Invalid quantity or price in line: \"" + line + "\"." };
    const amount = Math.round(qty * price * 100) / 100;
    items.push({ name: parts[0], qty, price, amount });
  }
  return { items };
}

function quoteTotals(items, discPct, taxPct) {
  const subtotal = Math.round(items.reduce((sum, it) => sum + it.amount, 0) * 100) / 100;
  const discount = Math.round(subtotal * (discPct / 100) * 100) / 100;
  const afterDisc = Math.round((subtotal - discount) * 100) / 100;
  const tax = Math.round(afterDisc * (taxPct / 100) * 100) / 100;
  const total = Math.round((afterDisc + tax) * 100) / 100;
  return { subtotal, discount, tax, total };
}

function buildQuotePdf(data, items, totals) {
  const JsPDF = getJsPdf();
  if (!JsPDF) return null;
  const doc = new JsPDF();
  doc.setFontSize(18); doc.text("QUOTATION", 15, 20);
  let y = 32;
  doc.setFontSize(12);
  if (data.logo) {
    try {
      const fmt = data.logo.indexOf("image/jpeg") !== -1 || data.logo.indexOf("image/jpg") !== -1 ? "JPEG" : "PNG";
      doc.addImage(data.logo, fmt, 150, 8, 45, 18);
    } catch (e) { /* a bad logo must not block the quotation */ }
  }
  doc.text("From: " + data.business, 15, y); y += 8;
  doc.text("To: " + data.client, 15, y); y += 8;
  if (data.number) { doc.text("Quotation no: " + data.number, 15, y); y += 8; }
  if (data.date) { doc.text("Date: " + data.date, 15, y); y += 8; }
  /* Valid-until is formatted from local date parts, never toISOString:
     a typed date of 2026-12-04 at 00:00 in Asia/Karachi is 2026-12-03
     in UTC, and toISOString would print the wrong day (v27 lesson). */
  if (data.date && data.validDays > 0) {
    const d = new Date(data.date + "T00:00:00");
    if (!isNaN(d.getTime())) {
      d.setDate(d.getDate() + data.validDays);
      const pad2 = (n) => String(n).padStart(2, "0");
      doc.text("Valid until: " + d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()), 15, y); y += 8;
    }
  }
  y += 4;
  doc.setFontSize(11);
  doc.text("Item", 15, y); doc.text("Qty", 100, y); doc.text("Price", 125, y); doc.text("Amount", 165, y);
  y += 2; doc.line(15, y, 195, y); y += 6;
  items.forEach((it) => {
    if (y > 260) { doc.addPage(); y = 20; }
    const nameLines = doc.splitTextToSize(it.name, 80);
    doc.text(nameLines, 15, y);
    doc.text(String(it.qty), 100, y);
    doc.text(fmtTrim(it.price), 125, y);
    doc.text(it.amount.toFixed(2), 165, y);
    y += 7 * nameLines.length;
  });
  if (y > 240) { doc.addPage(); y = 20; }
  y += 4;
  doc.text("Subtotal: " + totals.subtotal.toFixed(2), 15, y); y += 8;
  if (totals.discount > 0) { doc.text("Discount (" + data.discount + "%): -" + totals.discount.toFixed(2), 15, y); y += 8; }
  doc.text("Tax (" + data.tax + "%): " + totals.tax.toFixed(2), 15, y); y += 8;
  doc.setFontSize(13); doc.text("Total: " + totals.total.toFixed(2), 15, y); y += 10;
  doc.setFontSize(11);
  if (data.terms) { const termLines = doc.splitTextToSize("Terms: " + data.terms, 180); doc.text(termLines, 15, y); }
  return doc;
}

const quoteLogo = $("quoteLogo");
if (quoteLogo) quoteLogo.addEventListener("change", () => {
  const f = quoteLogo.files && quoteLogo.files[0];
  if (!f) { window.__quoteLogoDataUrl = null; return; }
  const reader = new FileReader();
  reader.onload = () => { window.__quoteLogoDataUrl = String(reader.result || ""); setStatus("quoteStatus", "Done. Logo added to the quotation."); };
  reader.onerror = () => { window.__quoteLogoDataUrl = null; setError("quoteStatus", "Could not read that logo file."); };
  reader.readAsDataURL(f);
});

const quoteCalcBtn = $("quoteCalcBtn");
if (quoteCalcBtn) quoteCalcBtn.addEventListener("click", () => {
  const parsed = parseQuoteItems($("quoteItems").value);
  if (parsed.error) { setStatus("quoteStatus", parsed.error); return; }
  const disc = parseFloat($("quoteDiscount").value);
  const tax = parseFloat($("quoteTax").value);
  if (isNaN(disc) || disc < 0 || disc > 100) { setError("quoteStatus", "Please enter a discount between 0 and 100."); return; }
  if (isNaN(tax) || tax < 0) { setError("quoteStatus", "Please enter a tax percentage of 0 or more."); return; }
  const totals = quoteTotals(parsed.items, disc, tax);
  $("quoteSummary").textContent = "Items: " + parsed.items.length + "\nSubtotal: " + totals.subtotal.toFixed(2) + "\nDiscount (" + disc + "%): -" + totals.discount.toFixed(2) + "\nTax (" + tax + "%): " + totals.tax.toFixed(2) + "\nTotal: " + totals.total.toFixed(2);
  setStatus("quoteStatus", "Done. Totals calculated.");
});

const quotePdfBtn = $("quotePdfBtn");
if (quotePdfBtn) quotePdfBtn.addEventListener("click", () => {
  const JsPDF = getJsPdf();
  if (!needLibrary(!!JsPDF, "jsPDF", "quoteStatus")) return;
  const business = $("quoteBusiness").value.trim();
  const client = $("quoteClient").value.trim();
  if (!business || !client) { setError("quoteStatus", "Please enter both the business name and the client name."); return; }
  const parsed = parseQuoteItems($("quoteItems").value);
  if (parsed.error) { setStatus("quoteStatus", parsed.error); return; }
  const disc = parseFloat($("quoteDiscount").value);
  const tax = parseFloat($("quoteTax").value);
  if (isNaN(disc) || disc < 0 || disc > 100) { setError("quoteStatus", "Please enter a discount between 0 and 100."); return; }
  if (isNaN(tax) || tax < 0) { setError("quoteStatus", "Please enter a tax percentage of 0 or more."); return; }
  const totals = quoteTotals(parsed.items, disc, tax);
  let number = $("quoteNumber").value.trim();
  if (!number) {
    let seq = 1;
    try { seq = (parseInt(window.localStorage.getItem("ak-quote-seq") || "0", 10) || 0) + 1; window.localStorage.setItem("ak-quote-seq", String(seq)); } catch (e) { seq = 1; }
    number = "QT-" + new Date().getFullYear() + "-" + String(seq).padStart(3, "0");
    const numEl = $("quoteNumber");
    if (numEl) numEl.value = number;
  }
  const validDays = parseInt($("quoteValid").value, 10) || 0;
  const doc = buildQuotePdf({ business, client, number, date: $("quoteDate").value, validDays, discount: disc, tax, terms: $("quoteTerms").value.trim(), logo: window.__quoteLogoDataUrl || null }, parsed.items, totals);
  if (!doc) { setError("quoteStatus", "Could not start the PDF. Please reload the page and try again."); return; }
  doc.save("ak-premium-quotation-" + number.replace(/[^A-Za-z0-9-]+/g, "-") + ".pdf");
  setStatus("quoteStatus", "Done. Quotation PDF downloaded.");
});
/* GST VAT Calculator handlers. */
