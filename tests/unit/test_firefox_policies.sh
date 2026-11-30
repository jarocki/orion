#!/usr/bin/env bash
# shellcheck shell=bash
#
# Firefox enterprise policy (security F16; QA D2 on the 1296c1b ISO)
#
# @decision DEC-PHASE12-104
# @title Firefox ships an enterprise policy that keeps the browser quiet on a
#   hostile network
# @status accepted
# @rationale No policies.json shipped, so Firefox phoned Mozilla (telemetry,
#   studies/Normandy, captive-portal probe), its DoH behaviour followed the
#   rollout, and WebRTC could reveal LAN addresses to visited sites.
#   /usr/lib/firefox-esr/distribution/policies.json (JSON has no comments,
#   so the decision lives here) locks: telemetry and studies off, no
#   default-browser check, Pocket off, captive-portal probe off, network
#   prediction and link prefetch off, DoH OFF and locked (DNS follows the
#   system resolver; the trade-off — a hostile DHCP resolver sees lookups —
#   is explicit rather than left to a rollout), and WebRTC limited to the
#   default address with no host candidates and no non-proxied UDP when a
#   proxy is set. Verified only as policy content; Firefox's own
#   about:policies on a deck is the runtime check.
#
# @decision DEC-PHASE13-116
# @title Every Firefox on the deck makes no connection the operator did not ask for
# @status accepted
# @category SECURITY
# @rationale QA D2 (1296c1b ISO, Tier 2): opening the Workbench made Firefox
#   contact push, aus5, AMO, Normandy, MLS geolocation, remote settings and
#   its CDN, content-signature, Safe Browsing, Google's Widevine/update hosts,
#   openh264, detectportal and Cloudflare DoH — internet bytes 6 KiB ->
#   66.5 MiB in about five minutes — while the Workbench banner said off-deck
#   links were disabled because contacting the network announces the deck.
#   Reproduced in a debian:trixie container with firefox-esr 153.8.0esr-1~deb13u1
#   (fresh profile, idle on the Workbench, 300 s, tcpdump on the only
#   non-loopback interface): 16 distinct names looked up, 36.9 MB on the wire,
#   profile 124 MB. The deck's posture promises are about what the deck
#   sends, so the policy is image-wide: it applies to every Firefox on the
#   deck, not only the Workbench profile. Browsing a site on purpose still
#   works; what stops is everything Firefox does on its own. Mechanism, in
#   order of preference: (1) first-class policies — app, system add-on and
#   extension updates off; DisableRemoteSettingsAndAcceptSecurityConsequences
#   (one switch that stops remote settings and with it Normandy recipes,
#   CRLite filters, intermediates, the tracking-protection lists, which now
#   come over remote settings, and search-config updates);
#   DisableRemoteImprovements (Nimbus rollouts); telemetry, studies,
#   feedback, accounts, IP-protection, AI features (AIControls Default
#   blocked, which also turns off Translations — they download models), EME
#   (Widevine is fetched from Google), captive portal, DoH off and locked,
#   network prediction, search and Firefox Suggest suggestions, the new-tab
#   feeds and onboarding messages; (2) a locked Preferences block for what
#   has no first-class policy: Safe Browsing off with every provider's
#   update/gethash URL emptied, GMP (openh264, Widevine) manager off,
#   geolocation and region lookups off, Web Push off, the connectivity
#   service (its DNS checks of example.org and ipv4only.arpa) off, DNS and
#   link prefetch and speculative connections off, hyperlink-audit pings off,
#   OCSP off. Every key in (2) is inside the Preferences policy's allowlist
#   in ESR 153's Policies.sys.mjs (checked below): prefs outside it, such as
#   services.settings.* or security.remote_settings.*, are silently refused
#   by Firefox, which is why remote settings goes through (1). The new-tab
#   wallpapers and the hidden about:newtab preload are off too: with remote
#   settings disabled, the bundled wallpaper list still fetched its images
#   from the settings CDN. (3) One thing neither can reach: Normandy's
#   RecipeRunner runs on each profile's first run (every boot for the
#   Workbench's tmpfs profile) and fetched normandy.cdn.mozilla.net and
#   classify-client.services.mozilla.com; DisableFirefoxStudies blocks only
#   the study actions and app.normandy.* is outside the allowlist. Those two
#   prefs live in /etc/firefox-esr/orionx-quiet.js (Debian reads every *.js
#   there; "locked" locks), and the test below fails if that file ever holds
#   a pref policies.json could carry or one both files set — so each pref
#   still has exactly one authority. DisablePocket is gone: ESR 153 has no
#   Pocket and the policy is a no-op there. Every lock of the block above
#   is kept. (That block is filed under DEC-PHASE12-104, an id it shares with
#   the canonical nftables decision and the sshd one; the collision predates
#   this change, so this one takes a new id rather than editing a shared one.)
#
#   Trade-offs, stated rather than hidden. No Safe Browsing: no phishing or
#   malware interstitials, and downloads are not reputation-checked — the
#   operator is a responder who opens hostile pages on purpose, and every
#   Safe Browsing update or lookup is a Google beacon from the deck.
#   security.OCSP.enabled 0: OCSP queries are plaintext HTTP to the CA's
#   responder on first visit to each TLS site, naming the site to the CA and
#   anyone on path; stapled OCSP (security.ssl.enable_ocsp_stapling, left
#   on) costs no extra connection. With CRLite also off (it rides remote
#   settings), revocation is checked only through stapling and the OneCRL,
#   intermediates and add-on blocklist dumps that ship inside each
#   firefox-esr build (browser/omni.ja defaults/settings) — as fresh as the
#   ISO's Firefox. No EME: DRM video does not play. No geolocation, no
#   Translations, no search suggestions. Tracking-protection lists are no
#   longer refreshed; Total Cookie Protection (state partitioning) is not
#   list-based and stays on.
#
#   Verified in the same container (tests/integration/test-firefox-quiet.sh
#   repeats all of it): via Marionette, Firefox reports all 28 policies
#   active, all 65 Preferences at their value and locked, app.normandy.*
#   locked off from /etc/firefox-esr, remote settings skipped, and an empty
#   PolicyFailures list. Idle capture, 300 s, policies without (3) and the
#   wallpaper prefs: 5 names (Normandy, classify-client, the settings server
#   and its attachments CDN), 0.98 MB, profile 39 MB. With them, MOZ_LOG
#   nsHttp + nsHostResolver over 60 s: no request and no lookup for any
#   host but 127.0.0.1 — in the baseline capture every lookup and new
#   connection came within 35 s of start. This test only proves the file says
#   so; about:policies on a booted deck is the runtime check.
#
# Usage: bash tests/unit/test_firefox_policies.sh

