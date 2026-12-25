/* AK Premium v12 — pdf-to-text (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Remove Pages: visual picker, blank-page and text search ---------- */

const pdfTextBtn = $("pdfTextBtn");
if (pdfTextBtn) pdfTextBtn.addEventListener("click", async () => {
  const file = ($("pdfTextInput").files || [])[0];
  if (!file) { setError("pdfTextStatus", "Please select a PDF file first."); return; }
  const format = ($("pdfTextFormat") || {}).value || "txt";
  try {
    if (format === "csv") {
      const pages = await extractPdfTableItems(file, "pdfTextStatus");
      if (pages === null) return;
      const tables = detectPdfTables(pages);
      if (!tables.length) { setError("pdfTextStatus", "No tables were found in this PDF — the text has no clear rows and columns. Try the plain text format instead."); return; }
      const csv = tables.map((tb, n) => {
        const rows = tb.rows.map((row) => row.map((c) => csvCell(c ? c.text : "")).join(","));
        return ["Table " + (n + 1) + " (page " + tb.page + ")"].concat(rows).join("\n");
      }).join("\n\n");
      window.__pdfTextLast = csv;
      downloadText(csv, "ak-premium-tables.csv", "text/csv;charset=utf-8");
      setStatus("pdfTextStatus", "Done. " + tables.length + " table" + (tables.length > 1 ? "s" : "") + " downloaded as CSV — one table per block, with a header line naming the page.");
      return;
    }
    if (format === "md") {
      const layout = await extractPdfLayout(file, "pdfTextStatus");
      if (layout === null) return;
      const out = [];
      let anyText = false;
      for (const pg of layout) {
        out.push("--- Page " + pg.page + (pg.columns === 2 ? " (two columns, left first)" : "") + " ---");
        pg.lines.forEach((l) => { anyText = true; out.push(l.heading ? "# " + l.text : l.text); });
      }
      if (!anyText) { setError("pdfTextStatus", "No readable text was found in this PDF. It may be a scanned PDF — use OCR PDF first to read the pages."); return; }
      window.__pdfTextLast = out.join("\n");
      downloadText(out.join("\n"), "ak-premium-text.md", "text/markdown;charset=utf-8");
      setStatus("pdfTextStatus", "Done. Markdown file downloaded — headings are marked with # and two-column pages read left column first.");
      return;
    }
    const text = await extractPdfText(file, "pdfTextStatus");
    if (text === null) return;
    window.__pdfTextLast = text;
    downloadText(text, "ak-premium-text.txt");
    setStatus("pdfTextStatus", "Done. Text file downloaded.");
  } catch (e) { if (!setPdfError("pdfTextStatus", e)) setError("pdfTextStatus", "Could not extract text from this PDF. Scanned-image PDFs without a text layer cannot be read this way."); }
});


/* v51 pdfText AI: only the extracted text goes to /api/ai when the
   AI button is pressed, never the file. The request copy is
   duplicated per AI tool so it routes to this bundle and core
   does not grow. */

function pdfTextAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The offline mode on this page still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again later, or use the offline mode on this page.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the offline mode on this page.";
  if (code === "too_long") return "This text is too long for the free AI mode (limit 6,000 characters). Please use a shorter document, or use the offline mode on this page.";
  if (code === "too_short") return "Please extract the PDF text first, then press the AI button.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the offline mode on this page.";
  return "The AI service could not answer just now. Please try again, or use the offline mode on this page.";
}

async function pdfTextAiRequest(payload) {
  let res;
  try {
    res = await fetch("/api/ai", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  } catch (e) { return { error: "network" }; }
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  if (res.ok && data && typeof data.result === "string" && data.result) return { result: data.result };
  return { error: (data && data.error) || "ai_unavailable" };
}

const pdfTextAiBtn = $("pdfTextAiBtn");
if (pdfTextAiBtn) pdfTextAiBtn.addEventListener("click", async () => {
  let text = String(window.__pdfTextLast || "").trim();
  if (text.length < 20) { setError("pdfTextAiStatus", "Please extract the PDF text first, then press the AI button."); return; }
  const truncated = text.length > 6000;
  if (truncated) text = text.slice(0, 6000);
  pdfTextAiBtn.disabled = true;
  setStatus("pdfTextAiStatus", "Summarizing the extracted text with AI...");
  try {
    const out = await pdfTextAiRequest({ tool: "pdf-summary", text });
    if (out.error) { setError("pdfTextAiStatus", pdfTextAiErrorMessage(out.error)); return; }
    if ($("pdfTextAiOutput")) $("pdfTextAiOutput").textContent = out.result;
    if ($("pdfTextAiCopyBtn")) $("pdfTextAiCopyBtn").style.display = "";
    setStatus("pdfTextAiStatus", "Done. Summary and key points shown below." + (truncated ? " Only the first 6,000 characters were sent to AI, so the rest was not included." : ""));
  } finally { pdfTextAiBtn.disabled = false; }
});

const pdfTextAiCopyBtn = $("pdfTextAiCopyBtn");
if (pdfTextAiCopyBtn) pdfTextAiCopyBtn.addEventListener("click", () => {
  const text = ($("pdfTextAiOutput") || {}).textContent || "";
  if (!text) { setError("pdfTextAiStatus", "Use the AI button first, then copy the result."); return; }
  copyTextToClipboard(text, "pdfTextAiStatus", "Done. Result copied to clipboard.");
});
/* Shared engine: render PDF pages to images (one image per page, at
   1.5x scale, with a per-page link and one ZIP file). Used by PDF to
   Images and by the PDF to JPG and PDF to PNG landing pages. Takes no
   element ids, so it splits to core.js. */
/* Render PDF pages to images. opts: {dpi 72-300 (default 108 = the old
   1.5 scale), format "png"|"jpg"|"webp", grayscale, transparent (PNG only:
   the page is rendered without the usual white background, so pages with
   no background stay transparent), pages: "all" or a range like "1-3, 5"}.
   A single selected page downloads as one image link only, no ZIP. */
