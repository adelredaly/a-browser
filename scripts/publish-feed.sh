#!/bin/bash
# Publish the update feed from a built release.
# Phase 1 (now): Firefox's own checker gets a valid "nothing to update" answer, and no path points at Folio.
# Phase 2 (latest.json): the same run also writes the feed our own updater will read.
set -euo pipefail
set -a; . ./brand.env; set +a
VER=${1:?usage: publish-feed.sh <version> <build_id> <installer-path> [notes-url]}
BID=${2:?build id, e.g. 20261231061500}
INST=${3:?installer path}
NOTES=${4:-}
SHA=$(sha256sum "$INST" | cut -d' ' -f1)
SIZE=$(stat -c%s "$INST")
TAG="v$VER"
ASSET="$(basename "$INST")"
DL="https://github.com/${REPO:-adelredaly/a-browser}/releases/download/$TAG/$ASSET"
DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
mkdir -p "docs/updates/release/$BUILD_TARGET_WIN"

# Firefox's own update check: a well-formed empty answer = "up to date", no error dialog, no Folio URL.
cat > "docs/updates/release/$BUILD_TARGET_WIN/update.xml" <<X
<?xml version="1.0" encoding="UTF-8"?>
<updates>
</updates>
X

# Our own updater's feed (phase 2), Tauri-shaped like A Whisper/A Record.
cat > docs/updates/latest.json <<J
{
  "version": "$VER",
  "notes": "$NOTES",
  "pub_date": "$DATE",
  "platforms": {
    "windows-x86_64": {
      "url": "$DL",
      "sha256": "$SHA",
      "size": $SIZE,
      "build_id": "$BID",
      "installer_args": "/S"
    }
  }
}
J
echo "wrote docs/updates/release/$BUILD_TARGET_WIN/update.xml and docs/updates/latest.json"
echo "$SHA  $ASSET  $SIZE bytes  -> $DL"
