#!/bin/bash
# Publish the update feed from a built release.
# Phase 1: Firefox's own checker gets a valid "nothing to update" answer, and no path points at Folio.
# Phase 2 (latest.json): the same run writes the feed our own updater reads.
#
# The version is NOT typed on the command line. It comes from PRODUCT_VERSION in brand.env, so the
# feed, the release tag and the prompt can never drift from each other or from the Firefox base
# version (which is exactly how v162.0.1 got published once). Override with VERSION=0.1.1 if a
# release ever needs it.
set -euo pipefail

# brand.env holds values with spaces (APP_DISPLAYNAME=A Browser), so sourcing it with bash would try
# to run "Browser" as a command. Read the keys we need instead.
get() { sed -n "s/^$1=//p" brand.env | head -1; }
PRODUCT_VERSION=${PRODUCT_VERSION:-$(get PRODUCT_VERSION)}
MOZILLA_BASE=${MOZILLA_BASE:-$(get MOZILLA_BASE)}
BUILD_TARGET_WIN=${BUILD_TARGET_WIN:-$(get BUILD_TARGET_WIN)}
REPO=${REPO:-$(get REPO)}

BID=${1:?usage: publish-feed.sh <build_id> <installer-path> [notes]}
INST=${2:?installer path}
NOTES=${3:-}
VER=${VERSION:-${PRODUCT_VERSION:?PRODUCT_VERSION missing from brand.env}}
BASE=${MOZILLA_BASE:-162.0.1}

# Guards: these two mistakes have both already happened once.
if ! [[ "$BID" =~ ^[0-9]{14}$ ]]; then
  echo "error: build id must be 14 digits (yyyymmddhhmmss), got '$BID'" >&2; exit 1
fi
if ! [[ "$VER" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "error: product version must look like 0.1.0, got '$VER'" >&2; exit 1
fi
if [ "$VER" = "$BASE" ]; then
  echo "error: '$VER' is the Firefox base version, not our product version. Set PRODUCT_VERSION in brand.env." >&2
  exit 1
fi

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

# Our own updater's feed (phase 2).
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
echo "feed version $VER (product), build id $BID, tag $TAG"
echo "wrote docs/updates/release/$BUILD_TARGET_WIN/update.xml and docs/updates/latest.json"
echo "$SHA  $ASSET  $SIZE bytes  -> $DL"
