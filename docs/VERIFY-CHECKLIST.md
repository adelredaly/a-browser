# Pre-build checklist (nothing runs until every line is ticked)

Adel's rule: one build is 80 minutes, so no build until the work is reviewed. This is my half of that review.

## A. What I verified myself, from live sources

- [x] Folio's Windows build runs on GitHub's own Linux runners, not only on the author's machine: `folio-browser/windows-tests`, `.github/workflows/build.yml`, `runs-on: ubuntu-24.04`, `-j4`, `timeout-minutes: 355`.
- [x] A real successful run exists: run 52802805612, 2026-12-30 17:29:44Z → 18:47:22Z = 77.8 min, conclusion `success`, produced `*installer*.exe` + `*.zip`.
- [x] Step timings from that run: make room 2.3 min, Firefox source 44 s, configure 2.9 min, build 68.7 min, package+installer 2.1 min.
- [x] The build needs ~45 GB of disk after clearing preinstalled SDKs, plus a 12 GB swap file, and Rust 1.100.0 with the `x86_64-pc-windows-msvc` target; `msitools m4 unzip zip` from apt.
- [x] Folio's update system is Firefox's own (application.ini URL template + MAR channel ids + MAR signature certs), not `latest.json`. Confirmed in `patches/build_application.ini.in.patch`, `patches/toolkit_mozapps_update_updater_moz.build.patch`, `build/mozconfig`, `build/mozconfig.win`.
- [x] The published feed shape is AUS XML per channel/target/build-id, with the `.mar` (112 MB) hosted on a GitHub release asset, not on Pages. Confirmed by reading a live `update.xml` from `folio-browser.github.io/update/release/WINNT_x86_64-msvc/20261222234855/`.
- [x] Folio's MAR signing keys are not in the repo (`~/.folio-signing` per the patch comment), so our fork cannot produce MARs Folio's build would accept, and must not try.

## B. Build-blocking problems found and already handled in the pipeline

- [x] `toolkit_mozapps_update_updater_moz.build.patch` references `folio_primary.der` / `folio_secondary.der`, which do not exist in the repo → build would fail at the updater. Fix: revert that patch, keep Mozilla's public certs.
- [x] The update URL template contains `%BUILD_ID%`, which a static Pages host cannot answer for every installed build. Fix: drop it from the template and serve one file per channel/target.
- [x] Folio's own `build/mozconfig.win` points at `/mnt/ssd/firefox-build/...` and a local Wine/NSIS/xwin setup: unusable on a runner. Fix: CI generates its mozconfig from `brand.env` with `--enable-bootstrap`.
- [x] `mach build | tee | grep` hides the build's exit code (Folio's own workflow has this flaw). Fix: build writes a log and the step exits on the real status.
- [x] Bootstrap toolchains (~3 GB) re-downloaded every run. Fix: `actions/cache` on `~/.mozbuild` keyed by `build/BASE`.

## C. What I need from the identity agent before I will start a build

- [ ] `browser/branding/<ours>/` complete: `default{16,22,24,32,48,64,128,256}.png`, `firefox.ico`, `firefox64.ico`, `pbmode.ico`, `newwindow.ico`, `newtab.ico`, `document.ico`, `document_pdf.ico`, `VisualElements_70.png`, `VisualElements_150.png`, `firefox.VisualElementsManifest.xml`, `background.png`, `wizHeader.bmp`, `wizHeaderRTL.bmp`, `wizWatermark.bmp`, `branding.nsi`, `configure.sh`, `moz.build`, `content/`, `locales/`.
- [ ] Final product name, slug and vendor string (fills `brand.env`).
- [ ] `branding.nsi` no longer says Folio / Mozilla Corporation / mozilla.org in any define.
- [ ] The chrome URLs used for first run and new tab match the names in the patch set.
- [ ] Patch set re-applied cleanly against Firefox 162.0.1 (`build/BASE`) with zero rejects — I check `patch.log` for `FAILED|can't find|hunks? ignored`.

## D. Cross-review I owe the other agents

- [ ] Identity: grep the whole tree for `Folio|folio` after their rename, including `patches/`, `source/`, `build/`, `.github/`, `README.md`, `LICENSE` headers, and any binary asset names. Report every remaining hit, not a count.
- [ ] Identity: confirm no `folio.*` pref name survives in about:config-visible prefs, or state which are intentionally kept.
- [ ] Identity: confirm the installer's `application.ini` (`Name`, `Vendor`) and the NSIS defines are consistent with each other, not just each in isolation.
- [ ] Whoever owns the repo: confirm `adelredaly/a-browser` exists, is **public** (unlimited Actions minutes; MPL obliges us to publish source when we ship binaries), has Pages enabled from `/docs`, and that Actions is enabled.
- [ ] Whoever owns the repo: confirm the first run is `workflow_dispatch` only — no tag push, no release, nothing published without my parent's approval.

## C2. Decisions taken (31 Dec, 04:35) and where they land

- [x] `--with-app-name=abrowser`, `--with-app-basename=ABrowser` (no space, no hyphen: the app name and basename go into build file names), display name "A Browser" via `MOZ_APP_DISPLAYNAME` in `source/browser/branding/a-browser/configure.sh` (hover only).
- [x] User-Agent stays "Firefox" — compatibility, not a brand leak.
- [x] MAR: our own channel id `a-browser-release`, Mozilla's public certs, no Folio `.der` files, empty `<updates></updates>` at our Pages URL.
- [ ] `about:folio` → `about:a-browser`, including all call sites (18 uses in 8 files) and the chrome registration, together.
- [ ] Profile directory in AppData named ours (follows `APP_BASENAME`).
- [ ] `distribution/policies.json` search engines checked for old names.

## C3. Repo state to clean before any build

- [x] `.github/workflows/build-windows.yml` is committed at the correct path (blob sha `1b1a05db…`, 6361 bytes, identical to the reviewed file).
- [ ] Delete the two duplicates the GitHub web UI created while creating it:
  `.github/workflows/.github/workflows/build-windows.yml` and
  `.github/workflows/.github/workflows/.github/workflows/build-windows.yml`.
- [ ] Push the rebrand tree (`source/`, `patches/`, `build/`, `README.md`) — no commit exists yet besides the workflow.

## E. What "ready to build" means, precisely

Ready = A and B complete, C ticked by the identity agent, D's repo lines confirmed, and my parent's go-ahead.
Not ready = any C line open, or the patch set applies with a single reject. I will say which line is open rather than "almost ready".
