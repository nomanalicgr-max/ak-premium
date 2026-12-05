/* AK Premium v12 — receipt-maker (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function parseReceiptItems(text) {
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

function receiptTotals(items, taxPct) {
  const subtotal = Math.round(items.reduce((sum, it) => sum + it.amount, 0) * 100) / 100;
  const tax = Math.round(subtotal * (taxPct / 100) * 100) / 100;
  const total = Math.round((subtotal + tax) * 100) / 100;
  return { subtotal, tax, total };
}

function buildReceiptPdf(data, items, totals) {
  const JsPDF = getJsPdf();
  if (!JsPDF) return null;
  const doc = new JsPDF();
  doc.setFontSize(18); doc.text("RECEIPT", 15, 20);
  let y = 32;
  doc.setFontSize(12);
  if (data.logo) {
    try {
      const fmt = data.logo.indexOf("image/jpeg") !== -1 || data.logo.indexOf("image/jpg") !== -1 ? "JPEG" : "PNG";
      doc.addImage(data.logo, fmt, 150, 8, 45, 18);
    } catch (e) { /* a bad logo must not block the receipt */ }
  }
  doc.text("From: " + data.business, 15, y); y += 8;
  doc.text("Received from: " + data.client, 15, y); y += 8;
  if (data.number) { doc.text("Receipt no: " + data.number, 15, y); y += 8; }
  if (data.date) { doc.text("Date: " + data.date, 15, y); y += 8; }
  if (data.payment) { doc.text("Payment method: " + data.payment, 15, y); y += 8; }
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
  doc.text("Tax (" + data.tax + "%): " + totals.tax.toFixed(2), 15, y); y += 8;
  doc.setFontSize(13); doc.text("Total: " + totals.total.toFixed(2), 15, y); y += 10;
  doc.setFontSize(11);
  doc.text("Signature: ____________________", 15, y);
  return doc;
}

const receiptLogo = $("receiptLogo");
if (receiptLogo) receiptLogo.addEventListener("change", () => {
  const f = receiptLogo.files && receiptLogo.files[0];
  if (!f) { window.__receiptLogoDataUrl = null; return; }
  const reader = new FileReader();
  reader.onload = () => { window.__receiptLogoDataUrl = String(reader.result || ""); setStatus("receiptStatus", "Done. Logo added to the receipt."); };
  reader.onerror = () => { window.__receiptLogoDataUrl = null; setError("receiptStatus", "Could not read that logo file."); };
  reader.readAsDataURL(f);
});

const receiptCalcBtn = $("receiptCalcBtn");
if (receiptCalcBtn) receiptCalcBtn.addEventListener("click", () => {
  const parsed = parseReceiptItems($("receiptItems").value);
  if (parsed.error) { setStatus("receiptStatus", parsed.error); return; }
  const tax = parseFloat($("receiptTax").value);
  if (isNaN(tax) || tax < 0) { setError("receiptStatus", "Please enter a tax percentage of 0 or more."); return; }
  const totals = receiptTotals(parsed.items, tax);
  $("receiptSummary").textContent = "Items: " + parsed.items.length + "\nSubtotal: " + totals.subtotal.toFixed(2) + "\nTax (" + tax + "%): " + totals.tax.toFixed(2) + "\nTotal: " + totals.total.toFixed(2);
  setStatus("receiptStatus", "Done. Totals calculated.");
});

const receiptPdfBtn = $("receiptPdfBtn");
if (receiptPdfBtn) receiptPdfBtn.addEventListener("click", () => {
  const JsPDF = getJsPdf();
  if (!needLibrary(!!JsPDF, "jsPDF", "receiptStatus")) return;
  const business = $("receiptBusiness").value.trim();
  const client = $("receiptClient").value.trim();
  if (!business || !client) { setError("receiptStatus", "Please enter both the business name and the client name."); return; }
  const parsed = parseReceiptItems($("receiptItems").value);
  if (parsed.error) { setStatus("receiptStatus", parsed.error); return; }
  const tax = parseFloat($("receiptTax").value);
  if (isNaN(tax) || tax < 0) { setError("receiptStatus", "Please enter a tax percentage of 0 or more."); return; }
  const totals = receiptTotals(parsed.items, tax);
  let number = $("receiptNumber").value.trim();
  if (!number) {
    let seq = 1;
    try { seq = (parseInt(window.localStorage.getItem("ak-receipt-seq") || "0", 10) || 0) + 1; window.localStorage.setItem("ak-receipt-seq", String(seq)); } catch (e) { seq = 1; }
    number = "RCP-" + new Date().getFullYear() + "-" + String(seq).padStart(3, "0");
    const numEl = $("receiptNumber");
    if (numEl) numEl.value = number;
  }
  const doc = buildReceiptPdf({ business, client, number, date: $("receiptDate").value, payment: $("receiptPayment").value, tax, logo: window.__receiptLogoDataUrl || null }, parsed.items, totals);
  if (!doc) { setError("receiptStatus", "Could not start the PDF. Please reload the page and try again."); return; }
  doc.save("ak-premium-receipt-" + number.replace(/[^A-Za-z0-9-]+/g, "-") + ".pdf");
  setStatus("receiptStatus", "Done. Receipt PDF downloaded.");
});

const receiptPrintBtn = $("receiptPrintBtn");
if (receiptPrintBtn) receiptPrintBtn.addEventListener("click", () => { try { window.print(); } catch (e) { setError("receiptStatus", "Printing is not available in this browser."); } });
/* Quotation Maker handlers. */
