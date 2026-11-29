// check_workbench_dom.mjs — drive the shipped Workbench app.js in a DOM stub.
//
// Usage: node check_workbench_dom.mjs <web-root>
//   <web-root> holds index.html, app.js, links.json and recipes.json.
// Exit 0 when every check passes; prints "ok"/"BAD" per check.
//
// Why a stub and not a browser: the unit suite runs on CI and in the build
// container, where no browser is guaranteed; node is. The stub parses the
// real index.html, runs the real app.js unmodified, answers fetch() with the
// real catalogue plus a fixed status, and clicks the real buttons. What it
// asserts is what the owner could not see (DEC-PHASE13-088): that a chip
// click changes what is on screen, not merely the chip's own highlight.
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const root = process.argv[2];
if (!root) { console.error("usage: check_workbench_dom.mjs <web-root>"); process.exit(2); }
const read = (f) => fs.readFileSync(path.join(root, f), "utf8");
let bad = 0;
const ck = (cond, msg, extra) => {
  if (cond) console.log("  ok   " + msg);
  else { bad++; console.log("  BAD  " + msg + (extra !== undefined ? " — " + JSON.stringify(extra) : "")); }
};

/* ---- a small DOM ------------------------------------------------------- */
const VOID = new Set("area base br col embed hr img input link meta param source track wbr".split(" "));
class Node {
  constructor(type) { this.nodeType = type; this.parentNode = null; this.childNodes = []; }
  get firstChild() { return this.childNodes[0] || null; }
  get lastChild() { return this.childNodes[this.childNodes.length - 1] || null; }
  get children() { return this.childNodes.filter((n) => n.nodeType === 1); }
  appendChild(n) { if (n.parentNode) n.parentNode.removeChild(n); n.parentNode = this; this.childNodes.push(n); return n; }
  removeChild(n) { const i = this.childNodes.indexOf(n); if (i < 0) throw new Error("removeChild: not a child");
    this.childNodes.splice(i, 1); n.parentNode = null; return n; }
  insertBefore(n, ref) { if (!ref) return this.appendChild(n); if (n.parentNode) n.parentNode.removeChild(n);
    const i = this.childNodes.indexOf(ref); if (i < 0) throw new Error("insertBefore: ref not a child");
    n.parentNode = this; this.childNodes.splice(i, 0, n); return n; }
  get textContent() { return this.nodeType === 3 ? this.data : this.childNodes.map((c) => c.textContent).join(""); }
  set textContent(v) { if (this.nodeType === 3) { this.data = String(v); return; }
    this.childNodes.forEach((c) => { c.parentNode = null; }); this.childNodes = [];
    if (v !== "") this.appendChild(new Text(String(v))); }
}
class Text extends Node { constructor(d) { super(3); this.data = d; } }
class Element extends Node {
  constructor(tag) { super(1); this.tagName = tag.toUpperCase(); this.attrs = {}; this.listeners = {};
    this.style = {}; this.hidden = false; this.disabled = false; this.value = ""; this.isContentEditable = false; }
  get id() { return this.attrs.id || ""; } set id(v) { this.attrs.id = v; }
  get className() { return this.attrs.class || ""; } set className(v) { this.attrs.class = v; }
  get type() { return this.attrs.type || ""; } set type(v) { this.attrs.type = v; }   // reflected, as in a browser
  get classList() { const self = this; return { contains: (c) => self.className.split(/\s+/).includes(c) }; }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === "hidden") this.hidden = true; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
  dispatch(t, ev) { ev = Object.assign({type: t, target: this, preventDefault() { this.defaultPrevented = true; }}, ev || {});
    (this.listeners[t] || []).forEach((fn) => fn.call(this, ev)); return ev; }
  click() { if (!this.disabled) this.dispatch("click"); }
  focus() { doc.activeElement = this; }
  matches(sel) { return matchCompound(this, sel); }
  querySelectorAll(sel) { return queryAll(this, sel); }
  querySelector(sel) { return queryAll(this, sel)[0] || null; }
}
function parseCompound(s) {
  const m = { tag: null, id: null, cls: [], attr: [] };
  s.replace(/\[([\w-]+)(?:=([^\]]+))?\]/g, (_, k, v) => { m.attr.push([k, v]); return ""; })
   .replace(/([#.]?)([\w-]+)/g, (_, p, n) => { if (p === "#") m.id = n; else if (p === ".") m.cls.push(n); else m.tag = n.toUpperCase(); return ""; });
  return m;
}
function matchCompound(e, s) {
  const m = typeof s === "string" ? parseCompound(s) : s;
  if (e.nodeType !== 1) return false;
  if (m.tag && e.tagName !== m.tag) return false;
  if (m.id && e.id !== m.id) return false;
  if (m.cls.some((c) => !e.classList.contains(c))) return false;
  return m.attr.every(([k, v]) => v === undefined ? e.getAttribute(k) !== null : e.getAttribute(k) === v);
}
function descendants(n, out = []) { n.childNodes.forEach((c) => { if (c.nodeType === 1) { out.push(c); descendants(c, out); } }); return out; }
function queryAll(rootNode, sel) {
  const parts = sel.trim().split(/\s+/).map(parseCompound);
  return descendants(rootNode).filter((e) => {
    if (!matchCompound(e, parts[parts.length - 1])) return false;
    let i = parts.length - 2, p = e.parentNode;
    while (i >= 0 && p) { if (matchCompound(p, parts[i])) i--; p = p.parentNode; }
    return i < 0;
  });
}
function parseHTML(html, into) {
  html = html.replace(/<!--[\s\S]*?-->/g, "").replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, "");
  const body = html.slice(html.search(/<body\b/i));
  let cur = into;
  const re = /<(\/?)([a-zA-Z0-9]+)([^>]*)>|([^<]+)/g;
  let m;
  while ((m = re.exec(body))) {
    if (m[4] !== undefined) { cur.appendChild(new Text(m[4].replace(/&[a-z#0-9]+;/gi, " "))); continue; }
    const [, close, tag, rest] = m;
    if (tag.toLowerCase() === "body") continue;
    if (close) { if (cur.parentNode) cur = cur.parentNode; continue; }
    const e = new Element(tag);
    rest.replace(/([\w:-]+)(?:="([^"]*)")?/g, (_, k, v) => { e.setAttribute(k, v === undefined ? "" : v); return ""; });
    cur.appendChild(e);
    if (!VOID.has(tag.toLowerCase()) && !/\/\s*$/.test(rest)) cur = e;
  }
}
const doc = new Element("#document");
doc.body = new Element("body");
doc.appendChild(doc.body);
doc.activeElement = doc.body;
doc.createElement = (t) => new Element(t);
doc.createTextNode = (t) => new Text(String(t));
doc.getElementById = (id) => descendants(doc).find((e) => e.id === id) || null;
parseHTML(read("index.html"), doc.body);

/* ---- fixtures ---------------------------------------------------------- */
const links = JSON.parse(read("links.json"));
const recipes = JSON.parse(read("recipes.json"));
function status(over) {
  return Object.assign({
    posture: { known: true, label: "baseline", tier: "1" },
    route: { default_route: true, interface: "eth0" },
    outbound: { allowed: true, state: "ok", headline: "Link present via eth0", detail: "", remedy: "" },
    geoip: { available: false, reason: "not installed", remedy: "sudo orionx-optional install geoip" },
    bus: { present: true },
    deck: { hostname: "deck", primary_ipv4: "192.0.2.5", primary_iface: "eth0", cpu_pct: 97, mem: { used_pct: 50 },
            disk: { used_pct: 86 },
            levels: { cpu: { level: "red" }, mem: { level: "ok" }, disk: { level: "amber" } } },
    optional: { groups: [{ id: "network", name: "Network & hunting" }],
                tools: [{ id: "zeek", group: "network", name: "Zeek", blurb: "sensor", state: "active" },
                        { id: "geoip", group: "network", name: "GeoIP", blurb: "labels", state: "not_installed" }] },
    engine: { autonomy: { classes: [{ id: "block_ip", summary: "drop", level: "off", set: false }] },
              warmup: { enabled_at_boot: false, last_run: null, log: "/var/log/w.log", now: "nebula warmup" } },
  }, over || {});
}
let current = status();
let ticker = null;
const ctx = {
  document: doc, console, Promise, JSON, Math, Date, String, Object, Array, TextEncoder,
  btoa: (s) => Buffer.from(s, "binary").toString("base64"),
  location: { protocol: "http:" }, navigator: {},
  setTimeout: () => 0, setInterval: (fn) => { ticker = fn; return 1; },
  fetch: (url) => {
    const body = url.startsWith("api/status.json") ? current : url === "links.json" ? links
               : url === "recipes.json" ? recipes : null;
    return Promise.resolve({ ok: body !== null, status: body ? 200 : 404, json: () => Promise.resolve(body) });
  },
};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(read("app.js"), ctx, { filename: "app.js" });
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setImmediate(r)); };
(doc.listeners.DOMContentLoaded || []).forEach((fn) => fn());
await settle();

/* ---- helpers over the rendered page ------------------------------------ */
const SECS = ["sec-local", "sec-recipes", "sec-install", "sec-engine", "sec-online"];
const visible = (id) => { for (let n = doc.getElementById(id); n; n = n.parentNode) if (n.hidden) return false; return true; };
const cards = (grid) => doc.getElementById(grid).querySelectorAll(".card").length;
const shownSections = () => SECS.filter(visible);
const chips = (row) => doc.getElementById(row) ? doc.getElementById(row).querySelectorAll("button") : [];
const label = (b) => b.firstChild && b.firstChild.nodeType === 1 ? b.firstChild.textContent : b.textContent;
const chip = (row, l) => chips(row).find((b) => label(b) === l);
const status_line = () => (doc.getElementById("filter-status") || { textContent: "" }).textContent;
const byCat = {};
links.online.forEach((o) => { byCat[o.category] = (byCat[o.category] || 0) + 1; });

try {   // a page whose markup lacks a control fails here, it does not crash the run
console.log("[initial render]");
ck(shownSections().length === 5, "every section is visible before any filter", shownSections());
ck(cards("grid-online") === links.online.length, `all ${links.online.length} off-deck cards drawn`, cards("grid-online"));
ck(cards("grid-local") === links.local.length, `all ${links.local.length} local cards drawn`, cards("grid-local"));
ck(chips("filters").length === 6, "the show row has all + five sections", chips("filters").map(label));
ck(chips("topics").length === Object.keys(byCat).length + 1, "the topic row has 'any topic' + one chip per off-deck category",
   chips("topics").map(label));
ck(chips("filters").concat(chips("topics")).every((b) => b.getAttribute("aria-pressed") !== null && b.getAttribute("type") === "button"),
   "every chip is a real button with aria-pressed");
ck(/Showing \d+ entries in every section/.test(status_line()), "status line says what is shown", status_line());

console.log("[every topic chip changes what is on screen]");
const CAT_LABEL = ctx.CAT_LABEL || {};
for (const cat of Object.keys(byCat)) {
  const l = CAT_LABEL[cat] || cat;
  const b = chip("topics", l);
  if (!b) { ck(false, `chip for ${cat}`, chips("topics").map(label)); continue; }
  b.focus(); b.click();
  const same = chip("topics", l) === b;
  ck(byCat[cat] >= 1 && cards("grid-online") === byCat[cat] &&
     shownSections().join() === "sec-online" && b.getAttribute("aria-pressed") === "true" && same &&
     doc.activeElement === b && status_line().includes(String(byCat[cat])),
     `topic '${l}': ${byCat[cat]} card(s), only off-deck shown, pressed, focus kept, status says so`,
     { cards: cards("grid-online"), shown: shownSections(), status: status_line(), focusKept: doc.activeElement === b });
}

console.log("[every show chip changes what is on screen]");
for (const [l, sec] of [["on deck", "sec-local"], ["recipes", "sec-recipes"], ["optional", "sec-install"],
                        ["engine", "sec-engine"], ["off-deck", "sec-online"]]) {
  const b = chip("filters", l);
  if (!b) { ck(false, `show chip '${l}'`, chips("filters").map(label)); continue; }
  b.click();
  ck(shownSections().join() === sec && b.getAttribute("aria-pressed") === "true" &&
     /other sections are hidden/.test(status_line()), `show '${l}' leaves only ${sec}`, shownSections());
}
ck(cards("grid-online") === links.online.length, "picking a section clears the topic", cards("grid-online"));
(chip("filters", "all") || { click() {} }).click();
ck(shownSections().length === 5 && !doc.getElementById("filter-status").querySelector("button"),
   "'all' restores every section and hides 'clear filters'");

console.log("[search, empty state, clear]");
const q = doc.getElementById("q");
q.value = "zzz-no-such-thing"; q.dispatch("input");
ck(/^Nothing to show/.test(status_line()) && doc.querySelectorAll("p.empty").length >= 2,
   "a search that matches nothing says so, and each empty grid says so", status_line());
ck(chips("filters").every((b) => b.lastChild.textContent === "0"), "chip counts follow the search");
(doc.getElementById("filter-status") && doc.getElementById("filter-status").querySelector("button") || { click() {} }).click();
ck(q.value === "" && shownSections().length === 5 && cards("grid-online") === links.online.length,
   "'clear filters' resets search, section and topic");
q.value = "shodan"; q.dispatch("input");
const esc1 = q.dispatch("keydown", { key: "Escape" });
ck(q.value === "" && esc1.defaultPrevented, "Esc in the search box clears it");
(chip("topics", CAT_LABEL.methodology || "methodology") || { click() {} }).click();
q.dispatch("keydown", { key: "Escape" });
ck(shownSections().length === 5 && doc.activeElement === q, "Esc on an empty search clears section + topic, focus stays in search");
q.focus(); doc.activeElement = doc.body;
const slash = doc.dispatch("keydown", { key: "/", target: doc.body });
ck(doc.activeElement === q && slash.defaultPrevented, "'/' focuses the search box");

console.log("[strip and banners]");
const strip = doc.getElementById("strip").querySelectorAll(".chip").map((c) => c.textContent + "|" + c.firstChild.className);
ck(strip.some((s) => s.startsWith("cpu 97%") && s.endsWith("dot stop")) &&
   strip.some((s) => s.startsWith("disk 86%") && s.endsWith("dot warn")) &&
   strip.some((s) => s.startsWith("mem 50%") && s.endsWith("dot go")),
   "cpu/mem/disk are coloured from status.deck.levels (deck_vitals), not local lines", strip);
ck(strip.some((s) => s.startsWith("geoip none") && s.endsWith("dot ")), "missing GeoIP is a neutral chip", strip);
ck(doc.getElementById("banners").children.length === 0, "no banner when nothing is wrong (GeoIP absent is the default)");

console.log("[the 15 s refresh leaves the cards alone unless they changed]");
const before = doc.getElementById("grid-online").firstChild;
current = status({ deck: Object.assign({}, current.deck, { cpu_pct: 12 }) });
ticker(); await settle();
ck(doc.getElementById("grid-online").firstChild === before, "a vitals-only change redraws the strip, not the cards");
current = status({ outbound: { allowed: false, state: "no-route", headline: "No route", detail: "d", remedy: "r" } });
ticker(); await settle();
ck(doc.getElementById("grid-online").firstChild !== before &&
   doc.getElementById("grid-online").querySelector("button.dead") !== null &&
   doc.getElementById("banners").children.length === 1,
   "an outbound change redraws the cards (links disabled) and raises the banner");

} catch (e) { ck(false, "the checks ran to the end", String(e)); }

console.log(bad ? `FAIL: ${bad} check(s)` : "all checks passed");
process.exit(bad ? 1 : 0);
