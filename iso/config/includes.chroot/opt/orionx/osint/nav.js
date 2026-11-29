/* Orion Workbench — the one way home from every Workbench sub-page.
 *
 * @decision DEC-PHASE13-089
 * @title Every Workbench sub-page goes home by one shared control,
 *   "← Workbench", top-left before the title, linking to "/", with Alt+Left
 * @status accepted
 * @rationale The owner, on the deck: the Attack Map's way back was labelled
 *   "surface", a leftover of the Workbench's old name (the Investigation
 *   Surface), and it made no sense. It also sat at the far right, after the
 *   page's own controls; This network copied it, and the GODSEYE preflight had
 *   no way back at all. One script now draws the control on every sub-page
 *   (Attack Map, This network, GODSEYE preflight), in the same place, with
 *   the same words, so the pages cannot drift apart again: each page loads
 *   nav.js and has no back link of its own. It links to the server root
 *   rather than "../", so it is right however the page was reached, and
 *   Alt+Left goes home too (the browser's own Back shortcut, which on these
 *   pages would usually land in the same place). The overlay inside the
 *   GODSEYE globe is vendored-page territory, so overlay.js draws its own
 *   "← Workbench" beside "dismiss" and on its covered-globe curtain rather
 *   than loading this file into the upstream bundle. CyberChef is vendored
 *   and checksummed, so it gets no link; the Workbench opens it in the same
 *   tab and Back returns. tests/unit/test_workbench_controls.sh fails if a
 *   sub-page does not load this, keeps a back link of its own, or says
 *   "surface" in its visible text.
 */
(function () {
  "use strict";
  var ID = "orionx-home";

  function mount() {
    if (document.getElementById(ID)) return;
    var a = document.createElement("a");
    a.id = ID;
    a.href = "/";
    a.textContent = "← Workbench";
    a.title = "Back to the Orion Workbench (Alt+←)";
    a.setAttribute("aria-keyshortcuts", "Alt+ArrowLeft");
    // Inline so it looks the same on every page whatever that page's CSS is.
    a.setAttribute("style",
      "display:inline-block;flex:none;margin:0 14px 0 0;padding:4px 10px;" +
      "border:1px solid #303848;border-radius:7px;background:#141821;" +
      "color:#c9ced6;font:600 12px/1.4 'DejaVu Sans Mono','Hack',ui-monospace,monospace;" +
      "text-decoration:none;vertical-align:middle;white-space:nowrap");
    var h1 = document.querySelector("h1");
    var host = (h1 && h1.parentNode) || document.body;
    host.insertBefore(a, h1 && h1.parentNode ? h1 : host.firstChild);
    // In a flex header it sits beside the title; above a block title it
    // needs a little air underneath.
    if (getComputedStyle(host).display.indexOf("flex") === -1) a.style.marginBottom = "10px";
  }

  document.addEventListener("keydown", function (e) {
    if (e.key === "ArrowLeft" && e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
      e.preventDefault();
      location.href = "/";
    }
  });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
