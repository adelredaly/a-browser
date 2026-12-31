/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at https://mozilla.org/MPL/2.0/. */

// Window glue: sidebar button, tab keys, window buttons, color scheme, site add-ons, zoom popup, engine/bang pills,
// new-tab focus. Split out of a-browser-sidebar.js 2026-11-26, no code change, same load order.

// Firefox's own "sidebar" toolbar button (CustomizableUI adds it to the toolbar on a profile's second start) only
// toggled Firefox's hidden sidebar: a button that did nothing you could see. It now shows/hides A Browser's sidebar,
// and its pressed look follows A Browser's sidebar.
// 2026-11-27 (Sammy): that top-left button is now the SOUND button (Typing sounds, Background music, volume:
// ABrowserMusic.togglePanel). The sidebar itself still shows/hides with Ctrl+S and floats in at the window's edge.
window.addEventListener("command", (e) => {
  if (e.target?.id !== "sidebar-button" || typeof ABrowserMusic == "undefined") return;
  e.stopImmediatePropagation();
  e.preventDefault();
  ABrowserMusic.togglePanel(e.target);
}, true);
{
  const dress = () => {
    const b = document.getElementById("sidebar-button");
    if (!b) return;
    b.removeAttribute("checked");
    b.setAttribute("tooltiptext", "Sounds");
    b.setAttribute("label", "Sounds");
    b.setAttribute("aria-label", "Sounds");
    // the animated speaker (Pulsoicon), like the gear and the download arrow in the sidebar's bottom row
    if (!b.hasAttribute("a-browser-pulso") && typeof ABrowserSidebar != "undefined" && ABrowserSidebar._makeIcon) {
      const svg = ABrowserSidebar._makeIcon("volume-2", { size: 16, trigger: b });
      if (svg) { b.append(svg); b.setAttribute("a-browser-pulso", ""); }
    }
  };
  window.addEventListener("load", () => { dress(); setTimeout(dress, 600); setTimeout(dress, 3000); }, { once: true });
}

// Keyboard in the tab list (night shift 2026-11-24): Up/Down/Home/End move between rows, Enter/Space opens the tab,
// Delete closes it, the Menu key or Shift+F10 opens its menu. Focus stays on the list while you move.
(function aBrowserTabKeys() {
  const list = document.getElementById("a-browser-sidebar-tabs");
  if (!list || typeof ABrowserSidebar == "undefined") { setTimeout(aBrowserTabKeys, 200); return; }
  list.setAttribute("role", "tablist");
  list.setAttribute("aria-orientation", "vertical");
  list.setAttribute("aria-label", "Tabs");
  list.addEventListener("keydown", (e) => {
    const row = e.target.closest?.(".a-browser-side-tab");
    if (!row) return;
    const rows = [...list.querySelectorAll(".a-browser-side-tab")].filter(r => r.getClientRects().length && !r.classList.contains("a-browser-closing"));
    const i = rows.indexOf(row);
    const tab = ABrowserSidebar._rowTabs.get(row);
    const go = (r) => { if (!r) return; rows.forEach(x => { x.tabIndex = -1; }); r.tabIndex = 0; r.focus(); };
    switch (e.key) {
      case "ArrowDown": go(rows[i + 1]); break;
      case "ArrowUp": go(rows[i - 1]); break;
      case "Home": go(rows[0]); break;
      case "End": go(rows[rows.length - 1]); break;
      case "Enter": case " ": if (tab) gBrowser.selectedTab = tab; break;
      case "Delete": {
        if (!tab) return;
        const next = rows[i + 1] || rows[i - 1];
        ABrowserSidebar.closeTabSafely(tab);
        setTimeout(() => next?.isConnected && go(next), 480); // after the close animation and the re-render
        break;
      }
      case "ContextMenu": {
        const r = row.getBoundingClientRect();
        if (tab) ABrowserSidebar.tabMenu(tab, row, r.left + 24, r.bottom);
        break;
      }
      case "F10": if (e.shiftKey) { const r = row.getBoundingClientRect(); if (tab) ABrowserSidebar.tabMenu(tab, row, r.left + 24, r.bottom); break; } return;
      default: return;
    }
    e.preventDefault();
    e.stopPropagation();
  });
})();

