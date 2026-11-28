/*
 * Cohort filter and the Cohorts matrix toggle. Bundled by qdpx-to-website (build_site.py --cohorts).
 *
 *   .cohort-filter button[data-cohort]   shows one cohort: every [data-cohort-group] whose value differs
 *                                        is hidden. data-cohort="" shows all. The choice is kept in the
 *                                        address as ?cohort=KEY, so a matrix cell can link straight to it.
 *   .matrix-controls button[data-measure] switches the matrix between participants (p) and codings (c).
 */
(function () {
  "use strict";
  var bar = document.querySelector(".cohort-filter");
  if (bar) {
    var buttons = Array.prototype.slice.call(bar.querySelectorAll("button[data-cohort]"));
    var groups = Array.prototype.slice.call(document.querySelectorAll("[data-cohort-group]"));
    var show = function (key, push) {
      var known = buttons.some(function (b) { return b.getAttribute("data-cohort") === key && !b.disabled; });
      if (!known) key = "";
      buttons.forEach(function (b) {
        var on = b.getAttribute("data-cohort") === key;
        b.classList.toggle("on", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
      groups.forEach(function (g) { g.hidden = !!key && g.getAttribute("data-cohort-group") !== key; });
      if (push) {
        var p = new URLSearchParams(location.search);
        if (key) p.set("cohort", key); else p.delete("cohort");
        var qs = p.toString();
        try { history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash); } catch (e) {}
      }
    };
    bar.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-cohort]");
      if (b && !b.disabled) show(b.getAttribute("data-cohort"), true);
    });
    show(new URLSearchParams(location.search).get("cohort") || "", false);
  }

  var controls = document.querySelector(".matrix-controls"), matrix = document.getElementById("matrix");
  if (controls && matrix) {
    controls.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-measure]");
      if (!b) return;
      var codings = b.getAttribute("data-measure") === "c";
      matrix.classList.toggle("show-c", codings);
      controls.classList.toggle("show-c", codings);
      Array.prototype.forEach.call(controls.querySelectorAll("button[data-measure]"), function (x) {
        x.classList.toggle("on", x === b);
        x.setAttribute("aria-pressed", x === b ? "true" : "false");
      });
    });
  }
})();
