/* Orion Workbench — the release tag beside every page's title (#242).
 *
 * DEC-PHASE13-210: the tag comes from GET /api/version.json, which
 * osint_server answers through scripts/orionx_version.py, the one Python
 * reader of /etc/orionx-version. The hover is the details block that
 * `orionx-<tool> --version --verbose` prints, and a click copies exactly that
 * block. Every first-party Workbench page loads this file;
 * tests/unit/test_orionx_version.sh fails on one that does not.
 */
(function () {
  "use strict";
  var ID = "orionx-release";
  var HINT = "\n\nClick to copy these details.";

  function copy(text, done, fail) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, fail);
      return;
    }
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    if (ok) done(); else fail();
  }

  function mount(info) {
    if (document.getElementById(ID)) return;
    var b = document.createElement("button");
    b.id = ID;
    b.type = "button";
    b.textContent = info.tag;
    b.title = info.details + HINT;
    b.setAttribute("aria-label", "Orion-X release " + info.tag + ": click to copy the release details");
    // Inline, as nav.js does, so it looks the same whatever the page's CSS is.
    b.setAttribute("style",
      "flex:none;margin:0 0 0 12px;padding:2px 8px;border:1px solid #303848;" +
      "border-radius:6px;background:transparent;color:#8a93a3;cursor:copy;" +
      "font:500 11px/1.4 'DejaVu Sans Mono','Hack',ui-monospace,monospace;" +
      "vertical-align:middle;white-space:nowrap");
    b.addEventListener("click", function () {
      copy(info.details, function () {
        b.textContent = info.tag + " · copied";
        setTimeout(function () { b.textContent = info.tag; }, 1400);
      }, function () {
        b.textContent = info.tag + " · copy failed";
        setTimeout(function () { b.textContent = info.tag; }, 2400);
      });
    });
    // In a flex header it sits beside the title; under a block title it goes
    // inside the h1, at its end, so it never drops onto a line of its own.
    var h1 = document.querySelector("h1");
    if (!h1) document.body.insertBefore(b, document.body.firstChild);
    else if (getComputedStyle(h1.parentNode).display.indexOf("flex") !== -1) h1.parentNode.insertBefore(b, h1.nextSibling);
    else { b.style.marginLeft = "14px"; h1.appendChild(b); }
  }

  function load() {
    fetch("/api/version.json", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(mount, function (err) {
        mount({ tag: "version unknown",
                details: "The Workbench server did not answer /api/version.json (" + err.message + ")." });
      });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", load);
  else load();
})();