// Window buttons (night shift 2026-11-24). A Browser's Arc look drops close / minimize / maximize because a tiling window
// manager (Sammy's Hyprland) handles windows. On a floating desktop (GNOME, KDE, Windows) that left no way to close or
// maximize the window, since A Browser draws its own title bar. Tiling WMs keep the clean look; everyone else gets the buttons.
(function aBrowserWindowButtons() {
  const env = Services.env;
  const desk = `${env.get("XDG_CURRENT_DESKTOP")}:${env.get("XDG_SESSION_DESKTOP")}:${env.get("DESKTOP_SESSION")}`;
  const tiling = ["HYPRLAND_INSTANCE_SIGNATURE", "SWAYSOCK", "I3SOCK", "NIRI_SOCKET"].some(v => env.exists(v)) ||
    /hyprland|sway|i3|river|niri|bspwm|dwm|qtile|awesome|xmonad|herbstluft|leftwm|spectrwm/i.test(desk);
  document.documentElement.toggleAttribute("a-browser-tiling", tiling);
})();

// Light / dark (2026-11-24): A Browser's own UI follows Settings > Appearance (website appearance). Light and Dark are
// explicit; System follows the desktop. [a-browser-light] on the window switches A Browser's CSS palette.
const ABrowserScheme = {
  PREF: "layout.css.prefers-color-scheme.content-override", // 0 dark, 1 light, 2 follow the browser / desktop
  isLight() {
    // See-through always uses the dark glass (Sammy 2026-11-26: light text on Zen-style clear glass; dark text needed a
    // white frost that hid the wallpaper). The Light choice is kept and comes back when see-through is off.
    if (Services.prefs.getBoolPref("a-browser.seethrough.active", false)) return false;
    // A wallpaper theme is dark too (its palette is dark): Light's pastel tiles and black ink clashed with it (Space 1).
    if (Services.prefs.getStringPref("a-browser.theme.wallpaper.path", "")) return false;
    const o = Services.prefs.getIntPref(this.PREF, 2);
    if (o === 1) return true;
    if (o === 0) return false;
    return !window.matchMedia("(prefers-color-scheme: dark)").matches;
  },
  // The user's own choice, ignoring see-through: see-through keeps the dark glass but Light still gets white frosted
  // controls (address bar, page search bars, buttons). Pages read a-browser.seethrough.lightLook (ABrowserSeeThroughChild).
  choseLight() {
    const o = Services.prefs.getIntPref(this.PREF, 2);
    return o === 1 || (o === 2 && !window.matchMedia("(prefers-color-scheme: dark)").matches);
  },
  apply() {
    document.documentElement.toggleAttribute("a-browser-light", this.isLight());
    const chose = this.choseLight();
    document.documentElement.toggleAttribute("a-browser-light-pref", chose);
    if (Services.prefs.getBoolPref("a-browser.seethrough.lightLook", false) !== chose) Services.prefs.setBoolPref("a-browser.seethrough.lightLook", chose);
  },
  init() {
    // Claude in A Browser: every browser window may start it (start() runs once); not gated on "most recent window",
    // which is the welcome tour on a first run (2026-12-18)
    try { ChromeUtils.importESModule("resource:///modules/ABrowserClaude.sys.mjs").ABrowserClaude.start(); } catch (e) { console.error("A Browser Claude:", e); }
    this.apply();
    const obs = () => this.apply();
    Services.prefs.addObserver(this.PREF, obs);
    Services.prefs.addObserver("a-browser.seethrough.active", obs);
    Services.prefs.addObserver("a-browser.theme.wallpaper.path", obs);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", obs);
    window.addEventListener("unload", () => { Services.prefs.removeObserver(this.PREF, obs); Services.prefs.removeObserver("a-browser.seethrough.active", obs); Services.prefs.removeObserver("a-browser.theme.wallpaper.path", obs); mq.removeEventListener("change", obs); }, { once: true });
  },
};
window.ABrowserScheme = ABrowserScheme;
ABrowserScheme.init();

