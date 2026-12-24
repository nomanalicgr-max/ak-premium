/* AK Premium v12 — formula-explainer (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Excel Automation Engine ---------- */

function explainFormula(input) {
  const formula = input.trim();
  if (!formula.startsWith("=")) return "AK Premium — Formula Explainer\n\nPlease paste a formula that starts with =. Example: =IF(A1>10, SUM(B1:B5), 0)";
  const fns = Array.from(formula.matchAll(/([A-Za-z][A-Za-z0-9.]*)\s*\(/g)).map((m) => m[1].toUpperCase());
  const uniqueFns = [...new Set(fns)];
  let out = "AK Premium — Formula Explainer\nFormula: " + formula + "\n\nFunctions found: " + (uniqueFns.join(", ") || "none") + "\n\n";
  uniqueFns.forEach((fn) => { out += fn + ": " + (functionHelp[fn] || "This function is not in the AK Premium explanation dictionary yet. Check Excel help for its exact arguments.") + "\n"; });
  out += "\nPlain-language reading: this formula starts with = and evaluates from the innermost function outward. Replace the cell references with your own ranges before using it, and test it on a copy of your data first.";
  return out;
}
/* 60-function explanation dictionary (v41). The table sits AFTER
   explainFormula on purpose: a plain const table is not a splitter
   anchor, so it rides inside the preceding anchor's chunk. Placed here
   it travels with explainFormula into the formula-explainer bundle;
   above the function it would ride generateFormula's chunk into core
   and break the homepage gzip budget. Do not move it. */
const functionHelp = {
  /* Math & stats */
  SUM: "Adds all numbers in a range. Example: =SUM(A1:A10)",
  SUMIF: "Adds only the cells that meet one condition. Example: =SUMIF(B:B,\"Shirts\",C:C)",
  SUMIFS: "Adds only the cells that meet several conditions at once. Example: =SUMIFS(C:C,B:B,\"Shirts\",A:A,\"Jan\")",
  AVERAGE: "Average of the numbers in a range. Example: =AVERAGE(A1:A10)",
  AVERAGEIF: "Average of only the cells that meet one condition. Example: =AVERAGEIF(B:B,\"Online\",C:C)",
  COUNT: "Counts how many cells hold numbers. Example: =COUNT(A1:A100)",
  COUNTA: "Counts how many cells are not empty. Example: =COUNTA(A1:A100)",
  COUNTIF: "Counts cells that meet one condition. Example: =COUNTIF(B:B,\"Sold\")",
  COUNTIFS: "Counts cells that meet several conditions at once. Example: =COUNTIFS(B:B,\"Sold\",C:C,\">1000\")",
  MAX: "Largest number in a range. Example: =MAX(A1:A10)",
  MIN: "Smallest number in a range. Example: =MIN(A1:A10)",
  ROUND: "Rounds a number to the digits you choose. Example: =ROUND(123.456,2) → 123.46",
  /* Lookup & reference */
  VLOOKUP: "Finds a value in the first column of a table and returns a value from the same row. Example: =VLOOKUP(\"SKU-101\",A2:D100,3,FALSE)",
  XLOOKUP: "Modern lookup: finds a value and returns the matching value, works left or right, no column number needed. Example: =XLOOKUP(\"SKU-101\",A:A,C:C)",
  INDEX: "Returns the value at a given row and column of a range. Example: =INDEX(A2:D100,5,3)",
  MATCH: "Returns the position of a value inside a range. Example: =MATCH(\"SKU-101\",A:A,0)",
  XMATCH: "Modern MATCH: finds a value's position, with search direction and match mode. Example: =XMATCH(\"SKU-101\",A:A,0,1)",
  CHOOSE: "Picks one value from a list by its number. Example: =CHOOSE(2,\"Jan\",\"Feb\",\"Mar\") → Feb",
  INDIRECT: "Turns text into a real cell reference. Example: =INDIRECT(\"A\"&B1)",
  OFFSET: "Returns a range shifted by rows and columns from a starting cell. Example: =OFFSET(A1,2,0,1,1)",
  /* Text */
  TEXT: "Formats a number or date as text in the pattern you give. Example: =TEXT(A1,\"dd-mmm-yyyy\")",
  LEN: "Counts the characters in a cell, spaces included. Example: =LEN(\"Shirts \") → 7",
  LEFT: "Takes characters from the start of a text. Example: =LEFT(\"SKU-101\",3) → SKU",
  RIGHT: "Takes characters from the end of a text. Example: =RIGHT(\"SKU-101\",3) → 101",
  MID: "Takes characters from the middle of a text. Example: =MID(\"SKU-101\",5,3) → 101",
  FIND: "Finds where one text starts inside another (case-sensitive). Example: =FIND(\"-\",A1)",
  SEARCH: "Finds where one text starts inside another (not case-sensitive, wildcards allowed). Example: =SEARCH(\"shirt\",A1)",
  CONCAT: "Joins several texts into one. Example: =CONCAT(A1,\"-\",B1)",
  TEXTJOIN: "Joins texts with a separator you choose, skipping empty cells if asked. Example: =TEXTJOIN(\", \",TRUE,A1:A5)",
  TRIM: "Removes extra spaces, keeping single spaces between words. Example: =TRIM(\"  Cotton   Shirts \")",
  /* Date & time */
  TODAY: "Today's date, updates every day. Example: =TODAY()",
  DATE: "Builds a date from year, month and day. Example: =DATE(2026,11,21)",
  YEAR: "The year from a date. Example: =YEAR(A1) → 2026",
  MONTH: "The month number from a date. Example: =MONTH(A1) → 11",
  DAY: "The day of the month from a date. Example: =DAY(A1) → 21",
  EOMONTH: "Last day of the month, months ahead or behind. Example: =EOMONTH(A1,1)",
  DATEDIF: "Difference between two dates in days, months or years. Example: =DATEDIF(A1,B1,\"d\")",
  NETWORKDAYS: "Working days between two dates, weekends excluded. Example: =NETWORKDAYS(A1,B1)",
  /* Logical */
  IF: "Returns one value if a test is true, another if false. Example: =IF(A1>1000,\"High\",\"Low\")",
  IFS: "Checks several tests in order and returns the first match. Example: =IFS(A1>1000,\"High\",A1>500,\"Medium\",TRUE,\"Low\")",
  AND: "TRUE only if every test is true. Example: =AND(A1>0,B1>0)",
  OR: "TRUE if any test is true. Example: =OR(A1=\"Lahore\",A1=\"Karachi\")",
  IFERROR: "Shows your own value instead of an error. Example: =IFERROR(VLOOKUP(...),\"Not found\")",
  IFNA: "Shows your own value only for a #N/A error. Example: =IFNA(XLOOKUP(...),\"No match\")",
  SWITCH: "Matches a value against a list and returns the matching result. Example: =SWITCH(A1,1,\"Jan\",2,\"Feb\",\"Other\")",
  /* Dynamic arrays */
  FILTER: "Returns only the rows that meet your condition, spilling into nearby cells. Example: =FILTER(A2:C100,B2:B100=\"Online\")",
  SORT: "Returns a range sorted by a column you choose. Example: =SORT(A2:C100,2,-1)",
  UNIQUE: "Returns each distinct value once, removing duplicates. Example: =UNIQUE(A2:A100)",
  SEQUENCE: "Creates a list of numbers in order. Example: =SEQUENCE(10) → 1 to 10",
  LET: "Names a value once and reuses it inside the formula, so it stays readable. Example: =LET(x,A1*2,x+10)",
  LAMBDA: "Defines your own reusable function inside a formula. Example: =LAMBDA(x,x*2)(5) → 10",
  TAKE: "Takes the first or last rows/columns of a range. Example: =TAKE(A2:C100,5)",
  DROP: "Drops the first or last rows/columns of a range. Example: =DROP(A2:C100,1)",
  /* Financial */
  PMT: "Monthly payment for a loan at a fixed rate. Example: =PMT(12%/12,36,-100000)",
  FV: "Future value of an investment with regular payments. Example: =FV(8%/12,60,-5000)",
  PV: "Present value of a future amount or a series of payments. Example: =PV(8%/12,60,-5000)",
  NPV: "Net present value of a series of future cash flows. Example: =NPV(10%,B2:B6)",
  IRR: "Interest rate that makes an investment's net present value zero. Example: =IRR(B2:B6)",
  RATE: "Interest rate per period for a loan or investment. Example: =RATE(36,-5000,100000)",
  NPER: "Number of periods needed to pay off a loan or reach a goal. Example: =NPER(12%/12,-5000,100000)"
};

/* ---------- v4: standalone Formula Explainer page ---------- */

(function initExplainerPage() {
  const btn = $("explainerBtn"); if (!btn) return;
  btn.addEventListener("click", () => {
    const input = ($("explainerInput") || {}).value || "";
    if (!input.trim()) { setError("explainerStatus", "Please paste a formula starting with = first."); return; }
    const out = $("explainerOutput");
    if (out) out.textContent = explainFormula(input);
    setStatus("explainerStatus", "Done.");
  });
})();


/* v50 Formula Explainer AI: only the pasted formula goes to
   /api/ai (OpenRouter free models) when the AI button is pressed.
   The offline dictionary explanation stays in the browser. The
   request copy is duplicated per AI tool so it routes to this
   bundle and core does not grow. */

function explainerAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The offline explanation above still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again later, or use the offline mode on this page.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the offline mode on this page.";
  if (code === "too_long") return "This formula is too long for the free AI mode (limit 1,000 characters). Please shorten it, or use the offline explanation above.";
  if (code === "too_short") return "Please paste a formula first, then press the AI button.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the offline mode on this page.";
  return "The AI service could not answer just now. Please try again, or use the offline mode on this page.";
}

