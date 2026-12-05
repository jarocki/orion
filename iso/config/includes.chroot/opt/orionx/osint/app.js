/* Orion Workbench — launcher logic.
 * @decision DEC-PHASE12-043
 *
 * Three rules this file exists to enforce, in the browser, every render:
 *   1. An off-deck link is never presented as if it would work. If the deck
 *      has no default route, or is at a posture where reaching out is wrong,
 *      the link is inert and the page says which, why, and what to do.
 *   2. The page never claims a state it has not read. If /api/status.json is
 *      unreachable it fails CLOSED: posture unknown, outbound disabled.
 *   3. No external resource is ever fetched. Everything comes from this origin.
 */
"use strict";

var S = {status:null, links:null, recipes:null, section:"all", topic:"all", query:""};

var CAT_LABEL = {
  "methodology":"method", "verification":"verify", "geolocation":"geoloc",
  "image-video-forensics":"image/video", "corporate-records":"corporate",
  "archives":"archive", "infrastructure":"infra",
  "transport-tracking":"transport", "social-people":"people",
  "malware-intel":"malware"
};

function el(tag, cls, text){
  var n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
function clear(n){ while (n.firstChild) n.removeChild(n.firstChild); }

function banner(kind, title, body, remedy){
  var b = el("div", "banner " + kind);
  b.appendChild(el("h3", null, title));
  if (body) b.appendChild(el("p", null, body));
  if (remedy) b.appendChild(el("code", "remedy", remedy));
  return b;
}

/* ---- status ------------------------------------------------------------ */

function failClosedStatus(reason){
  return {
    offline_page: true,
    posture: {known:false, label:"unknown", reason:reason},
    route: {default_route:false, interface:null},
    outbound: {allowed:false, state:"no-status",
      headline:"Deck status unavailable — off-deck links disabled",
      detail:reason + " This page cannot tell what posture the deck is in or " +
             "whether it has a route, so it will not offer a link that reaches " +
             "out. Everything under ON THIS DECK is unaffected.",
      remedy:"orionx-osint        # start the local server and open this page from it"},
    geoip: {available:false, reason:"not checked", remedy:""},
    bus: {present:false, reason:"not checked", remedy:""}
  };
}

function loadStatus(){
  if (location.protocol === "file:") {
    S.status = failClosedStatus("This page was opened directly from disk.");
    return Promise.resolve();
  }
  return fetch("api/status.json", {cache:"no-store"})
    .then(function(r){ if(!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then(function(j){ S.status = j; })
    .catch(function(e){
      S.status = failClosedStatus("Could not read the deck's own status (" + e.message + ").");
    });
}

function renderStrip(){
  var strip = document.getElementById("strip");
  clear(strip);
  var st = S.status;

  function chip(label, value, level, title){
    var c = el("span", "chip");
    if (title) c.title = title;
    c.appendChild(el("span", "dot " + level));
    c.appendChild(document.createTextNode(label + " "));
    c.appendChild(el("b", null, value));
    strip.appendChild(c);
  }
  chip("posture", st.posture.known ? st.posture.label : "UNKNOWN",
       st.posture.known ? (st.posture.tier === "2" ? "warn" : "go") : "stop");
  chip("route", st.route.default_route
        ? ("via " + (st.route.interface || "default")) : "none",
       st.route.default_route ? "go" : "warn");
  chip("off-deck links", st.outbound.allowed ? "enabled" : "DISABLED",
       st.outbound.allowed ? "go" : "stop");
  // No GeoIP database is the shipped default, not a fault: a neutral chip,
  // not a banner on every load (the Attack Map, where it matters, says more).
  chip("geoip", st.geoip.available ? "loaded" : "none (by design)",
       st.geoip.available ? "go" : "",
       st.geoip.available ? "" :
         "No geolocation database ships. The attack map still shows every source, " +
         "its scope, volume and ports, and labels public ones UNLOCATED. " +
         "To add country/ASN labels: " + (st.geoip.remedy || "sudo orionx-optional install geoip"));
  chip("event bus", st.bus.present ? "live" : "not yet",
       st.bus.present ? "go" : "warn");
  // Deck identity + vitals (DEC-PHASE12-049) — the same module the Cockpit's
  // DECK band reads, so the two never disagree about what this machine is.
  var d = st.deck;
  if (d) {
    if (d.hostname) chip("deck", d.hostname, "go");
    chip("ip", d.primary_ipv4 ? (d.primary_ipv4 + (d.primary_iface ? " \u00b7 " + d.primary_iface : "")) : "none",
         d.primary_ipv4 ? "go" : "warn");
    if (d.gateway) chip("gateway", d.gateway, "go");
    // Graded by deck_vitals.THRESHOLDS, the one table the Cockpit colours
    // from too (status.deck.levels); no second set of lines lives here.
    var LV = {ok: "go", amber: "warn", red: "stop"};
    function pct(label, key, v, extra){
      if (v === null || v === undefined) return;
      var lv = d.levels && d.levels[key] && d.levels[key].level;
      chip(label, Math.round(v) + "%" + (extra || ""), LV[lv] || "");
    }
    pct("cpu", "cpu", d.cpu_pct);
    if (d.mem) pct("mem", "mem", d.mem.used_pct);
    if (d.disk) pct("disk", "disk", d.disk.used_pct, " used");
  }
}

var bannerKey = null;
function renderBanners(){
  var host = document.getElementById("banners");
  var st = S.status;
  // Rebuilt only when what it says changes, so a remedy being selected or
  // copied survives the 15 s status refresh.
  var key = JSON.stringify([location.protocol, st.outbound]);
  if (key === bannerKey) return;
  bannerKey = key;
  clear(host);

  if (location.protocol === "file:") {
    host.appendChild(banner("stop",
      "Opened from disk — most of this page cannot work",
      "CyberChef needs Web Workers and the catalogue needs fetch(); browsers " +
      "deny both to a file:// origin. Start the local server instead. It binds " +
      "127.0.0.1 only and nothing on the network can reach it.",
      "orionx-osint"));
  }
  if (!st.outbound.allowed) {
    host.appendChild(banner(st.outbound.state === "shields-up" ? "warn" : "stop",
      st.outbound.headline, st.outbound.detail, st.outbound.remedy));
  }
}

/* ---- cards ------------------------------------------------------------- */

function b64url(s){
  var bytes = new TextEncoder().encode(s), bin = "";
  for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/=+$/, "");
}

function chefUrl(rec){
  var u = "cyberchef/#recipe=" + encodeURIComponent(rec.recipe);
  if (rec.input) u += "&input=" + encodeURIComponent(b64url(rec.input));
  return u;
}

function copyButton(text, label){
  var b = el("button", "btn copy", label || "copy command");
  b.type = "button";
  b.addEventListener("click", function(){
    var done = function(){ b.textContent = "copied"; setTimeout(function(){
      b.textContent = label || "copy command"; }, 1400); };
    var fail = function(){ b.textContent = "select it above"; };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, fail);
    } else { fail(); }
  });
  return b;
}

function localCard(item){
  var c = el("div", "card local");
  var top = el("div", "top");
  top.appendChild(el("h3", null, item.name));
  top.appendChild(el("span", "badge local", "on deck"));
  c.appendChild(top);
  c.appendChild(el("p", null, item.blurb));
  if (item.kind === "command" && item.command) {
    c.appendChild(el("div", "cmd", item.command));
  }
  var foot = el("div", "foot");
  if (item.kind === "page" && item.launch) {
    var a = el("a", "btn go", "open");
    a.href = item.launch.replace(/^\//, "");
    foot.appendChild(a);
  } else if (item.command) {
    foot.appendChild(copyButton(item.command));
  }
  foot.appendChild(el("span", "badge cat", item.category));
  c.appendChild(foot);
  return c;
}

function recipeCard(rec){
  var c = el("div", "card local");
  var top = el("div", "top");
  top.appendChild(el("h3", null, rec.name));
  top.appendChild(el("span", "badge local", "local"));
  c.appendChild(top);
  c.appendChild(el("p", null, rec.why));
  c.appendChild(el("div", "cmd", rec.recipe));
  var foot = el("div", "foot");
  var a = el("a", "btn go", rec.input ? "open with example" : "open");
  a.href = chefUrl(rec);
  foot.appendChild(a);
  foot.appendChild(el("span", "badge cat", rec.group));
  c.appendChild(foot);
  return c;
}

/* ---- optional tools (#200, DEC-PHASE13-061) -----------------------------
 * A read-only mirror of `orionx-optional status` (the same answer the
 * Cockpit's Orion Tools tab shows). Installing and removing happen in the
 * Cockpit; the one action here opens it on the tool. */
var OPT_BADGE = {active: ["installed", "active"], installed: ["installed", "installed"],
                 degraded: ["install", "degraded"], working: ["install", "working"],
                 failed: ["caution", "failed"], not_installed: ["cat", "not installed"]};

function optWhy(t){
  if (t.state === "working" && t.progress)
    return (t.progress.action === "install" ? "installing " : "removing ") +
           t.progress.n + "/" + t.progress.m + ": " + (t.progress.line || t.progress.step || "");
  if (t.reason) return t.reason;
  if (t.state === "not_installed") return t.install_reason || t.size || "";
  var v = t.version || "";
  if (!t.can_uninstall && t.uninstall_reason) v += (v ? " · " : "") + "shipped with the image";
  return v;
}

function cockpitButton(label, route, payload){
  var b = el("button", "btn copy", label);
  b.type = "button";
  b.addEventListener("click", function(){
    b.disabled = true; b.textContent = "opening…";
    fetch(route, {method: "POST", cache: "no-store",
          headers: {"X-Orionx-Operator": "1", "Content-Type": "application/json"},
          body: JSON.stringify(payload || {})})
      .then(function(r){ return r.json().then(function(j){ return [r.ok, j]; }); })
      .then(function(rj){
        b.textContent = rj[0] ? "opened in the Cockpit" : ("not opened: " + (rj[1].detail || rj[1].error));
      }, function(){ b.textContent = "not opened: the Workbench server did not answer"; })
      .then(function(){ setTimeout(function(){ b.disabled = false; b.textContent = label; }, 2500); });
  });
  return b;
}
function manageButton(t){ return cockpitButton("Manage in Cockpit", "api/optional/open", {id: t.id}); }
function settingsButton(){ return cockpitButton("Change in Cockpit", "api/cockpit/settings", {}); }

function optCard(t){
  var look = OPT_BADGE[t.state] || ["cat", t.state];
  var ok = t.state === "active" || t.state === "installed";
  var c = el("div", "card install" + (ok ? " installed" : ""));
  var top = el("div", "top");
  top.appendChild(el("h3", null, t.name));
  top.appendChild(el("span", "badge " + look[0], look[1]));
  c.appendChild(top);
  if (t.blurb) c.appendChild(el("p", null, t.blurb));
  var why = optWhy(t);
  if (why) c.appendChild(el("p", "why", why));
  var foot = el("div", "foot");
  foot.appendChild(manageButton(t));
  if (t.size) foot.appendChild(el("span", "badge cat", t.size));
  c.appendChild(foot);
  return c;
}

function renderOptional(tools){
  var host = document.getElementById("grid-install");
  clear(host);
  var opt = (S.status && S.status.optional) || {};
  if (opt.error || !opt.tools) {
    host.appendChild(el("p", "why", "Optional-tool state is unavailable: " + (opt.error || "no answer yet")));
    return;
  }
  (opt.groups || []).forEach(function(g){
    var mine = tools.filter(function(t){ return t.group === g.id; });
    if (!mine.length) return;
    host.appendChild(el("h3", "opt-group", g.name));
    mine.forEach(function(t){ host.appendChild(optCard(t)); });
  });
  if (!tools.length) host.appendChild(el("p", "why", "Nothing matches that filter."));
}

/* ---- engine settings (#95, DEC-PHASE13-049) -----------------------------
 * The autonomy grid and the Nebula warm-up moved here from the Cockpit. The
 * page shows what the engine reads (an unset class is off) and hands over the
 * command; the write is `orionx-heal autonomy`, run by the operator. */
function consentCard(cls){
  var c = el("div", "card engine");
  var top = el("div", "top");
  // F17: the class in plain words, as the Cockpit shows it; the engine id
  // (what `orionx-heal autonomy` takes) on hover.
  var h = el("h3", null, cls.label || cls.id);
  h.title = "class: " + cls.id;
  top.appendChild(h);
  top.appendChild(el("span", "badge " + (cls.level === "autonomous" ? "caution" : "install"),
                     cls.level + (cls.set ? "" : " (not set)")));
  c.appendChild(top);
  c.appendChild(el("p", null, cls.summary));
  var foot = el("div", "foot");
  foot.appendChild(settingsButton());
  c.appendChild(foot);
  return c;
}

function warmupCard(w){
  var c = el("div", "card engine");
  var top = el("div", "top");
  top.appendChild(el("h3", null, "Nebula warm-up"));
  top.appendChild(el("span", "badge " + (w.enabled_at_boot ? "installed" : "install"),
                     w.enabled_at_boot ? "at every boot" : "on demand"));
  c.appendChild(top);
  c.appendChild(el("p", null, "Loads the model into memory so the first prompt is fast. " +
    "The first run can take minutes and holds about 4.5 GB of RAM. " +
    (w.last_run ? "Last run logged " + new Date(w.last_run * 1000).toLocaleString() + " (" + w.log + ")."
                : "No run logged yet (" + w.log + ").")));
  var foot = el("div", "foot");
  foot.appendChild(settingsButton());
  c.appendChild(foot);
  return c;
}

function renderEngine(items){
  var g = document.getElementById("grid-engine");
  clear(g);
  if (!(S.status && S.status.engine)) {
    g.appendChild(el("p", "empty", "Engine settings unavailable: this page could not read the deck's " +
                     "status. In a terminal: orionx-heal autonomy"));
    return;
  }
  items.forEach(function(it){
    g.appendChild(it.warmup ? warmupCard(it.warmup) : consentCard(it.cls));
  });
  if (!items.length) g.appendChild(el("p", "why", "Nothing matches that filter."));
}

function onlineCard(item){
  var allowed = S.status.outbound.allowed;
  var c = el("div", "card online" + (allowed ? "" : " blocked"));
  var top = el("div", "top");
  top.appendChild(el("h3", null, item.name));
  top.appendChild(el("span", "badge offdeck", "off deck"));
  c.appendChild(top);
  c.appendChild(el("p", null, item.note));
  if (item.caution) {
    var w = el("p", "why");
    w.appendChild(el("span", "badge caution", "caution"));
    w.appendChild(document.createTextNode(" " + item.caution));
    c.appendChild(w);
  }
  c.appendChild(el("div", "url", item.url));
  var foot = el("div", "foot");
  if (allowed) {
    var a = el("a", "btn out", "open ↗");
    a.href = item.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    foot.appendChild(a);
  } else {
    var dead = el("button", "btn dead", "unavailable");
    dead.type = "button"; dead.disabled = true;
    dead.title = S.status.outbound.headline;
    foot.appendChild(dead);
  }
  foot.appendChild(copyButton(item.url, "copy URL"));
  foot.appendChild(el("span", "badge cat", CAT_LABEL[item.category] || item.category));
  c.appendChild(foot);
  return c;
}

/* ---- filtering + render ------------------------------------------------
 * @decision DEC-PHASE13-088
 * @title The Workbench filter chips filter what is on screen: a "show" row
 *   picks the section, an "off-deck topic" row picks the topic, and a status
 *   line under them says what is shown and what is hidden
 * @status accepted
 * @rationale The owner reported the chips (all off-deck, method, verify,
 *   geoloc ...) as doing nothing. They did filter, but only the off-deck
 *   grid, the last section on the page: at 1280x900 it starts about 5,300 px
 *   below the chips, behind 26 local cards, 23 recipes, the optional tools
 *   and the engine cards. A click changed nothing in view except the chip's
 *   own highlight, and it rebuilt every chip, which dropped keyboard focus.
 *   Now (1) a "show" row (all, on deck, recipes, optional, engine, off-deck)
 *   hides the other sections, so the chosen one sits right under the
 *   controls; (2) the topic row is labelled as off-deck topics, and picking a
 *   topic shows only the off-deck section, because no other section has
 *   topics (so topic != all implies section == online); (3) every chip
 *   carries the count it would show under the current search, a chip with
 *   none is dimmed but still pressable, and a live status line states what
 *   is shown and offers "clear filters"; (4) the chips are built once and
 *   updated in place (aria-pressed), so focus survives a click and the 15 s
 *   status refresh. One topic vocabulary across every section was rejected:
 *   local tools, recipes and off-deck links are categorised differently and
 *   shared chips would mostly match nothing. tests/unit/test_workbench_controls.sh
 *   drives this file in a DOM stub and fails if a chip leaves the page as it was.
 */

var SECTIONS = [
  ["local", "on deck", "sec-local"], ["recipes", "recipes", "sec-recipes"],
  ["install", "optional", "sec-install"], ["engine", "engine", "sec-engine"],
  ["online", "off-deck", "sec-online"]
];
var CHIPS = null;   // {show: {id: button}, topic: {category: button}}, built once

function matches(hay){
  if (!S.query) return true;
  return hay.toLowerCase().indexOf(S.query) !== -1;
}

function sectionLabel(id){
  for (var i = 0; i < SECTIONS.length; i++) if (SECTIONS[i][0] === id) return SECTIONS[i][1];
  return id;
}
function topicLabel(cat){ return CAT_LABEL[cat] || cat; }

/* Everything the search box lets through, per section; `online` also honours
 * the topic. The one place the page decides what is visible. */
function hits(){
  var L = S.links || {}, st = S.status || {}, opt = st.optional || {}, e = st.engine;
  var gname = {};
  (opt.groups || []).forEach(function(g){ gname[g.id] = g.name; });
  var h = {
    local: (L.local || []).filter(function(i){
      return matches(i.name + " " + i.blurb + " " + i.category + " " + (i.command||""));
    }),
    recipes: ((S.recipes && S.recipes.recipes) || []).filter(function(r){
      return matches(r.name + " " + r.why + " " + r.group + " " + r.recipe);
    }),
    install: (opt.error ? [] : (opt.tools || [])).filter(function(t){
      return t.group in gname && matches(t.name + " " + (t.blurb || "") + " " + gname[t.group]);
    }),
    engine: [],
    onlineAll: (L.online || []).filter(function(o){
      return matches(o.name + " " + o.note + " " + o.category + " " + o.url);
    })
  };
  if (e) {
    (e.autonomy.classes || []).forEach(function(cls){
      if (matches(cls.id + " " + (cls.label || "") + " " + cls.summary + " " + cls.level + " autonomy consent healing"))
        h.engine.push({cls: cls});
    });
    if (matches("nebula warm-up warmup model " + e.warmup.now)) h.engine.push({warmup: e.warmup});
  }
  h.online = h.onlineAll.filter(function(o){ return S.topic === "all" || o.category === S.topic; });
  return h;
}

function count(h, id){ return id === "online" ? h.onlineAll.length : h[id].length; }

function chipButton(label, onPick){
  var b = el("button");
  b.type = "button";
  b.appendChild(el("span", null, label));
  b.appendChild(el("span", "n"));
  b.addEventListener("click", onPick);
  return b;
}

function buildFilters(){
  if (CHIPS) return;
  CHIPS = {show: {}, topic: {}};
  var show = document.getElementById("filters");
  [["all", "all"]].concat(SECTIONS).forEach(function(sec){
    var id = sec[0];
    var b = chipButton(sec[1], function(){
      S.section = id;
      if (id !== "online") S.topic = "all";
      render();
    });
    CHIPS.show[id] = b;
    show.appendChild(b);
  });
  var topics = document.getElementById("topics");
  var cats = ["all"];
  (S.links.online || []).forEach(function(o){
    if (cats.indexOf(o.category) === -1) cats.push(o.category);
  });
  cats.forEach(function(cat){
    var b = chipButton(cat === "all" ? "any topic" : topicLabel(cat), function(){
      S.topic = cat;
      if (cat !== "all") S.section = "online";
      render();
    });
    CHIPS.topic[cat] = b;
    topics.appendChild(b);
  });
}

function setChip(b, pressed, n){
  b.setAttribute("aria-pressed", String(pressed));
  b.lastChild.textContent = String(n);
  b.className = n ? "" : "zero";
}

function updateFilters(h){
  var total = 0;
  SECTIONS.forEach(function(sec){
    var n = count(h, sec[0]);
    total += n;
    setChip(CHIPS.show[sec[0]], S.section === sec[0], n);
  });
  setChip(CHIPS.show.all, S.section === "all", total);
  Object.keys(CHIPS.topic).forEach(function(cat){
    var n = cat === "all" ? h.onlineAll.length
          : h.onlineAll.filter(function(o){ return o.category === cat; }).length;
    setChip(CHIPS.topic[cat], S.topic === cat, n);
  });
}

function clearFilters(focusTo){
  S.section = "all"; S.topic = "all"; S.query = "";
  document.getElementById("q").value = "";
  render();
  (focusTo || CHIPS.show.all).focus();
}

function renderFilterStatus(h){
  var host = document.getElementById("filter-status");
  clear(host);
  var n = 0;
  SECTIONS.forEach(function(sec){
    if (S.section === "all" || S.section === sec[0]) n += h[sec[0]].length;
  });
  var scope = S.section === "all" ? "every section"
            : sectionLabel(S.section) + (S.topic !== "all" ? ", topic " + topicLabel(S.topic) : "");
  var msg = (n ? "Showing " + n + (n === 1 ? " entry" : " entries") + " in " : "Nothing to show in ") + scope;
  if (S.topic !== "all") msg += " (of " + h.onlineAll.length + " off-deck)";
  if (S.query) msg += " matching “" + S.query + "”";
  msg += ".";
  if (S.section !== "all") msg += " The other sections are hidden.";
  host.appendChild(document.createTextNode(msg + " "));
  if (S.section !== "all" || S.topic !== "all" || S.query) {
    var b = el("button", "btn copy", "clear filters");
    b.type = "button";
    b.addEventListener("click", function(){ clearFilters(); });
    host.appendChild(b);
  }
}

function fill(gridId, items, make, emptyMsg){
  var g = document.getElementById(gridId);
  clear(g);
  if (!items.length) {
    var p = el("p", "empty", emptyMsg);
    g.parentNode.insertBefore(p, g);
    return;
  }
  items.forEach(function(i){ g.appendChild(make(i)); });
}

function dropEmptyNotes(){
  Array.prototype.slice.call(document.querySelectorAll("p.empty"))
    .forEach(function(n){ n.parentNode.removeChild(n); });
}

function render(){
  renderStrip();
  renderBanners();
  buildFilters();
  dropEmptyNotes();

  var h = hits();
  updateFilters(h);
  renderFilterStatus(h);
  SECTIONS.forEach(function(sec){
    document.getElementById(sec[2]).hidden = !(S.section === "all" || S.section === sec[0]);
  });

  fill("grid-local", h.local, localCard, "Nothing matches that filter.");
  fill("grid-recipes", h.recipes, recipeCard, "Nothing matches that filter.");
  renderOptional(h.install);
  renderEngine(h.engine);
  fill("grid-online", h.online, onlineCard, "Nothing matches that filter.");

  var lede = document.getElementById("online-lede");
  lede.textContent =
    h.online.length + " of " + (S.links.online || []).length + " resources shown. " +
    "Every URL here returned HTTP 200 at its final address on " +
    (S.links.online_verified || "the verification date") + "; anything that did not " +
    "was dropped rather than shipped as a maybe. Links are " +
    (S.status.outbound.allowed ? "live." : "DISABLED right now — see the banner above.");
}

function renderFooter(){
  var f = document.getElementById("footer");
  clear(f);
  var st = S.status, parts = [];
  parts.push("Orion-X Phoenix Edition.");
  parts.push("CyberChef 11.5.0, Apache-2.0, vendored and served locally — " +
             "/opt/orionx/osint/cyberchef/PROVENANCE.txt.");
  parts.push("Attack map inspired by IPew (hrbrmstr/pewpew, CC BY-SA 4.0); " +
             "its sound is vendored, its code is not — " +
             "/opt/orionx/osint/pewpew/PROVENANCE.txt.");
  parts.push("Off-deck catalogue seeded from Bellingcat's Online Investigation " +
             "Toolkit and verified link by link.");
  if (st.geoip && st.geoip.available) {
    parts.push("IP Geolocation by DB-IP (https://db-ip.com), CC BY 4.0.");
  }
  f.appendChild(el("p", null, parts.join(" ")));
}

function fatal(msg, remedy){
  var host = document.getElementById("banners");
  bannerKey = null;
  host.appendChild(banner("stop", "The launcher could not load its catalogue", msg, remedy));
}

/* What the cards are drawn from. The 15 s refresh redraws the cards only
 * when this changes; CPU and memory move every poll and live in the strip,
 * so a redraw on every poll would drop focus, a selected URL and the
 * "copied" / "opening…" feedback under the operator's hands. */
function cardKey(st){
  return JSON.stringify([st.outbound, st.optional, st.engine]);
}

function boot(){
  var q = document.getElementById("q");
  q.addEventListener("input", function(e){
    S.query = e.target.value.trim().toLowerCase();
    if (S.links) render();
  });
  // Esc in the search box clears it; pressed again on an empty box it
  // clears the section and topic too.
  q.addEventListener("keydown", function(e){
    if (e.key !== "Escape" || !S.links) return;
    e.preventDefault();
    if (q.value) { q.value = ""; S.query = ""; render(); }
    else clearFilters(q);
  });
  // "/" jumps to the search box from anywhere that is not already a field.
  document.addEventListener("keydown", function(e){
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    e.preventDefault();
    q.focus();
  });

  var lastCards = null;
  loadStatus().then(function(){
    renderStrip();
    renderBanners();
    return Promise.all([
      fetch("links.json", {cache:"no-store"}).then(function(r){ return r.json(); }),
      fetch("recipes.json", {cache:"no-store"}).then(function(r){ return r.json(); })
    ]);
  }).then(function(res){
    S.links = res[0];
    S.recipes = res[1];
    lastCards = cardKey(S.status);
    render();
    renderFooter();
  }).catch(function(e){
    fatal("links.json / recipes.json could not be read (" + e.message + "). " +
          "Nothing is listed because nothing could be verified — the page " +
          "will not guess at a catalogue.",
          "orionx-osint --check");
  });

  // Loop: posture and route change under the operator's feet. Re-ask; redraw
  // the strip every time and the cards only when what they show changed.
  setInterval(function(){
    if (location.protocol === "file:") return;
    loadStatus().then(function(){
      renderStrip();
      renderBanners();
      if (!S.links) return;
      var k = cardKey(S.status);
      if (k !== lastCards) { lastCards = k; render(); }
    });
  }, 15000);
}

document.addEventListener("DOMContentLoaded", boot);