// Site theming is native now (2026-12-01): A Browser Pages / the WhatsApp skin are window actors (ABrowserPages.sys.mjs), not the two
// built-in add-ons any more, so there is no extension background page and no Dark Reader in every page. Existing profiles may
// still hold the two old add-ons: they are switched off here once, or every page would be themed twice.
const ABrowserSiteAddons = {
  IDS: ["site-pages@a-browser.browser", "site-skins@a-browser.browser"],
  async retire() {
    try {
      const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
      for (const id of this.IDS) {
        const a = await AddonManager.getAddonByID(id);
        if (!a) continue;
        if (!a.userDisabled) await a.disable();
        // Built-ins cannot be uninstalled, only disabled; a build without them simply never lists them.
      }
    } catch (e) { console.warn("A Browser site add-ons:", e); }
  },
  init() {
    if (Services.wm.getMostRecentWindow("navigator:browser") === window) {
      try { ChromeUtils.importESModule("resource:///modules/ABrowserPages.sys.mjs").ABrowserPages.start(); } catch (e) { console.error("A Browser Pages:", e); }
      try { ChromeUtils.importESModule("resource:///modules/ABrowserMods.sys.mjs").ABrowserMods.addWindow(window); } catch (e) { console.error("A Browser Mods:", e); }
      setTimeout(() => this.retire(), 5000); // one-time cleanup: never before the first frame (2026-12-16)
    }
  },
};
window.ABrowserSiteAddons = ABrowserSiteAddons;
ABrowserSiteAddons.init();

// A Browser has no Firefox themes (Sammy 2026-12-22). XPIDatabase refuses them, but it only looks again when the ENGINE's version changes,
// and most A Browser updates keep it: so a theme from before is taken out here. The window never showed it anyway (LightweightThemeConsumer).
// A Browser ships no extensions either, so the WhatsApp Stickers one it used to bring goes too. What a person installed is never touched.
const ABrowserNoThemes = {
  DEFAULT: "default-theme@mozilla.org",
  async run() {
    if (Services.wm.getMostRecentWindow("navigator:browser") !== window) return;
    try {
      const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
      const themes = await AddonManager.getAddonsByTypes(["theme"]), own = themes.find(t => t.id === this.DEFAULT);
      if (own && !own.isActive) await own.enable();
      for (const t of themes) if (t !== own) await t.uninstall();
      const old = await AddonManager.getAddonByID("whatsapp-audio-stickers@karabala10");
      if (old?.isBuiltin) await old.uninstall();
    } catch (e) { console.warn("A Browser: old themes", e); }
  },
};
setTimeout(() => ABrowserNoThemes.run(), 2500);

// ---- Zoom popup (2026-11-24, Sammy: zoom % gone from the address bar, "or at least a popup"; the bar should be minimal) ----
// The address bar's zoom badge is hidden for good (browser-shared.css). When the USER zooms (Ctrl +/-, Ctrl+wheel, Ctrl 0,
// the menu: all go through FullZoom.enlarge/reduce/reset), a small pill over the top of the page shows the new size, with
// Reset when it isn't the default, and fades away. Tab switches and page loads never show it.
const ABrowserZoomPopup = {
  HIDE_MS: 1600,
  init() {
    if (typeof FullZoom == "undefined" || FullZoom._aBrowserPopup) return;
    FullZoom._aBrowserPopup = true;
    for (const fn of ["enlarge", "reduce", "reset"]) {
      const orig = FullZoom[fn];
      FullZoom[fn] = function (...args) {
        const browser = args[0] || gBrowser.selectedBrowser;
        const r = orig.apply(this, args);
        Promise.resolve(r).then(() => setTimeout(() => ABrowserZoomPopup.show(browser), 0), () => {});
        return r;
      };
    }
  },
  build() {
    const NS = "http://www.w3.org/1999/xhtml";
    const pop = document.createElementNS(NS, "div");
    pop.id = "a-browser-zoom-pop";
    pop.setAttribute("role", "status");
    pop.setAttribute("aria-live", "polite");
    const value = document.createElementNS(NS, "span");
    value.className = "a-browser-zoom-value";
    const reset = document.createElementNS(NS, "button");
    reset.className = "a-browser-zoom-reset";
    reset.textContent = "Reset";
    reset.addEventListener("click", () => FullZoom.reset());
    pop.append(value, reset);
    pop.addEventListener("mouseenter", () => clearTimeout(this._t));
    pop.addEventListener("mouseleave", () => this.hideLater());
    document.body.append(pop);
    return pop;
  },
  async show(browser) {
    if (browser !== gBrowser.selectedBrowser) return;
    const pop = document.getElementById("a-browser-zoom-pop") || this.build();
    const pct = Math.round(ZoomManager.getZoomForBrowser(browser) * 100);
    let def = 100;
    try { def = Math.round((await window.ABrowserZoom.get()) * 100); } catch (e) {}
    pop.querySelector(".a-browser-zoom-value").textContent = pct + "%";
    pop.querySelector(".a-browser-zoom-reset").hidden = pct === def;
    const box = document.getElementById("tabbrowser-tabbox")?.getBoundingClientRect();
    if (box) { pop.style.left = Math.round(box.left + box.width / 2) + "px"; pop.style.top = Math.round(box.top + 14) + "px"; }
    pop.setAttribute("open", "");
    this.hideLater();
  },
  hideLater() {
    clearTimeout(this._t);
    this._t = setTimeout(() => document.getElementById("a-browser-zoom-pop")?.removeAttribute("open"), this.HIDE_MS);
  },
};
window.ABrowserZoomPopup = ABrowserZoomPopup;
if (document.readyState == "complete") ABrowserZoomPopup.init();
else window.addEventListener("load", () => ABrowserZoomPopup.init(), { once: true });