async function explainerAiRequest(payload) {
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

const explainerAiBtn = $("explainerAiBtn");
if (explainerAiBtn) explainerAiBtn.addEventListener("click", async () => {
  const text = (($("explainerInput") || {}).value || "").trim();
  if (text.length < 5) { setError("explainerAiStatus", "Please paste a formula first, then press the AI button."); return; }
  if (text.length > 1000) { setError("explainerAiStatus", explainerAiErrorMessage("too_long")); return; }
  explainerAiBtn.disabled = true;
  setStatus("explainerAiStatus", "Explaining your formula with AI...");
  try {
    const out = await explainerAiRequest({ tool: "formula-explain", text });
    if (out.error) { setError("explainerAiStatus", explainerAiErrorMessage(out.error)); return; }
    if ($("explainerAiOutput")) $("explainerAiOutput").textContent = out.result;
    if ($("explainerAiCopyBtn")) $("explainerAiCopyBtn").style.display = "";
    setStatus("explainerAiStatus", "Done. Step by step explanation shown above. Test the formula on a copy of your data.");
  } finally { explainerAiBtn.disabled = false; }
});

const explainerAiCopyBtn = $("explainerAiCopyBtn");
if (explainerAiCopyBtn) explainerAiCopyBtn.addEventListener("click", () => {
  const text = ($("explainerAiOutput") || {}).textContent || "";
  if (!text) { setError("explainerAiStatus", "Explain a formula first, then copy the result."); return; }
  copyTextToClipboard(text, "explainerAiStatus", "Done. Result copied to clipboard.");
});
/* v4 tool pages: each tool page embeds exactly one workspace, and the
   v3 CSS hides .workspace-tool until it gains .active (which only
   happened on homepage card clicks). A tool page has no cards and no
   #tool- hash, so without this the tool area stays an empty white box.
   Activate the single workspace on any /tools/ page. */
