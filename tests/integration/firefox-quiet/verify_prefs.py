"""Runs INSIDE the container (test-firefox-quiet.sh, DEC-PHASE13-116).

Starts firefox-esr with Marionette on a fresh profile prepared exactly as the
Workbench launcher prepares it, then asks Firefox itself which policies are
active, every pref's effective value and lock state, and what the policy
engine reported as failures (what about:policies#errors lists). Exit 1 on any
gap. Expects policies.json and /etc/firefox-esr/*.js already installed."""
import json
import socket
import subprocess
import sys
import time

sys.path.insert(0, "/wt/scripts/osint")
import workbench_browser as WB  # noqa: E402

pol = json.load(open("/usr/lib/firefox-esr/distribution/policies.json"))["policies"]
prof = "/run/user/0/verify-profile"
WB.prepare_profile(prof)
with open(prof + "/user.js", "a") as fh:
    # Marionette would otherwise apply its own "recommended" prefs on top.
    fh.write('user_pref("remote.prefs.recommended", false);\n')
ff = subprocess.Popen(["firefox-esr", "--headless", "--marionette", "-remote-allow-system-access",
                       "--profile", prof, "about:blank"],
                      stdout=open("/out/verify-ff.log", "w"), stderr=subprocess.STDOUT)
for _ in range(120):
    try:
        s = socket.create_connection(("127.0.0.1", 2828))
        break
    except OSError:
        time.sleep(0.5)
else:
    raise SystemExit("Marionette never listened on :2828")


def recv():
    """One Marionette packet: '<length>:<json>'."""
    buf = b""
    while b":" not in buf:
        buf += s.recv(1)
    n, rest = buf.split(b":", 1)
    while len(rest) < int(n):
        rest += s.recv(int(n) - len(rest))
    return json.loads(rest)


recv()
mid = 0


def cmd(name, params):
    global mid
    mid += 1
    body = json.dumps([0, mid, name, params]).encode()
    s.sendall(b"%d:%s" % (len(body), body))
    r = recv()
    if r[2]:
        raise SystemExit("marionette error: %r" % (r[2],))
    return r[3]


cmd("WebDriver:NewSession", {"capabilities": {}})
cmd("Marionette:SetContext", {"value": "chrome"})
time.sleep(8)   # let delayed-startup policy work and timers settle
keys = sorted(set(pol["Preferences"]) | set(WB.WORKBENCH_PREFS) | {
    "browser.translations.enable", "identity.fxaccounts.enabled", "app.update.enabled",
    "extensions.update.enabled", "network.trr.mode", "media.eme.enabled",
    "browser.ipProtection.enabled", "datareporting.healthreport.uploadEnabled",
    "network.captive-portal-service.enabled", "browser.ml.chat.enabled", "app.normandy.enabled", "app.normandy.api_url"})
script = """
const keys = arguments[0]; const out = {status: Services.policies.status,
  active: Object.keys(Services.policies.getActivePolicies()).sort(), prefs: {}, errors: []};
for (const k of keys) {
  const t = Services.prefs.getPrefType(k);
  const v = t == 32 ? Services.prefs.getStringPref(k) : t == 64 ? Services.prefs.getIntPref(k)
          : t == 128 ? Services.prefs.getBoolPref(k) : null;
  out.prefs[k] = {value: v, locked: Services.prefs.prefIsLocked(k)};
}
for (const f of ["remoteSettings", "NimbusRollouts", "Shield", "SysAddonUpdate", "appUpdate", "feedbackCommands"])
  out["isAllowed." + f] = Services.policies.isAllowed(f);
const {Utils} = ChromeUtils.importESModule("resource://services-settings/Utils.sys.mjs");
out.remoteSettingsSkipped = Utils.shouldSkipRemoteActivity;
for (const m of Services.console.getMessageArray() || []) {
  const t = (m.message || m.errorMessage || "") + "";
  if (/polic|Preference/i.test(t)) out.errors.push(t.slice(0, 300));
}
try {
  const {PolicyFailures} = ChromeUtils.importESModule("resource://gre/modules/PoliciesHelpers.sys.mjs");
  out.failures = PolicyFailures.getAll();
} catch (ex) { out.failures = "PolicyFailures unavailable: " + ex; }
try {
  const st = Cc["@mozilla.org/consoleAPI-storage;1"].getService(Ci.nsIConsoleAPIStorage);
  for (const e of st.getEvents()) {
    const t = (e.arguments || []).map(a => String(a)).join(" ");
    if (/polic|Preference/i.test(t) && (e.level == "error" || e.level == "warn")) out.errors.push(e.level + ": " + t.slice(0, 300));
  }
} catch (ex) { out.errors.push("consoleAPI-storage unavailable: " + ex); }
return out;"""
r = cmd("WebDriver:ExecuteScript", {"script": script, "args": [keys]})["value"]
json.dump(r, open("/out/verify-prefs.json", "w"), indent=1, sort_keys=True)
cmd("Marionette:Quit", {"flags": ["eForceQuit"]})
ff.wait(timeout=30)
want = dict(pol["Preferences"])
bad = [(k, want[k]["Value"], r["prefs"][k]) for k in want
       if r["prefs"][k]["value"] != want[k]["Value"] or not r["prefs"][k]["locked"]]
wb_bad = [(k, v, r["prefs"][k]) for k, v in WB.WORKBENCH_PREFS.items() if r["prefs"][k]["value"] != v]
print("policy engine status:", r["status"], "(nsIEnterprisePolicies: 1 = ACTIVE, 2 = FAILED)")
print("active policies (%d):" % len(r["active"]), " ".join(r["active"]))
missing = sorted(set(pol) - set(r["active"]))
print("policies in policies.json Firefox did NOT activate:", missing or "none")
print("Preferences-policy prefs not at their value+locked: %d of %d" % (len(bad), len(want)), bad)
print("Workbench user.js prefs not in effect: %d of %d" % (len(wb_bad), len(WB.WORKBENCH_PREFS)), wb_bad)
for k in ("isAllowed.remoteSettings", "isAllowed.NimbusRollouts", "isAllowed.Shield",
          "isAllowed.SysAddonUpdate", "isAllowed.appUpdate", "remoteSettingsSkipped"):
    print(k, r[k])
for k in ("app.normandy.enabled", "app.normandy.api_url", "browser.translations.enable", "identity.fxaccounts.enabled", "network.trr.mode",
          "media.eme.enabled", "browser.ipProtection.enabled", "browser.ml.chat.enabled"):
    print(k, r["prefs"][k])
print("policy-engine console errors:", r["errors"] or "none")
print("PolicyFailures.getAll() (what about:policies#errors lists):", json.dumps(r.get("failures")))
normandy_ok = r["prefs"]["app.normandy.enabled"] == {"value": False, "locked": True}
problems = bad or wb_bad or missing or r.get("failures") or not r["remoteSettingsSkipped"] \
    or r["isAllowed.remoteSettings"] is not False or not normandy_ok or r["status"] != 1
print("VERDICT:", "FAIL" if problems else "PASS")
sys.exit(1 if problems else 0)