set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
P="$ROOT/iso/config/includes.chroot/usr/lib/firefox-esr/distribution/policies.json"
SYSPREF="$ROOT/iso/config/includes.chroot/etc/firefox-esr/orionx-quiet.js"
PYTHONDONTWRITEBYTECODE=1 python3 - "$P" "$SYSPREF" <<'PY'
import json, re, sys
fails = 0
def check(desc, ok):
    global fails
    print(("  PASS: " if ok else "  FAIL: ") + desc)
    fails += 0 if ok else 1
try:
    pol = json.load(open(sys.argv[1]))["policies"]
except Exception as e:  # noqa: BLE001 - report the real error
    print(f"  FAIL: policies.json parses ({e})"); sys.exit(1)
check("policies.json parses", True)

# --- first-class policies (DEC-PHASE13-116 part 1) --------------------------
TRUE = ("DisableAppUpdate", "DisableSystemAddonUpdate",
        "DisableRemoteSettingsAndAcceptSecurityConsequences", "DisableRemoteImprovements",
        "DisableTelemetry", "DisableFirefoxStudies", "DisableFeedbackCommands",
        "DisableAccounts", "DontCheckDefaultBrowser", "SkipTermsOfUse")
FALSE = ("AppAutoUpdate", "BackgroundAppUpdate", "ExtensionUpdate", "CaptivePortal",
         "NetworkPrediction", "IPProtectionAvailable", "SearchSuggestEnabled",
         "OfferToSaveLogins", "VisualSearchEnabled")
for k in TRUE:
    check(f"{k} is true", pol.get(k) is True)
for k in FALSE:
    check(f"{k} is false", pol.get(k) is False)
for k in ("DNSOverHTTPS", "EncryptedMediaExtensions"):
    v = pol.get(k, {})
    check(f"{k} off and locked", v.get("Enabled") is False and v.get("Locked") is True)
