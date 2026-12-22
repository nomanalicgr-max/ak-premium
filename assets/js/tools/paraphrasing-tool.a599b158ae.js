/* AK Premium v12 — paraphrasing-tool (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Advanced Batch 5: pdf-a, repair, compare, markdown, scan, ocr ---------- */

function paraphraseAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The basic offline rephrase below still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again tomorrow, or use the basic offline rephrase below.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the basic offline rephrase below.";
  if (code === "too_long") return "This text is too long for the free AI mode (limit 2,000 characters). Please shorten it, or use the basic offline rephrase below.";
  if (code === "too_short") return "Please paste a longer text to paraphrase.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the basic offline rephrase below.";
  return "The AI service could not answer just now. Please try again, or use the basic offline rephrase below.";
}

async function paraphraseAiRequest(payload) {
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
/* Basic offline rephrase: swap common words for synonyms from a small
   built-in list. Grammar and sentence structure do not change, and
   the page says so plainly. Capitalisation of the first letter and
   all-caps words are preserved. */
const PARAPHRASE_SYNONYMS = {
  important: "significant",
  big: "large",
  small: "tiny",
  fast: "quick",
  slow: "gradual",
  good: "great",
  bad: "poor",
  happy: "glad",
  sad: "unhappy",
  easy: "simple",
  hard: "difficult",
  difficult: "challenging",
  buy: "purchase",
  get: "obtain",
  make: "create",
  use: "utilize",
  show: "display",
  help: "assist",
  start: "begin",
  end: "finish",
  finish: "complete",
  need: "require",
  want: "wish",
  like: "enjoy",
  love: "adore",
  very: "extremely",
  really: "truly",
  often: "frequently",
  always: "constantly",
  never: "not ever",
  many: "numerous",
  much: "a great deal of",
  more: "additional",
  also: "additionally",
  but: "however",
  so: "therefore",
  because: "since",
  about: "regarding",
  around: "approximately",
  almost: "nearly",
  enough: "sufficient",
  new: "fresh",
  old: "aged",
  young: "youthful",
  strong: "powerful",
  weak: "feeble",
  rich: "wealthy",
  poor: "needy",
  cheap: "inexpensive",
  expensive: "costly",
  beautiful: "lovely",
  pretty: "attractive",
  smart: "clever",
  quick: "rapid",
  rapid: "swift",
  careful: "cautious",
  safe: "secure",
  dangerous: "risky",
  free: "complimentary",
  full: "complete",
  empty: "vacant",
  busy: "occupied",
  ready: "prepared",
  sure: "certain",
  true: "accurate",
  false: "incorrect",
  right: "correct",
  wrong: "incorrect",
  different: "distinct",
  same: "identical",
  main: "primary",
  first: "initial",
  last: "final",
  next: "following",
  other: "additional",
  people: "individuals",
  person: "individual",
  child: "youngster",
  children: "youngsters",
  thing: "item",
  things: "items",
  way: "method",
  part: "section",
  place: "location",
  idea: "concept",
  problem: "issue",
  question: "query",
  answer: "response",
  work: "task",
  job: "role",
  change: "modify",
  keep: "retain",
  give: "provide",
  take: "accept",
  find: "discover",
  tell: "inform",
  ask: "inquire",
  try: "attempt",
  leave: "depart",
  feel: "sense",
  become: "turn into",
  include: "contain",
  continue: "proceed",
  learn: "study",
  watch: "observe",
  follow: "pursue",
  stop: "halt",
  speak: "talk",
  allow: "permit",
  add: "include",
  improve: "enhance",
  increase: "raise",
  reduce: "lower",
  check: "verify",
  choose: "select"
};

function paraphraseOffline(text) {
  let changed = 0;
  const out = String(text || "").replace(/[A-Za-z]+/g, (word) => {
    const syn = PARAPHRASE_SYNONYMS[word.toLowerCase()];
    if (!syn) return word;
    changed++;
    if (word.length > 1 && word === word.toUpperCase()) return syn.toUpperCase();
    if (word[0] === word[0].toUpperCase()) return syn[0].toUpperCase() + syn.slice(1);
    return syn;
  });
  return { text: out, changed };
}

const paraphraseText = $("paraphraseText");
if (paraphraseText) paraphraseText.addEventListener("input", () => {
  const count = $("paraphraseCount");
  if (count) count.textContent = paraphraseText.value.length.toLocaleString("en-US") + " / 2,000 characters";
});
let paraphraseLastText = "";

const paraphraseAiBtn = $("paraphraseAiBtn");
if (paraphraseAiBtn) paraphraseAiBtn.addEventListener("click", async () => {
  const text = (($("paraphraseText") || {}).value || "").trim();
  if (text.length < 20) { setError("paraphraseStatus", "Please paste a longer text to paraphrase."); return; }
  if (text.length > 2000) { setError("paraphraseStatus", paraphraseAiErrorMessage("too_long")); return; }
  const mode = $("paraphraseMode") ? $("paraphraseMode").value : "standard";
  paraphraseAiBtn.disabled = true;
  setStatus("paraphraseStatus", "Paraphrasing with AI...");
  try {
    const out = await paraphraseAiRequest({ tool: "paraphrase", text, mode });
    if (out.error) { setError("paraphraseStatus", paraphraseAiErrorMessage(out.error)); return; }
    paraphraseLastText = out.result;
    $("paraphraseOutput").textContent = paraphraseLastText;
    if ($("paraphraseCopyBtn")) $("paraphraseCopyBtn").style.display = "";
    setStatus("paraphraseStatus", "Done. AI paraphrase shown above. Check names, numbers and meaning before using it.");
  } finally { paraphraseAiBtn.disabled = false; }
});

const paraphraseOfflineBtn = $("paraphraseOfflineBtn");
if (paraphraseOfflineBtn) paraphraseOfflineBtn.addEventListener("click", () => {
  const text = (($("paraphraseText") || {}).value || "").trim();
  if (text.length < 20) { setError("paraphraseStatus", "Please paste a longer text to paraphrase."); return; }
  const res = paraphraseOffline(text);
  paraphraseLastText = res.text;
  $("paraphraseOutput").textContent = paraphraseLastText;
  if ($("paraphraseCopyBtn")) $("paraphraseCopyBtn").style.display = "";
  setStatus("paraphraseStatus", res.changed
    ? "Done. Basic offline rephrase shown above (" + res.changed + " word(s) swapped in your browser). Grammar and sentence structure are unchanged, so check it before using it."
    : "Done. No words from the small offline synonym list were found, so the text is unchanged. Try the AI mode for a fuller rewrite.");
});

const paraphraseCopyBtn = $("paraphraseCopyBtn");
if (paraphraseCopyBtn) paraphraseCopyBtn.addEventListener("click", () => {
  if (!paraphraseLastText) { setError("paraphraseStatus", "Paraphrase some text first, then copy the result."); return; }
  copyTextToClipboard(paraphraseLastText, "paraphraseStatus", "Done. Result copied to clipboard.");
});

const paraphraseClearBtn = $("paraphraseClearBtn");
if (paraphraseClearBtn) paraphraseClearBtn.addEventListener("click", () => {
  if ($("paraphraseText")) $("paraphraseText").value = "";
  if ($("paraphraseCount")) $("paraphraseCount").textContent = "0 / 2,000 characters";
  if ($("paraphraseOutput")) $("paraphraseOutput").textContent = "";
  if ($("paraphraseCopyBtn")) $("paraphraseCopyBtn").style.display = "none";
  paraphraseLastText = "";
  setStatus("paraphraseStatus", "");
});

/* v46 Grammar Checker: AI mode via /api/ai (Gemini proxy), plus a
   basic offline issue check that runs fully in the browser.
   Only pasted text is sent, and only when the AI button is pressed.
   The request helper is duplicated per AI tool so each copy routes
   to its own tool bundle and core does not grow. */
