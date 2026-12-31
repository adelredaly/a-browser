/* A Browser: our own updater.
 *
 * Reads https://adelredaly.github.io/a-browser/updates/latest.json, compares it with the running
 * build, downloads the installer, verifies its SHA-256, asks the user, then closes the browser,
 * runs the installer silently and relaunches.
 *
 * Rules this file keeps:
 *  - nothing is installed unless the SHA-256 matches the feed exactly;
 *  - a failed fetch, a bad feed or a mismatch is silent: the browser just keeps running;
 *  - no prompt unless there really is a newer build;
 *  - the Firefox MAR updater is NOT used and stays disabled in the build.
 */
"use strict";

var ABrowserUpdates = (function () {
  const FEED_URL_DEFAULT = "https://adelredaly.github.io/a-browser/updates/latest.json";
  const PREF_FEED = "abrowser.updates.feedUrl";

  function feedUrl() {
    // The default is our Pages feed. The pref exists so a test or a canary build can point the
    // updater at a staged feed; nothing on the web can set a pref.
    try {
      const v = Services.prefs.getStringPref(PREF_FEED, "");
      return v || FEED_URL_DEFAULT;
    } catch (e) {
      return FEED_URL_DEFAULT;
    }
  }
  const PLATFORM = "windows-x86_64";
  const STARTUP_GRACE_S = 30 * 60; // don't re-check on every window if we checked recently
  const FETCH_TIMEOUT_MS = 15000;
  const PREF_LAST = "abrowser.updates.lastCheckS";
  const PREF_RESULT = "abrowser.updates.lastResult";
  const PREF_ENABLED = "abrowser.updates.enabled";
  let lastDownloadError = "";

  const { IOUtils } = ChromeUtils.importESModule("resource://gre/modules/IOUtils.sys.mjs");
  const { PathUtils } = ChromeUtils.importESModule("resource://gre/modules/PathUtils.sys.mjs");

  function enabled() {
    try {
      return Services.prefs.getBoolPref(PREF_ENABLED, true);
    } catch (e) {
      return true;
    }
  }

  function lastCheckS() {
    try {
      return Services.prefs.getIntPref(PREF_LAST, 0);
    } catch (e) {
      return 0;
    }
  }

  function setResult(what) {
    // No logging noise: the outcome of the last check lives in one pref, so a silent failure can be
    // diagnosed later (about:config) and a test can assert what actually happened.
    try {
      Services.prefs.setStringPref(PREF_RESULT, what);
      Services.prefs.savePrefFile(null);
    } catch (e) {}
  }

  function markChecked() {
    try {
      Services.prefs.setIntPref(PREF_LAST, Math.floor(Date.now() / 1000));
    } catch (e) {}
  }

  function compareVersions(a, b) {
    const pa = String(a).split(/[.-]/).map((x) => parseInt(x, 10) || 0);
    const pb = String(b).split(/[.-]/).map((x) => parseInt(x, 10) || 0);
    for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
      const x = pa[i] || 0;
      const y = pb[i] || 0;
      if (x !== y) {
        return x > y ? 1 : -1;
      }
    }
    return 0;
  }

  function isNewer(feedVersion, feedBuildId) {
    const running = Services.appinfo.version || "";
    const runningBuild = String(Services.appinfo.appBuildID || "");
    // The build id is the reliable comparison: every build reports the Firefox base version for now
    // (162.0.1), so the product version alone cannot tell one build from the next.
    const b = String(feedBuildId || "");
    if (/^\d{14}$/.test(b) && /^\d{14}$/.test(runningBuild)) {
      return b > runningBuild;
    }
    const v = String(feedVersion || "");
    if (!v) {
      return false;
    }
    return compareVersions(v, running) > 0;
  }

  // HTTP through XMLHttpRequest, not fetch. This runs in a chrome window: a system-principal XHR needs
  // no CORS and no AbortController, and those are exactly the pieces that can be missing in a privileged
  // scope. A throw in the old fetch path rejected the whole check before it recorded anything, which is
  // why a real failure looked identical to "no update". Every path here returns a reason.
  function httpGet(url, opts) {
    const asJson = !!(opts && opts.json);
    const timeoutMs = (opts && opts.timeoutMs) || FETCH_TIMEOUT_MS;
    return new Promise(resolve => {
      let xhr;
      try {
        xhr = Cc["@mozilla.org/xmlextras/xmlhttprequest;1"].createInstance(Ci.nsIXMLHttpRequest);
        xhr.open("GET", url, true);
        xhr.timeout = timeoutMs;
        try {
          // Pages serves latest.json with a ~10 minute max-age. Without this a release published two
          // minutes ago is invisible, and then the 30 minute stamp hides it again.
          xhr.channel.loadFlags |= Ci.nsIRequest.LOAD_BYPASS_CACHE;
        } catch (e) {}
        xhr.responseType = asJson ? "text" : "arraybuffer";
      } catch (e) {
        resolve({ ok: false, reason: "setup " + (e && (e.name || e)) });
        return;
      }
      xhr.onload = () => {
        if (xhr.status < 200 || xhr.status >= 300) {
          resolve({ ok: false, reason: "status " + xhr.status });
          return;
        }
        try {
          resolve({
            ok: true,
            value: asJson ? JSON.parse(xhr.responseText) : new Uint8Array(xhr.response),
          });
        } catch (e) {
          resolve({ ok: false, reason: "parse " + (e && (e.name || e)) });
        }
      };
      xhr.onerror = () => resolve({ ok: false, reason: "network" });
      xhr.ontimeout = () => resolve({ ok: false, reason: "timeout" });
      xhr.onabort = () => resolve({ ok: false, reason: "abort" });
      try {
        xhr.send();
      } catch (e) {
        resolve({ ok: false, reason: "send " + (e && (e.name || e)) });
      }
    });
  }

  function sha256Hex(bytes) {
    // nsICryptoHash rather than crypto.subtle: this runs in a chrome window, and the hash must not
    // depend on WebCrypto being exposed there.
    const hash = Cc["@mozilla.org/security/hash;1"].createInstance(Ci.nsICryptoHash);
    hash.init(Ci.nsICryptoHash.SHA256);
    hash.update(bytes, bytes.length);
    const binary = hash.finish(false);
    let out = "";
    for (let i = 0; i < binary.length; i++) {
      out += binary.charCodeAt(i).toString(16).padStart(2, "0");
    }
    return out;
  }

  async function download(url) {
    const res = await httpGet(url, { json: false, timeoutMs: 15 * 60 * 1000 });
    if (!res.ok) {
      lastDownloadError = res.reason;
      return null;
    }
    return res.value;
  }

  function tempFile(name) {
    return PathUtils.join(PathUtils.tempDir, name);
  }

  async function install(entry) {
    const bytes = await download(entry.url);
    if (!bytes || !bytes.length) {
      setResult("download-failed:" + (lastDownloadError || "empty"));
      return false; // silent: keep the old version, and retry on the next window
    }
    const hash = sha256Hex(bytes);
    if (String(entry.sha256 || "").toLowerCase() !== hash) {
      setResult("hash-mismatch");
      return false; // never install an unverified file
    }
    if (entry.size && Number(entry.size) !== bytes.length) {
      setResult("size-mismatch");
      return false;
    }

    const installer = tempFile("abrowser-update-installer.exe");
    await IOUtils.write(installer, bytes);

    const exe = Services.dirsvc.get("XREExeF", Ci.nsIFile).path;
    // Derive the names, never hardcode them: the install folder is the one this build runs from and the
    // exe name is this build's own file name. Whether to relaunch the new location or the old one is
    // decided inside the cmd, AFTER the install, because before it the new path does not exist yet.
    const exeName = PathUtils.filename(exe);
    const folderName = PathUtils.filename(PathUtils.parent(exe));
    const localAppData = Services.dirsvc.get("LocalAppData", Ci.nsIFile).path;
    const newExe = PathUtils.join(localAppData, folderName, exeName);

    const bat = tempFile("abrowser-update.cmd");
    const script = [
      "@echo off",
      "setlocal",
      // Wait for this browser to be gone: a silent install over a running exe fails, and the old 4 s
      // guess was shorter than the time the browser needs to shut down.
      "set n=0",
      ":wait",
      "set /a n+=1",
      "if %n% gtr 240 goto go",
      'tasklist /fi "imagename eq ' + exeName + '" /fo csv /nh > "%TEMP%\\abrowser-tl.txt" 2>&1',
      // 2 or higher means tasklist itself failed, not that the browser is gone: keep waiting.
      "if errorlevel 2 goto wait",
      'find /i "' + exeName + '" "%TEMP%\\abrowser-tl.txt" >nul',
      "if not errorlevel 1 goto wait",
      ":go",
      // /wait: a 112 MB silent NSIS install takes far longer than the old fixed 3 s wait.
      'start /wait "" "' + installer + '" /S',
      'del /f /q "' + installer + '" >nul 2>&1',
      'if exist "' + newExe + '" (start "" "' + newExe + '") else (start "" "' + exe + '")',
      'del "%~f0" >nul 2>&1',
      "",
    ].join("\r\n");
    await IOUtils.writeUTF8(bat, script);

    const cmd = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile);
    const sysRoot = Services.dirsvc.get("WinD", Ci.nsIFile).path;
    cmd.initWithPath(PathUtils.join(sysRoot, "System32", "cmd.exe"));
    const proc = Cc["@mozilla.org/process/util;1"].createInstance(Ci.nsIProcess);
    proc.init(cmd);
    proc.run(false, ["/c", bat], 2);

    // eForceQuit: the user already chose "Install and restart", so there is nothing left to ask about.
    // Turning their warn-on-close prefs off instead would have taken those warnings away for good.
    Services.startup.quit(Ci.nsIAppStartup.eAttemptQuit | Ci.nsIAppStartup.eForceQuit);
    return true;
  }

  async function check(win, force) {
    try {
      if (!enabled()) {
        setResult("disabled");
        return;
      }
      const now = Math.floor(Date.now() / 1000);
      if (!force && now - lastCheckS() < STARTUP_GRACE_S) {
        setResult("throttled");
        return;
      }
      setResult("checking");

      const res = await httpGet(feedUrl(), { json: true, timeoutMs: FETCH_TIMEOUT_MS });
      if (!res.ok) {
        // offline or the feed did not answer: leave the stamp alone so the next window tries again
        setResult("fetch-failed:" + res.reason);
        return;
      }
      const feed = res.value;
      markChecked();

      if (!feed || !feed.platforms || !feed.platforms[PLATFORM]) {
        setResult("no-platform");
        return;
      }
      const entry = feed.platforms[PLATFORM];
      if (!entry.url || !entry.sha256) {
        setResult("feed-incomplete");
        return;
      }
      if (!isNewer(feed.version, entry.build_id)) {
        setResult("not-newer");
        return;
      }
      setResult("update-available");

      const version = feed.version || entry.build_id;
      const notes = feed.notes ? "\n\n" + feed.notes : "";
      const text =
        "A Browser " + version + " is available. It will close now, install, and open again." + notes;
      const flags =
        Services.prompt.BUTTON_POS_0 * Services.prompt.BUTTON_TITLE_IS_STRING +
        Services.prompt.BUTTON_POS_1 * Services.prompt.BUTTON_TITLE_IS_STRING +
        Services.prompt.BUTTON_POS_0_DEFAULT;
      const choice = Services.prompt.confirmEx(
        win,
        "A Browser update",
        text,
        flags,
        "Install and restart",
        "Later",
        null,
        null,
        { value: false }
      );
      if (choice !== 0) {
        setResult("declined");
        return;
      }
      setResult("installing");
      const installed = await install(entry);
      if (!installed) {
        // download or hash failed: do not leave the check stamped, retry on the next window
        Services.prefs.setIntPref(PREF_LAST, 0);
      }
    } catch (e) {
      setResult("error:" + ((e && (e.name || e)) + ":" + String((e && e.message) || "")).slice(0, 100));
    }
  }

  function maybeCheck() {
    // Never block startup: run after the window is up, and never let a failure reach the user.
    setTimeout(() => {
      try {
        const win = Services.wm.getMostRecentWindow("navigator:browser");
        check(win, false).catch(e => {
          setResult("rejected:" + String((e && (e.name || e)) || ""));
        });
      } catch (e) {
        setResult("timer-error:" + String((e && (e.name || e)) || ""));
      }
    }, 20000);
  }

  return { maybeCheck, check };
})();