ai = pol.get("AIControls", {}).get("Default", {})
check("AIControls default blocked and locked (no model downloads)",
      ai.get("Value") == "blocked" and ai.get("Locked") is True)
home = pol.get("FirefoxHome", {})
check("FirefoxHome feeds off and locked",
      home.get("Locked") is True and not any(home.get(k) for k in (
          "TopSites", "SponsoredTopSites", "Highlights", "Pocket", "Stories",
          "SponsoredPocket", "SponsoredStories", "Snippets", "Weather")))
sug = pol.get("FirefoxSuggest", {})
check("FirefoxSuggest off and locked",
      sug.get("Locked") is True and not any(sug.get(k) for k in (
          "WebSuggestions", "SponsoredSuggestions", "ImproveSuggest", "OnlineEnabled")))
msg = pol.get("UserMessaging", {})
check("UserMessaging recommendations off, onboarding skipped, locked",
      msg.get("Locked") is True and msg.get("SkipOnboarding") is True and not any(msg.get(k) for k in (
          "WhatsNew", "ExtensionRecommendations", "FeatureRecommendations",
          "UrlbarInterventions", "MoreFromMozilla", "FirefoxLabs")))

# --- locked Preferences (DEC-PHASE13-116 part 2) ----------------------------
prefs = pol.get("Preferences", {})
CRITICAL = {
    # WebRTC (DEC-PHASE12-104)
    "media.peerconnection.ice.default_address_only": True,
    "media.peerconnection.ice.no_host": True,
    "media.peerconnection.ice.proxy_only_if_behind_proxy": True,
    # Safe Browsing
    "browser.safebrowsing.malware.enabled": False,
    "browser.safebrowsing.phishing.enabled": False,
    "browser.safebrowsing.downloads.enabled": False,
    "browser.safebrowsing.downloads.remote.enabled": False,
    "browser.safebrowsing.provider.google4.updateURL": "",
    "browser.safebrowsing.provider.google4.gethashURL": "",
    "browser.safebrowsing.provider.google5.updateURL": "",
    "browser.safebrowsing.provider.google5.gethashURL": "",
    "browser.safebrowsing.provider.mozilla.updateURL": "",
    # GMP: openh264 + Widevine
    "media.gmp-manager.updateEnabled": False,
    "media.gmp-manager.url": "",
    "media.gmp-provider.enabled": False,
    "media.gmp-gmpopenh264.enabled": False,
    "media.gmp-widevinecdm.enabled": False,
    # geolocation / region
    "geo.enabled": False,
    "geo.provider.network.url": "",
    "browser.region.update.enabled": False,
    "browser.region.network.url": "",
    # push
    "dom.push.enabled": False,
    "dom.push.connection.enabled": False,
    # connectivity / captive portal / prefetch / speculative
    "network.connectivity-service.enabled": False,
    "network.captive-portal-service.enabled": False,
    "network.prefetch-next": False,
    "network.dns.disablePrefetch": True,
    "network.predictor.enabled": False,
    "network.http.speculative-parallel-limit": 0,
    "browser.urlbar.speculativeConnect.enabled": False,
    "browser.places.speculativeConnect.enabled": False,
    "browser.send_pings": False,
    # revocation
    "security.OCSP.enabled": 0,
    # add-ons
    "extensions.getAddons.cache.enabled": False,
    "extensions.systemAddon.update.enabled": False,
    # telemetry / new tab
    "datareporting.policy.dataSubmissionEnabled": False,
    "browser.newtabpage.activity-stream.feeds.topsites": False,
    "browser.newtabpage.activity-stream.feeds.section.topstories": False,
    "browser.topsites.contile.enabled": False,
}
for k, want in CRITICAL.items():
    v = prefs.get(k, {})
    check(f"pref {k} = {json.dumps(want)}, locked",
          type(v.get("Value")) is type(want) and v.get("Value") == want and v.get("Status") == "locked")
check("every Preferences entry is locked",
      all(isinstance(v, dict) and v.get("Status") == "locked" for v in prefs.values()))

