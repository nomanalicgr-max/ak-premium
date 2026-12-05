/* AK Premium v12 — stopwatch-timer (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- v37: Task 4 — thin categories (Business, Design, Everyday) ---------- */

function swFormat(ms) {
  const total = Math.max(0, Math.floor(ms / 100));
  const tenths = total % 10;
  const secs = Math.floor(total / 10);
  const m = Math.floor(secs / 60);
  const s = secs % 60;
  return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0") + "." + tenths;
}

function swBeep() {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    const ctx = new AC();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain); gain.connect(ctx.destination);
    osc.frequency.value = 880;
    osc.start();
    osc.stop(ctx.currentTime + 0.5);
    return true;
  } catch (e) { return false; }
}
/* Receipt Maker handlers. */

const swStartBtn = $("swStartBtn");
let swStartAt = 0, swElapsed = 0, swTimerId = null, swLapCount = 0;
const swTick = () => {
  $("swDisplay").textContent = swFormat(swElapsed + (Date.now() - swStartAt));
};
if (swStartBtn) swStartBtn.addEventListener("click", () => {
  if (swTimerId) {
    clearInterval(swTimerId); swTimerId = null;
    swElapsed += Date.now() - swStartAt;
    swStartBtn.textContent = "Start";
    setStatus("swStatus", "Stopwatch paused at " + swFormat(swElapsed) + ".");
  } else {
    swStartAt = Date.now();
    swTimerId = setInterval(swTick, 100);
    swStartBtn.textContent = "Stop";
    setStatus("swStatus", "Stopwatch running.");
  }
});

const swLapBtn = $("swLapBtn");
if (swLapBtn) swLapBtn.addEventListener("click", () => {
  if (!swTimerId && swElapsed === 0) { setError("swStatus", "Start the stopwatch first."); return; }
  const now = swElapsed + (swTimerId ? Date.now() - swStartAt : 0);
  swLapCount += 1;
  const laps = $("swLaps");
  if (swLapCount === 1) laps.textContent = "";
  laps.textContent += (laps.textContent ? "\n" : "") + "Lap " + swLapCount + ": " + swFormat(now);
  setStatus("swStatus", "Done. Lap " + swLapCount + " recorded at " + swFormat(now) + ".");
});

const swResetBtn = $("swResetBtn");
if (swResetBtn) swResetBtn.addEventListener("click", () => {
  if (swTimerId) { clearInterval(swTimerId); swTimerId = null; }
  swStartAt = 0; swElapsed = 0; swLapCount = 0;
  $("swDisplay").textContent = swFormat(0);
  $("swLaps").textContent = "Laps will appear here.";
  if (swStartBtn) swStartBtn.textContent = "Start";
  setStatus("swStatus", "Stopwatch reset.");
});

const tmStartBtn = $("tmStartBtn");
let tmRemaining = 0, tmTimerId = null;
const tmTick = () => {
  tmRemaining -= 100;
  if (tmRemaining <= 0) {
    tmRemaining = 0;
    if (tmTimerId) { clearInterval(tmTimerId); tmTimerId = null; }
    $("tmDisplay").textContent = "00:00";
    swBeep();
    setStatus("swStatus", "Time is up.");
    if (tmStartBtn) tmStartBtn.textContent = "Start Timer";
    return;
  }
  const secs = Math.ceil(tmRemaining / 1000);
  $("tmDisplay").textContent = String(Math.floor(secs / 60)).padStart(2, "0") + ":" + String(secs % 60).padStart(2, "0");
};
if (tmStartBtn) tmStartBtn.addEventListener("click", () => {
  if (tmTimerId) return;
  const mins = parseFloat($("tmMinutes").value);
  const secs = parseFloat($("tmSeconds").value);
  const total = (isNaN(mins) ? 0 : mins) * 60 + (isNaN(secs) ? 0 : secs);
  if (total <= 0) { setError("swStatus", "Please set a timer of more than 0 seconds."); return; }
  tmRemaining = Math.round(total * 1000);
  tmStartBtn.textContent = "Running...";
  tmTimerId = setInterval(tmTick, 100);
  setStatus("swStatus", "Timer running.");
});

const tmPauseBtn = $("tmPauseBtn");
if (tmPauseBtn) tmPauseBtn.addEventListener("click", () => {
  if (!tmTimerId) return;
  clearInterval(tmTimerId); tmTimerId = null;
  if (tmStartBtn) tmStartBtn.textContent = "Start Timer";
  setStatus("swStatus", "Timer paused.");
});

const tmResetBtn = $("tmResetBtn");
if (tmResetBtn) tmResetBtn.addEventListener("click", () => {
  if (tmTimerId) { clearInterval(tmTimerId); tmTimerId = null; }
  const mins = parseFloat($("tmMinutes").value) || 0;
  const secs = parseFloat($("tmSeconds").value) || 0;
  tmRemaining = 0;
  const total = Math.round(mins * 60 + secs);
  $("tmDisplay").textContent = String(Math.floor(total / 60)).padStart(2, "0") + ":" + String(total % 60).padStart(2, "0");
  if (tmStartBtn) tmStartBtn.textContent = "Start Timer";
  setStatus("swStatus", "Timer reset.");
});