// (2026-11-25) The new tab page has no search box any more (clock + date instead): search is the address bar, which
// keeps focus on a new tab. The earlier hand-off code was removed with the box.

// (2026-11-25) The address bar stays in place; only its results list widens (browser-shared.css .urlbarView).
// TRAP: never touch gURLBar before the window has loaded: it is a lazy getter, and an early `typeof gURLBar` runs it
// while #urlbar doesn't exist yet and caches null forever, which breaks the whole window.

// Pills take the site's own color (2026-11-25, Sammy: "colorful as the site's icon color, like the video"): the icon's
// dominant color (ABrowserSidebar.brandColor, as for Essentials) as the background, dark or white text by brightness.
function aBrowserPillColor(el, iconUrlOrImg) {
  if (!el || !iconUrlOrImg) return;
  // An <img> that's already loaded: read its pixels directly (a page-icon: URL can't be re-fetched, which left the
  // pill in the accent color for sites Firefox had an icon for, 2026-11-25).
  const got = typeof iconUrlOrImg === "string"
    ? ABrowserSidebar.brandColor(iconUrlOrImg)
    : Promise.resolve().then(() => { try { return ABrowserSidebar.dominantColor(iconUrlOrImg); } catch (e) { return null; } });
  got.then(rgb => {
    if (!rgb || !el.isConnected) return;
    const [r, g, b] = rgb;
    const light = 0.299 * r + 0.587 * g + 0.114 * b > 150;
    el.style.setProperty("--a-browser-pill-bg", `rgb(${r} ${g} ${b})`);
    el.style.setProperty("--a-browser-pill-fg", light ? "#15121f" : "#ffffff");
  });
}
// Search-engine pill (@brave etc.): color from the engine's icon, set on #urlbar for the ::part(button) rule.
(function aBrowserEnginePillColor() {
  if (document.readyState !== "complete") { window.addEventListener("load", aBrowserEnginePillColor, { once: true }); return; }
  const urlbar = document.getElementById("urlbar");
  const update = async () => {
    urlbar.style.removeProperty("--a-browser-pill-bg");
    urlbar.style.removeProperty("--a-browser-pill-fg");
    const name = gURLBar.searchMode?.engineName;
    if (!name) return;
    try {
      const { SearchService } = ChromeUtils.importESModule("moz-src:///toolkit/components/search/SearchService.sys.mjs");
      const engine = SearchService.getEngineByName(name);
      const icon = await engine?.getIconURL?.();
      if (icon) aBrowserPillColor(urlbar, icon);
    } catch (e) {}
  };
  new MutationObserver(update).observe(urlbar, { attributes: true, attributeFilter: ["searchmode"] });
})();

