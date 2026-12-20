#!/usr/bin/env bash
# Đóng gói app cho macOS: dist/SongNguSub.app + dist/SongNguSub-mac-<arm64|x86_64>.dmg
# Chạy trên máy Mac (hoặc GitHub Actions):  bash tools/build_mac.sh
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m pip install -q pyinstaller pillow -r requirements.txt

python3 -m PyInstaller --noconfirm --clean --windowed \
  --name SongNguSub \
  --icon icons/app.png \
  --add-data "icons/app.png:icons" \
  --osx-bundle-identifier com.songngusub.app \
  --exclude-module tkinter \
  overlay.py

APP="dist/SongNguSub.app"
PLIST="$APP/Contents/Info.plist"
# chỉ nằm trên thanh menu, không hiện ở Dock
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" "$PLIST" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Set :LSUIElement true" "$PLIST"
/usr/libexec/PlistBuddy -c "Add :CFBundleDisplayName string Song Ngữ Sub" "$PLIST" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName Song Ngữ Sub" "$PLIST"

# ký ad-hoc (không có chứng chỉ Apple): đủ để chạy trên Apple Silicon sau khi người dùng cho phép
codesign --force --deep --sign - "$APP"

# DMG có sẵn lối tắt tới Applications để kéo thả cài đặt
ARCH="$(uname -m)"
STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Song Ngu Sub" -srcfolder "$STAGE" -ov -format UDZO "dist/SongNguSub-mac-$ARCH.dmg"
rm -rf "$STAGE"
echo "dist/SongNguSub-mac-$ARCH.dmg"
