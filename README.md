<div align="center">

<img src=".github/assets/icon.png" width="104" alt="A Browser logo">

# A Browser

**The web, collected.**<br>
A Firefox-based browser with a sidebar, spaces and its own look.

[![License: MPL 2.0](https://img.shields.io/badge/license-MPL%202.0-f0c36b?style=for-the-badge)](LICENSE)

</div>

<br>

A Browser is a desktop browser built on **Firefox 162.0.1**, for Windows and Linux. Tabs live in a sidebar, work and
home live in separate spaces, ads are blocked from the first minute, and the window takes its colors from your wallpaper.

This repository holds **A Browser's changes**, not all of Firefox.

| Path | What it is |
| --- | --- |
| `source/` | A Browser's own code (sidebar, settings, new tab, theming, welcome tour, branding, blocker), copied into the Firefox tree as-is. |
| `patches/` | Every change A Browser makes to Firefox's own files, one patch per file. |
| `a-browser-upstream-changes.patch` | The same patches as one file. |
| `build/` | The build config (`mozconfig`, `mozconfig.win`) and the scripts that apply everything to a Firefox release. `build/BASE` names the Firefox version. |

## Build it

1. Download the Firefox source for the version in `build/BASE` from
   `https://archive.mozilla.org/pub/firefox/releases/<version>/source/` and unpack it.
2. Copy `source/` over the unpacked tree, then apply the patches: `patch -p1 < a-browser-upstream-changes.patch`
3. Copy `build/mozconfig` (Linux) or `build/mozconfig.win` (Windows, cross-compiled) to the tree as `mozconfig` and run
   `./mach build` ([Firefox's build docs](https://firefox-source-docs.mozilla.org/setup/)).

`build/rebase.sh` and `build/release.sh` automate this when moving onto a new Firefox release; change the paths at the
top of each script for your machine.

## Updates

The Mozilla-style updater is **off in this build**: the mozconfig has `--disable-updater`, and there is no update
channel and no MAR channel. Signing MAR files needs private keys that only exist on a release machine, so this build
ships with no update channel at all and does not check for updates anywhere.

A `latest.json` feed is already published on our Pages
(`https://adelredaly.github.io/a-browser/updates/latest.json`), but nothing in this build reads it yet. Turning updates
on is a later cycle: our own updater reading `latest.json`, checking the sha256 and installing the new build.

## Identity

| | |
| --- | --- |
| Name | A Browser |
| Executable / app name | `abrowser` (`ABrowser.exe`) |
| Branding | `browser/branding/a-browser` |
| About page | `about:a-browser` |
| Internal prefs | `a-browser.*` |
| Modules | `resource:///modules/ABrowser*.sys.mjs` |
| User agent | reports Firefox (add-ons and sites expect it) |

## Licenses

A Browser's code is under the [Mozilla Public License 2.0](LICENSE). Its ad blocker uses uBlock Origin's filter lists
and runs uBlock Origin's scriptlets (converted in `source/browser/components/a-browser-settings/blocker/`); uBlock
Origin is GPLv3, source at https://github.com/gorhill/uBlock. The typing sounds are recordings from
[Mechvibes](https://github.com/hainguyents13/mechvibes) (MIT; the license ships next to them in
`source/browser/components/a-browser-settings/sounds/`).

A Browser is not made by or affiliated with Mozilla. Firefox is a trademark of the Mozilla Foundation. See
[NOTICE.md](NOTICE.md) for the upstream project this fork started from.
