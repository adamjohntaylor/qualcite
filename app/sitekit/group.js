/*
 * Group filter and the Groups matrix toggle, on a Qualcite site whose project has participant groups.
 * From the filter script of the qdpx-to-website site builder (AnonTranscripts kit); see app/pipeline/README.md.
 *
 *   .group-filter button[data-group]     shows one group: every [data-group-of] whose value differs
 *                                        is hidden. data-group="" shows all. The choice is kept in the
 *                                        address as ?group=CODE, so a matrix cell can link straight to it.
 *   .matrix-controls button[data-measure] switches the matrix between interviews (p) and codings (c).
 */
(function () {
  "use strict";
  var bar = document.querySelector(".group-filter");
  if (bar) {
    var buttons = Array.prototype.slice.call(bar.querySelectorAll("button[data-group]"));
    var groups = Array.prototype.slice.call(document.querySelectorAll("[data-group-of]"));
    var show = function (key, push) {
      var known = buttons.some(function (b) { return b.getAttribute("data-group") === key && !b.disabled; });
      if (!known) key = "";
      buttons.forEach(function (b) {
        var on = b.getAttribute("data-group") === key;
        b.classList.toggle("on", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
      groups.forEach(function (g) { g.hidden = !!key && g.getAttribute("data-group-of") !== key; });
      if (push) {
        var p = new URLSearchParams(location.search);
        if (key) p.set("group", key); else p.delete("group");
        var qs = p.toString();
        try { history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash); } catch (e) {}
      }
    };
    bar.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-group]");
      if (b && !b.disabled) show(b.getAttribute("data-group"), true);
    });
    show(new URLSearchParams(location.search).get("group") || "", false);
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
