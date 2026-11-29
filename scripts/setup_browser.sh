#!/usr/bin/env bash
# Project-local Playwright + headless Chromium for the editor's browser tests, without root.
# Everything goes to tools/playwright/ (git-ignored):
#   node_modules/playwright   the npm package
#   browsers/                 chromium-headless-shell (PLAYWRIGHT_BROWSERS_PATH)
#   sysroot/                  shared libraries + fonts extracted from Ubuntu .deb files, only
#                             if the system lacks them (apt-get download + dpkg-deb -x: no root)
#   fonts.conf                fontconfig file pointing at those fonts
# Then:  source tools/pw-env.sh   (or just run pytest: tests/test_editor_e2e.py finds it)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T="$ROOT/tools/playwright"
mkdir -p "$T"
cd "$T"
[ -f package.json ] || echo '{"name":"perfboard-e2e-tools","private":true}' > package.json
npm install --no-audit --no-fund playwright@latest
PLAYWRIGHT_BROWSERS_PATH="$T/browsers" npx playwright install --only-shell chromium
BIN="$(ls -d "$T"/browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell | tail -1)"

missing() { LD_LIBRARY_PATH="$T/sysroot/usr/lib/x86_64-linux-gnu" ldd "$BIN" | awk '/not found/ {print $1}'; }
if [ -n "$(missing)" ] || ! fc-list >/dev/null 2>&1; then
  echo "Some system libraries or fonts are missing; extracting them locally (no root needed)."
  mkdir -p debs sysroot
  (cd debs && apt-get download libatk1.0-0t64 libatk-bridge2.0-0t64 libxcomposite1 libxdamage1 \
      libxfixes3 libxrandr2 libgbm1 libasound2t64 libatspi2.0-0t64 libxrender1 libxi6 libxres1 \
      fonts-dejavu-core fonts-liberation)
  for d in debs/*.deb; do dpkg-deb -x "$d" sysroot; done
  if [ -n "$(missing)" ]; then
    echo "Still missing: $(missing | tr '\n' ' ')"
    echo "Install them with sudo apt-get install (or: npx playwright install-deps chromium)."
    exit 1
  fi
fi
cat > fonts.conf <<CONF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <dir>$T/sysroot/usr/share/fonts</dir>
  <dir>/usr/share/fonts</dir>
  <cachedir>$T/fontcache</cachedir>
  <alias><family>sans-serif</family><prefer><family>DejaVu Sans</family></prefer></alias>
  <alias><family>serif</family><prefer><family>DejaVu Serif</family></prefer></alias>
  <alias><family>monospace</family><prefer><family>Liberation Mono</family></prefer></alias>
</fontconfig>
CONF
cat > "$ROOT/tools/pw-env.sh" <<'ENV'
# source me: environment for the project-local Playwright + Chromium (see docs/editor.md)
T="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/playwright"
export PLAYWRIGHT_BROWSERS_PATH="$T/browsers"
export LD_LIBRARY_PATH="$T/sysroot/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export FONTCONFIG_FILE="$T/fonts.conf"
export NODE_PATH="$T/node_modules"
ENV
echo "OK: $("$BIN" --version 2>/dev/null || echo chromium-headless-shell) in $T"
