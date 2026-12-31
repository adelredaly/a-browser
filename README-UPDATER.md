# A Browser updater — what to push and why

Four files, exact repo paths:

1. `source/browser/components/a-browser-settings/content/a-browser-updates.js`  (NEW)
   The updater. Reads `https://adelredaly.github.io/a-browser/updates/latest.json`, compares the
   feed's `build_id` with `Services.appinfo.appBuildID` (every build reports the Firefox base
   version 162.0.1, so the build id is the only reliable comparison), downloads the installer,
   checks its SHA-256 against the feed, asks the user, then closes the browser, runs the installer
   with `/S` and relaunches. A failed fetch, a bad hash or a size mismatch is silent: the old
   version keeps running, and the check is not stamped as done, so the next window tries again.
   Nothing is ever installed unverified. The generated `.cmd` deletes the downloaded installer
   after it runs, then deletes itself.

2. `source/browser/components/a-browser-settings/content/a-browser-window.js`  (REPLACED)
   Same file plus 16 lines at the end: load the updater and call `maybeCheck()` once the window is up.
   It runs 20 s after startup, at most once per 30 minutes, and never throws into the window.

3. `source/browser/components/a-browser-settings/jar.mn`  (REPLACED)
   One added line so the new file is packaged:
   `content/browser/a-browser-settings/a-browser-updates.js (./content/a-browser-updates.js)`

4. `.github/workflows/build-windows.yml`  (REPLACED)
   One added line in the generated mozconfig: `export MOZ_APP_VENDOR="A Browser"`.
   `browser/moz.configure:14` only `imply_option`s "Mozilla", so an explicit value wins and
   `application.ini` stops saying `Vendor=Mozilla`.

## Feed contract (already what `scripts/publish-feed.sh` writes)

```json
{
  "version": "0.1.0",
  "notes": "what changed",
  "pub_date": "2026-12-31T06:40:00Z",
  "platforms": {
    "windows-x86_64": {
      "url": "https://github.com/adelredaly/a-browser/releases/download/v0.1.0/abrowser-...-installer.exe",
      "sha256": "…64 hex chars…",
      "size": 112345678,
      "build_id": "20261231063042"
    }
  }
}
```

`build_id` must be the same value the build reports (`application.ini` `BuildID`), otherwise the
browser cannot tell which build is newer. The current placeholder has no `url`/`sha256`, so the
updater ignores it — safe until the first real release.

## Prefs

- `abrowser.updates.enabled` (default true) — set false to stop all checks.
- `abrowser.updates.lastCheckS` — last check, epoch seconds. Written by the updater.

## Not touched

The Firefox MAR path stays exactly as it is: `--disable-updater`, no update channel, no MAR keys,
no `update.xml` polling. This is the only update path in the build.