// ---- Bang pill (2026-11-25, Sammy: "please tell me you added the pill to bangs too"): type "!yt" then space, Tab or
// Right, and it becomes a colored "YouTube" pill with the site's icon; what you type next is the query (Enter
// searches that site: ABrowserBangs' provider puts "!yt " back in front). Backspace on an empty field or Esc removes it. ----
(function aBrowserBangPill() {
  if (document.readyState !== "complete") { window.addEventListener("load", aBrowserBangPill, { once: true }); return; }
  const { ABrowserBangs } = ChromeUtils.importESModule("resource:///modules/ABrowserBangs.sys.mjs");
  const input = gURLBar.inputField;
  const NS = "http://www.w3.org/1999/xhtml";
  let pill = null;
  const requery = () => input.dispatchEvent(new Event("input", { bubbles: true }));
  const remove = () => {
    pill?.remove(); pill = null;
    ABrowserBangs.setPill("");
    document.getElementById("urlbar")?.removeAttribute("a-browser-bang");
  };
  const show = (b) => {
    remove();
    ABrowserBangs.setPill(b.trigger);
    pill = document.createElementNS(NS, "span");
    pill.className = "a-browser-bang-pill";
    pill.title = `!${b.trigger}`;
    // The site's real icon: Firefox's icon cache first, then the site's own favicon (the site you're about to search).
    const img = document.createElementNS(NS, "img");
    img.alt = "";
    img.hidden = true;
    // Shown from Firefox's icon cache when it has one, but the COLOR always comes from the icon file itself (a
    // cached page-icon: image can't be read back, which left !r / !amazon purple, 2026-11-25).
    img.addEventListener("load", () => { img.hidden = false; });
    ABrowserBangs.iconFor(b.domain).then(url => { if (url) aBrowserPillColor(pillRef, url); else aBrowserPillColor(pillRef, img); });
    img.addEventListener("error", () => img.remove());
    // page-icon: never fails (an unknown site gets the default globe), so ask the favicon service first.
    (async () => {
      let cached = null;
      try {
        cached = await PlacesUtils.favicons.getFaviconForPage(Services.io.newURI("https://" + b.domain + "/"));
      } catch (e) {}
      img.src = cached ? "page-icon:https://" + b.domain + "/" : (await ABrowserBangs.iconFor(b.domain)) || "";
      if (!img.src) img.remove();
    })();
    const label = document.createElementNS(NS, "span");
    label.textContent = b.name;
    pill.append(img, label);
    const pillRef = pill;
    input.before(pill);
    document.getElementById("urlbar")?.setAttribute("a-browser-bang", "");
  };
  input.addEventListener("keydown", (e) => {
    if (pill) {
      if ((e.key === "Backspace" && input.selectionStart === 0 && input.selectionEnd === 0) || e.key === "Escape") {
        const t = ABrowserBangs.pill;
        remove();
        if (e.key === "Backspace") { e.preventDefault(); input.value = "!" + t; requery(); }
      }
      return;
    }
    const atEnd = input.selectionStart === input.value.length;
    if (e.key === " " || e.key === "Tab" || (e.key === "ArrowRight" && atEnd)) {
      const m = /^!(\S+)$/.exec(input.value);
      const b = m && ABrowserBangs.lookup(m[1]);
      if (!b) return;
      e.preventDefault();
      e.stopPropagation();
      show(b);
      input.value = "";
      requery();
    }
  }, true);
  // The pill belongs to one typing session: gone after a navigation, a tab switch or leaving the bar.
  input.addEventListener("blur", () => setTimeout(() => { if (!gURLBar.focused) remove(); }, 150));
  gBrowser.tabContainer.addEventListener("TabSelect", remove);
  gBrowser.addProgressListener({
    QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]),
    onLocationChange(wp) { if (wp?.isTopLevel) remove(); },
  });
})();

// New tab -> the address bar is focused, ready to type (2026-11-25, Sammy). Ctrl+T already did; A Browser's own "New tab"
// paths (sidebar button, empty space, switching to an empty new tab) did not. One rule for all of them.
(function aBrowserNewTabFocus() {
  if (document.readyState !== "complete") { window.addEventListener("load", aBrowserNewTabFocus, { once: true }); return; }
  const isNewTab = (b) => /^about:a-browser-newtab/.test(b?.currentURI?.spec || "");
  const focusBar = () => {
    if (!isNewTab(gBrowser.selectedBrowser) || gURLBar.focused) return;
    requestAnimationFrame(() => { if (isNewTab(gBrowser.selectedBrowser)) { gURLBar.focus(); gURLBar.select(); } });
  };
  gBrowser.tabContainer.addEventListener("TabSelect", focusBar);
  gBrowser.addProgressListener({
    QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]),
    onLocationChange(wp) { if (wp?.isTopLevel) focusBar(); },
  });
})();

// A Browser updates (2026-12-31): our own feed and our own installer. Firefox's MAR updater is disabled
// in this build (--disable-updater), so this is the only update path the browser has.
(function aBrowserUpdatesStart() {
  try {
    Services.scriptloader.loadSubScript(
      "chrome://browser/content/a-browser-settings/a-browser-updates.js",
      window
    );
    if (window.ABrowserUpdates) {
      window.ABrowserUpdates.maybeCheck();
    }
  } catch (e) {
    // Never let the updater break a window, but never let a failed load look like "nothing happened"
    // either: the same pref the module writes records why it is not there.
    try {
      Services.prefs.setStringPref(
        "abrowser.updates.lastResult",
        ("load-error:" + ((e && (e.name || e)) + ":" + String((e && e.message) || ""))).slice(0, 100)
      );
      Services.prefs.savePrefFile(null);
    } catch (e2) {}
  }
})();
