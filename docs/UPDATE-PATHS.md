# Every old update path, and what it becomes

Audit of `folio-browser/desktop` @ main (78139a4). "Old" = points at Folio or at Mozilla in a way that would
leak Folio's identity or let a Folio MAR in. "New" = ours.

| # | File in the fork | Old value | New value | Why it matters |
|---|---|---|---|---|
| 1 | `patches/build_application.ini.in.patch` | `URL=https://folio-browser.github.io/update/%CHANNEL%/%BUILD_TARGET%/%BUILD_ID%/update.xml` | `URL=https://adelredaly.github.io/a-browser/updates/release/WINNT_x86_64-msvc/update.xml` | This is the live update endpoint. No `%CHANNEL%/%BUILD_TARGET%/%BUILD_ID%` tokens: one fixed XML path answers every installed build from a static Pages host. Firefox parses XML here (nsIUpdateParser) and verifies the MAR signature; serving JSON on this path would make every check fail silently. |
| 2 | `source/browser/branding/*/pref/firefox-branding.js` | `app.update.url.manual = https://folio-browser.github.io/#download` | `https://adelredaly.github.io/a-browser/` | Shown when an update cannot install. |
| 3 | same file | `app.update.url.details = https://github.com/folio-browser/desktop/releases` | `https://github.com/adelredaly/a-browser/releases` | "What's new" link in the update dialog. |
| 4 | `build/mozconfig`, `build/mozconfig.win` | `MAR_CHANNEL_ID=folio-release`, `ACCEPTED_MAR_CHANNEL_IDS=folio-release`, `--enable-update-channel=release` | `ac_add_options --disable-updater` (no updater binary, no channel, no MAR) | Verified in Firefox 162.0.1 `build/moz.configure/update-programs.configure`: `--disable-updater` drops `MOZ_UPDATER`, and the Windows maintenance service follows the updater, so it is off too. The MAR env options have no default, so nothing falls back to Firefox's channel ids. |
| 5 | `patches/toolkit_mozapps_update_updater_moz.build.patch` | `primary_cert.inputs += ["folio_primary.der"]`, same for secondary | **revert this patch** (keep `release_primary.der` / `release_secondary.der`) | Folio's `.der` files are not in the repo; their private keys live on the author's machine. Keeping the patch fails the build, and we cannot sign MARs without those keys. Reverting keeps Mozilla's public certs: the updater can check and report "up to date" and can never accept a Folio MAR. |
| 6 | `patches/toolkit_mozapps_update_UpdateService.sys.mjs.patch` | `folio.updates.check` pref gate | rename with the rest of the `folio.*` prefs (identity agent) | Visible in about:config. |
| 7 | `source/browser/branding/*/branding.nsi` | `BrandFullNameInternal "Folio"`, `CompanyName "Folio"`, `Channel "unofficial"`, `URLInfoAbout https://www.mozilla.org`, `CertNameDownload "Mozilla Corporation"` | our names/URLs | These land in the installer's file properties, registry and uninstall entry. This is exactly the "installer / metadata" trace Adel does not want. |
| 8 | `source/browser/branding/*/configure.sh` | `MOZ_APP_DISPLAYNAME=Folio`, `MOZ_MACBUNDLE_ID=folio` | our display name + id | Display name and bundle id. |
| 9 | `source/browser/components/folio-settings/content/{about-folio.js,folio-sidebar.js}`, `source/browser/modules/FolioMods.sys.mjs` | `https://folio-browser.github.io/...` links (8 files total reference the domain) | our URLs or none | Settings/About links that would send a user to Folio's site. |
| 10 | `patches/browser_app_profile_firefox.js.patch` | `startup.homepage_welcome_url = chrome://browser/content/folio-welcome/index.html`, `browser.startup.homepage = about:folio-newtab` | our chrome URLs | First-run page and new tab, and they must match whatever the identity agent names the pages. |
| 11 | `patches/browser_moz.configure.patch` | UA/product name `Firefox` (imply_option) | decision, not a blocker | Changing the UA breaks sites and update comparisons; recommend keeping Firefox's UA string. Flag to Adel, do not change silently. |
| 12 | `patches/browser_app_profile_firefox.js.patch` | `app.update.interval` 3600 (an hourly check), `app.update.auto` on | `app.update.auto=false`, `app.update.background.enabled=false`, `app.update.service.enabled=false`, `app.update.checkInstallTime=false`; leave `app.update.interval` alone only if the URL above is ours | An hourly check that still points at Folio fails every hour and shows an update error. With our URL it is harmless, but switching the automatic paths off is what makes "no update" true rather than "a check that always says nothing". |
| 13 | published feed location | `folio-browser.github.io/update/...` | `adelredaly.github.io/a-browser/updates/release/WINNT_x86_64-msvc/update.xml` (Pages, `/docs` folder of our repo) | Where the browser looks, and where we publish. |

## What the browser does after tonight's build

- Update check hits our Pages URL and gets `<updates></updates>` = "up to date". No error, no dialog.
- Nothing points at `folio-browser.github.io` or `github.com/folio-browser` anywhere in the built files (the smoke
  workflow greps the installed tree for both and fails the run if they appear).
- Automatic installs are impossible until we add our own updater: no MAR can pass the check without a Mozilla-signed
  MAR, and we do not produce one.

## Phase 2 (not tonight): our own updater

`docs/updates/latest.json`, Tauri-shaped so it reads like A Whisper's and A Record's:

```json
{"version":"0.1.0","notes":"...","pub_date":"...","platforms":{"windows-x86_64":
 {"url":"https://github.com/adelredaly/a-browser/releases/download/v0.1.0/ABrowser-0.1.0-win64-installer.exe",
  "sha256":"...","size":112345678,"build_id":"20261231061500","installer_args":"/S"}}}
```

Client side (one system module + one Settings entry, ~200 lines): on start and once a day, fetch `latest.json`,
compare version, download to the profile's cache dir, verify sha256, show "Update ready, restart to install",
then run the installer with `/S` after quitting and relaunch. Needs: a `latest.json` fetch with a timeout and a
silent failure path (never a modal error on a bad network), and a kill switch pref. That work is a second cycle,
not part of tonight's build.

## Phase 2 signing notes (only if we ever choose option B, the native MAR updater)

- The MAR signing secrets are stored in this repo's secrets as **raw PEM**, not base64:
  `MAR_PRIMARY_KEY`, `MAR_SECONDARY_KEY`. A signing step must write the secret value to a file as-is
  (no `base64 -d`), then sign with `signmar`.
- Tonight's build signs nothing and needs neither secret: the update path is closed and the feed answers
  "up to date".
