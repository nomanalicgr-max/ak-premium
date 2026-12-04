/* AK Premium v12 — random-number-generator (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function randomNumbers(min, max, count, unique, sorted, randFn) {
  const rnd = randFn || Math.random;
  const out = [];
  if (unique) {
    const span = max - min + 1;
    if (count > span) return { error: "Cannot make " + count + " unique numbers from " + min + " to " + max + ": only " + span + " exist." };
    const seen = new Set();
    while (out.length < count) {
      const n = min + Math.floor(rnd() * span);
      if (!seen.has(n)) { seen.add(n); out.push(n); }
    }
  } else {
    for (let i = 0; i < count; i++) out.push(min + Math.floor(rnd() * (max - min + 1)));
  }
  if (sorted) out.sort((a, b) => a - b);
  return { numbers: out };
}

const rndBtn = $("rndBtn");
if (rndBtn) rndBtn.addEventListener("click", () => {
  const min = parseInt($("rndMin").value, 10);
  const max = parseInt($("rndMax").value, 10);
  const count = parseInt($("rndCount").value, 10);
  if (isNaN(min) || isNaN(max) || isNaN(count)) { setError("rndStatus", "Please type whole numbers for the range and the count."); return; }
  if (min > max) { setError("rndStatus", "The smallest number must not be bigger than the largest number."); return; }
  if (count < 1 || count > 1000) { setError("rndStatus", "Please ask for between 1 and 1,000 numbers."); return; }
  const res = randomNumbers(min, max, count, !!($("rndUnique") && $("rndUnique").checked), !!($("rndSort") && $("rndSort").checked));
  if (res.error) { setStatus("rndStatus", res.error); return; }
  window.__rndNumbers = res.numbers;
  $("rndOutput").textContent = res.numbers.join(", ");
  setStatus("rndStatus", "Done. " + res.numbers.length + " random number" + (res.numbers.length === 1 ? "" : "s") + " generated.");
});

const rndCopyBtn = $("rndCopyBtn");
if (rndCopyBtn) rndCopyBtn.addEventListener("click", () => {
  if (!window.__rndNumbers || !window.__rndNumbers.length) { setError("rndStatus", "Generate the numbers first."); return; }
  copyTextToClipboard(window.__rndNumbers.join(", "), "rndStatus", "Done. Numbers copied.");
});

const rndDownloadBtn = $("rndDownloadBtn");
if (rndDownloadBtn) rndDownloadBtn.addEventListener("click", () => {
  if (!window.__rndNumbers || !window.__rndNumbers.length) { setError("rndStatus", "Generate the numbers first."); return; }
  downloadText(window.__rndNumbers.join("\n"), "ak-premium-random-numbers.txt", "text/plain;charset=utf-8");
  setStatus("rndStatus", "Done. Numbers downloaded as a text file.");
});
/* Stopwatch Timer handlers. */
