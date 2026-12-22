#!/usr/bin/env bash
set -euo pipefail

# Cross-platform Linux packager: builds standalone PyInstaller bundle,
# portable .tar.gz archive, and Debian/Ubuntu .deb package.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
VERSION="${APP_VERSION:-1.0.0}"
ARCH="$(dpkg --print-architecture 2>/dev/null || uname -m)"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
PYINSTALLER_BIN="${PYINSTALLER_BIN:-pyinstaller}"

cd "${ROOT_DIR}"

echo "==> Building Prompt Helper v${VERSION} for Linux (${ARCH})"
rm -rf "${ROOT_DIR}/build/pyinstaller" "${ROOT_DIR}/dist/PromptHelper"

"${PYINSTALLER_BIN}" \
  --noconfirm \
  --clean \
  --distpath "${ROOT_DIR}/dist" \
  --workpath "${ROOT_DIR}/build/pyinstaller" \
  "${ROOT_DIR}/prompt_helper.spec"

# 1. Portable tar.gz bundle
STAGE_TAR="${ROOT_DIR}/build/tar-stage"
rm -rf "${STAGE_TAR}"
mkdir -p "${STAGE_TAR}/PromptHelper"
cp -a "${ROOT_DIR}/dist/PromptHelper/." "${STAGE_TAR}/PromptHelper/"
cp "${ROOT_DIR}/assets/prompt-helper.svg" "${STAGE_TAR}/PromptHelper/prompt-helper.svg"
cp "${ROOT_DIR}/README.md" "${ROOT_DIR}/LICENSE" "${STAGE_TAR}/PromptHelper/"

TAR_NAME="PromptHelper-linux-${ARCH}.tar.gz"
tar -C "${STAGE_TAR}" -czf "${ROOT_DIR}/dist/${TAR_NAME}" PromptHelper
echo "==> Created dist/${TAR_NAME}"

# 2. Debian .deb package (when dpkg-deb is available)
if command -v dpkg-deb >/dev/null 2>&1; then
  DEB_ROOT="${ROOT_DIR}/build/deb-stage"
  rm -rf "${DEB_ROOT}"
  mkdir -p "${DEB_ROOT}/DEBIAN" \
           "${DEB_ROOT}/opt/prompt-helper" \
           "${DEB_ROOT}/usr/bin" \
           "${DEB_ROOT}/usr/share/applications" \
           "${DEB_ROOT}/usr/share/icons/hicolor/scalable/apps"

  cp -a "${ROOT_DIR}/dist/PromptHelper/." "${DEB_ROOT}/opt/prompt-helper/"
  install -Dm644 "${ROOT_DIR}/LICENSE" "${DEB_ROOT}/usr/share/doc/prompt-helper/copyright"
  chmod -R a+rX "${DEB_ROOT}/opt/prompt-helper"
  chmod a+rx "${DEB_ROOT}/opt/prompt-helper/PromptHelper"

  ln -sf /opt/prompt-helper/PromptHelper "${DEB_ROOT}/usr/bin/prompt-helper"
  cp "${ROOT_DIR}/assets/prompt-helper.desktop" "${DEB_ROOT}/usr/share/applications/prompt-helper.desktop"
  cp "${ROOT_DIR}/assets/prompt-helper.svg" "${DEB_ROOT}/usr/share/icons/hicolor/scalable/apps/prompt-helper.svg"

  cat > "${DEB_ROOT}/DEBIAN/control" <<EOF
Package: prompt-helper
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: Mahdi
Description: Multilingual AI prompt optimizer and translator
 Prompt Helper turns raw text in any language into a structured English AI
 prompt, with optional Persian and English outputs configurable in Settings.
EOF

  DEB_NAME="prompt-helper_${VERSION}_${ARCH}.deb"
  dpkg-deb --root-owner-group --build "${DEB_ROOT}" "${ROOT_DIR}/dist/${DEB_NAME}"
  echo "==> Created dist/${DEB_NAME}"
else
  echo "==> dpkg-deb not found; skipping .deb package creation."
fi

echo "==> Linux packaging complete!"
ls -lh "${ROOT_DIR}/dist"