# Firefox ESR 153 (firefox-esr 153.8.0esr-1~deb13u1, browser/omni.ja
# modules/policies/Policies.sys.mjs, Preferences.onBeforeAddons) refuses any
# pref outside this allowlist, silently from the operator's point of view.
# A key outside it here is a key that does nothing on the deck.
ALLOWED_PREFIXES = (
    "accessibility.", "alerts.", "app.update.", "browser.", "datareporting.policy.",
    "devtools.", "dom.", "extensions.", "general.autoScroll", "general.smoothScroll",
    "geo.", "gfx.", "identity.fxaccounts.toolbar.", "intl.", "keyword.enabled",
    "layers.", "layout.", "mathml.disabled", "media.", "network.", "pdfjs.", "places.",
    "pref.", "print.", "privacy.baselineFingerprintingProtection",
    "privacy.fingerprintingProtection", "privacy.globalprivacycontrol.enabled",
    "privacy.userContext.enabled", "privacy.userContext.ui.enabled", "sidebar.", "signon.",
    "spellchecker.", "svg.context-properties.content.enabled", "svg.disabled",
    "toolkit.legacyUserProfileCustomizations.stylesheets", "ui.", "webgl.disabled",
    "webgl.force-enabled", "widget.", "xpinstall.enabled", "xpinstall.whitelist.required")
ALLOWED_SECURITY = {
    "security.block_fileuri_script_with_wrong_mime", "security.csp.reporting.enabled",
    "security.default_personal_cert", "security.disable_button.openCertManager",
    "security.disable_button.openDeviceManager", "security.insecure_connection_text.enabled",
    "security.insecure_connection_text.pbmode.enabled",
    "security.mixed_content.block_active_content", "security.mixed_content.block_display_content",
    "security.mixed_content.upgrade_display_content", "security.osclientcerts.autoload",
    "security.OCSP.enabled", "security.OCSP.require",
    "security.pki.certificate_transparency.disable_for_hosts",
    "security.pki.certificate_transparency.disable_for_spki_hashes",
    "security.pki.certificate_transparency.mode", "security.ssl.enable_ocsp_stapling",
    "security.ssl.errorReporting.enabled", "security.ssl.require_safe_negotiation",
    "security.storage.encryption.sqlite.enabled", "security.tls.enable_0rtt_data",
    "security.tls.hello_downgrade_check", "security.tls.version.enable-deprecated",
    "security.warn_submit_secure_to_insecure",
    "security.webauthn.always_allow_direct_attestation"}
BLOCKED = {"app.update.channel", "app.update.lastUpdateTime", "app.update.migrated",
           "browser.vpn_promo.disallowed_regions"}
refused = [k for k in prefs if k in BLOCKED or (
    k.startswith("security.") and k not in ALLOWED_SECURITY) or (
    not k.startswith("security.") and not k.startswith(ALLOWED_PREFIXES))]
check(f"every Preferences key is one ESR 153 accepts (refused: {refused})", not refused)
check("no no-op Pocket policy (ESR 153 has no Pocket)", "DisablePocket" not in pol)

# --- /etc/firefox-esr/orionx-quiet.js: only what the policy engine refuses ---
try:
    text = open(sys.argv[2], encoding="utf-8").read()
except OSError as e:
    text = ""; check(f"orionx-quiet.js readable ({e})", False)
body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("//"))
sys_prefs = re.findall(r'^pref\("([^"]+)",\s*(.+?)\);\s*$', body, re.M)
check("orionx-quiet.js has only pref(...) lines",
      len(sys_prefs) == len([l for l in body.splitlines() if l.strip()]))
names = [k for k, _ in sys_prefs]
check("Normandy is off and locked there (no policy can do it in ESR 153)",
      ("app.normandy.enabled", "false, locked") in sys_prefs and
      ("app.normandy.api_url", '"", locked') in sys_prefs)
check("every pref there is locked", all(v.endswith(", locked") for _, v in sys_prefs))
accepted = [k for k in names if k not in BLOCKED and (
    (k.startswith("security.") and k in ALLOWED_SECURITY) or
    (not k.startswith("security.") and k.startswith(ALLOWED_PREFIXES)))]
check(f"nothing there that policies.json could carry (would be two authorities: {accepted})", not accepted)
check("no pref in both files", not (set(names) & set(prefs)))
print(f"\nResults: {fails} failed")
sys.exit(1 if fails else 0)
PY
