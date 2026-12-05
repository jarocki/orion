// Orion-X: the prefs Firefox's enterprise policy engine will not set.
//
// /usr/lib/firefox-esr/distribution/policies.json is the authority for what
// any Firefox on this deck may contact (DEC-PHASE13-116, the decision lives in
// tests/unit/test_firefox_policies.sh). This file holds ONLY prefs that its
// Preferences policy refuses (outside the ESR 153 allowlist) and that no
// first-class policy covers. tests/unit/test_firefox_policies.sh fails if a
// pref here could have gone into policies.json, or appears in both.
//
// Debian's firefox-esr reads every *.js in /etc/firefox-esr/ as a default-
// pref file; the third argument "locked" locks the pref.

// Normandy's RecipeRunner runs on every profile's first run — every boot, for
// the Workbench profile on tmpfs — and fetches normandy.cdn.mozilla.net and
// classify-client.services.mozilla.com. DisableFirefoxStudies only blocks the
// study actions, and app.normandy.* is outside the Preferences allowlist.
pref("app.normandy.enabled", false, locked);
pref("app.normandy.api_url", "", locked);
