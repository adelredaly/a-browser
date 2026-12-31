#!/bin/bash
# Writes the mozconfig for the Windows cross-build from brand.env.
# Mirrors the config Folio proved on GitHub Actions (build.yml, 77.8 min, run 52802805612),
# not their machine-local mozconfig.win, which points at /mnt/ssd paths.
set -euo pipefail
set -a; . ./brand.env; set +a
OUT=${1:-mozconfig}
cat > "$OUT" <<M
ac_add_options --enable-application=browser
ac_add_options --target=x86_64-pc-windows-msvc
ac_add_options --enable-bootstrap
ac_add_options --enable-release
ac_add_options --disable-tests
ac_add_options --disable-crashreporter
ac_add_options --disable-debug-symbols
ac_add_options --enable-update-channel=${UPDATE_CHANNEL}
export MAR_CHANNEL_ID=${MAR_CHANNEL}
export ACCEPTED_MAR_CHANNEL_IDS=${MAR_CHANNEL}
ac_add_options --with-branding=${BRANDING_DIR}
ac_add_options --with-app-name=${APP_NAME}
ac_add_options --with-app-basename=${APP_BASENAME}
mk_add_options MOZ_OBJDIR=@TOPSRCDIR@/obj-win
export MOZ_APP_REMOTINGNAME=${APP_REMOTING_NAME}
M
cat "$OUT"
