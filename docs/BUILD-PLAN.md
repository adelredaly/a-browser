# A Browser: build pipeline and update path

## What is actually being built

Not a from-scratch browser. `folio-browser/desktop` is a **patch overlay on a Firefox release**: it holds Folio's
own code (`source/`), one patch per Mozilla file it changes (`patches/`, 128 files), the same set rolled into
`a-browser-upstream-changes.patch`, and `build/BASE` = `162.0.1`. A build is: unpack the official Firefox 162.0.1
source tarball, apply the patches, copy our `source/` over it, and run `mach build` for the Windows target.

The Windows build is **cross-compiled from Linux** (the author's own setup and Folio's GitHub pipeline both do this).
That matters: it means a plain `ubuntu-24.04` GitHub runner can produce a Windows installer, with no Windows machine
and no paid runner.

## The numbers (measured, not estimated)

From Folio's own build workflow on GitHub's runners (`folio-browser/windows-tests`, `.github/workflows/build.yml`),
successful run 52802805612 on 2026-12-30:

| Step | Time |
|---|---|
| Make room (clear SDKs, add 12 GB swap) | 2.3 min |
| Firefox source download + SHA256 check | 44 s |
| Configure | 2.9 min |
| **Build (`mach build -j4`)** | **68.7 min** |
| Package + installer | 2.1 min |
| **Total job** | **77.8 min** (timeout set to 355) |

A run that failed at the link took 102 min. So:

- **One full build: ~80 minutes.** A rebuild after a fix is the same ~80 minutes (no compiler cache is carried
  between runs; adding one is possible later and would cut this to roughly 40-50 min).
- **Smoke test on Windows** (install, open, read `application.ini`, screenshot): 7-15 minutes.
- **End to end, build to installable file: ~95 minutes.** Build to *verified* installable file, with the smoke run.

## What it costs

- **Public repo: $0.** GitHub Actions minutes are unlimited for public repositories. This is also the right call
  legally: MPL 2.0 requires that we make the source available when we distribute binaries.
- **Private repo:** billed at 1x for Linux. 2000 min/month on Free ≈ 25 builds; 3000 on Pro ≈ 38 builds. A single
  build is ~80 of those minutes.
- No server, no paid runner, no code-signing certificate. The installer is **unsigned**, so Windows SmartScreen
  shows a warning on first run (same as Folio and A Whisper). Removing that needs a paid certificate, Adel's call.

## Hardware the runner must have (all of it is on `ubuntu-24.04`)

16 GB RAM, 4 cores, and ~45 GB free disk after clearing preinstalled SDKs, plus a 12 GB swap file for the final
`libxul` link (Folio's own note: the link peaked at 9.5 GB and got OOM-killed three times on a 20-thread machine
until they capped ThinLTO threads). Rust 1.100.0 with the `x86_64-pc-windows-msvc` target, and `msitools m4 unzip zip`.

## Pipeline as designed (files in this folder)

1. `.github/workflows/build-windows.yml` — `workflow_dispatch` and tag-only. Clears disk, adds swap, unpacks Firefox
   162.0.1 with a SHA256 check against Mozilla's `SHA256SUMS`, applies our patch set, copies our overlay, generates
   the mozconfig from `brand.env`, configures, builds `-j4`, packages the installer, greps the built tree for the old
   name, uploads the artifact. **Publishing is a separate, manual decision** — no tag push, no release from a branch.
2. `.github/workflows/smoke-windows.yml` + `smoke/check-install.py` — installs the artifact silently on
   `windows-latest`, opens the browser, reads `application.ini` (`Name`, `Version`, `BuildID`, `Vendor`, update URL),
   fails if the old name appears anywhere in the installed tree, screenshots the running browser. This is the gate
   A Record 1.0.4 taught us to keep: a green build is not a working app.
3. `brand.env` — the only place identity enters the build.
4. `scripts/gen-mozconfig.sh` — the mozconfig, generated (not a machine-local file with `/mnt/ssd` paths).
5. `scripts/publish-feed.sh` + `docs/updates/` — the update feed.

## Update path: what happens tonight, and what comes next

Folio does **not** use `latest.json`. It uses Firefox's own updater: `application.ini` carries a URL template,
the build carries a MAR channel id, and MARs are signed with Folio's own keys (private keys on the author's machine,
not in the repo). `docs/UPDATE-PATHS.md` lists all twelve places the old identity enters that path, with the new value
for each.

**Tonight (what this pipeline ships):** the update URL points at our Pages, and we publish a valid empty answer
(`<updates></updates>`). The browser's own check then says "up to date": no error dialog, no Folio URL anywhere, and
no possibility of installing a Folio MAR (our channel id differs and we ship no MAR-signing key of theirs). Automatic
updates are effectively off, cleanly, rather than half-working.

**Next cycle (option A, agreed):** our own updater, `latest.json` on Pages, installer as a release asset, sha256
checked, Tauri-shaped like A Whisper's and A Record's. This is a code change in the browser, not a build change, and
it is why it does not belong in tonight's build: a half-wired updater is worse than none.

**The alternative we did not pick (option B):** keep Firefox's native MAR updater by generating our own MAR signing
key pair, adding `signmar` to CI, and publishing one `update.xml` per build id. Native background updates and no
custom code, but a day of work and a new failure mode in the release path.

## Risks I am not hiding

1. **First build may still fail.** Folio's own first pipeline runs failed (one at the link, 102 min). Budget one
   failed cycle: ~80 minutes lost, not the whole night.
2. **Rebrand completeness is the real risk, not the build.** Every miss costs another 80-minute cycle, which is why
   the checklist gates the build and why the smoke job greps the installed tree.
3. **`--with-app-name` / `--with-app-basename` choices cannot be tested without a build.** If a name with a space or
   unusual characters trips Mozilla's build config, we find out in the first cycle. Defaults in `brand.env` avoid it.
4. **Disk.** The runner needs the "make room" step to fit; if GitHub's image grows, the step must grow with it.
5. **Unsigned installer.** SmartScreen warning on first run, always.
