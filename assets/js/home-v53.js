/* AK Premium homepage v53 (blueprint 2026-12-27). Homepage only.
   Core logic is untouched: search filtering, favourites/recent
   localStorage, settings panel, theme and Urdu switch all stay in
   core.js. This file only adds the category filter tabs, the empty
   favourites tip banner, and hides Recent/Favourites while searching
   so one tool never shows twice in search results. */
(function () {
  "use strict";
  var tabs = Array.prototype.slice.call(document.querySelectorAll(".filter-tab"));
  var search = document.getElementById("heroSearch");
  var pk = document.getElementById("section-pakistan");
  var recent = document.getElementById("section-recent");
  var favs = document.getElementById("section-favourites");
  var tip = document.getElementById("favTip");
  var active = "all";
  function catsOf(tab) {
    var v = tab.getAttribute("data-cats");
    return v ? v.split(",") : null;
  }
  function favCount() {
    try {
      var v = JSON.parse(localStorage.getItem("ak-favourites") || "[]");
      return Array.isArray(v) ? v.length : 0;
    } catch (e) { return 0; }
  }
  function syncTip() {
    if (tip) tip.hidden = favCount() > 0;
  }
  function applyFilter() {
    var tab = null;
    tabs.forEach(function (t) { if (t.getAttribute("data-filter") === active) tab = t; });
    var cats = tab ? catsOf(tab) : null;
    document.querySelectorAll(".dir-cat").forEach(function (sec) {
      var show = !cats || cats.indexOf(sec.getAttribute("data-cat")) !== -1;
      sec.style.display = show ? "" : "none";
      if (show) sec.querySelectorAll(".tool-card").forEach(function (c) { c.style.display = ""; });
    });
    if (pk) pk.style.display = (!cats || cats.indexOf("pakistan") !== -1) ? "" : "none";
    var searching = search && search.value.trim() !== "";
    if (recent) recent.style.display = (!cats && !searching) ? "" : "none";
    if (favs) favs.style.display = (!cats && !searching) ? "" : "none";
    if (tip) tip.style.display = (!cats && !searching) ? "" : "none";
    syncTip();
  }
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      active = tab.getAttribute("data-filter");
      tabs.forEach(function (t) {
        var on = t === tab;
        t.classList.toggle("active", on);
        t.setAttribute("aria-pressed", on ? "true" : "false");
      });
      if (search && search.value) {
        search.value = "";
        search.dispatchEvent(new Event("input", { bubbles: true }));
      }
      applyFilter();
    });
  });
  if (search) {
    /* Registered after core's own input listener (script order), so core
       has already filtered the cards when this runs. */
    search.addEventListener("input", function () {
      var q = search.value.trim();
      if (q) {
        document.querySelectorAll(".dir-cat").forEach(function (sec) {
          var any = Array.prototype.some.call(
            sec.querySelectorAll(".tool-card"),
            function (c) { return c.style.display !== "none"; });
          sec.style.display = any ? "" : "none";
        });
        if (recent) recent.style.display = "none";
        if (favs) favs.style.display = "none";
        if (tip) tip.style.display = "none";
      } else {
        applyFilter();
        /* core may leave Recent/Favourites hidden after clearing;
           restore them when they hold cards and no tab filter is on */
        if (active === "all") {
          [recent, favs].forEach(function (sec) {
            if (sec && sec.querySelector(".tool-card")) {
              sec.hidden = false; sec.style.display = "";
            }
          });
          if (tip && favCount() === 0) { tip.hidden = false; tip.style.display = ""; }
        }
      }
    });
  }
  document.addEventListener("click", function (e) {
    if (e.target && e.target.closest && e.target.closest(".fav-btn")) {
      setTimeout(function () { syncTip(); applyFilter(); }, 0);
    }
  });
  syncTip();
  applyFilter();
})();
