#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME=cz-deck-link
VERSION="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$DIR/czdecklink/__init__.py")"
OUT="${1:-$DIR/dist}"
STAGE="$(mktemp -d)"
chmod 0755 "$STAGE"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$OUT" "$STAGE/DEBIAN" "$STAGE/usr/bin" "$STAGE/usr/lib/$NAME/czdecklink" "$STAGE/usr/lib/$NAME/scripts" \
  "$STAGE/usr/share/APPLaunch/applications" "$STAGE/usr/share/APPLaunch/share/images" "$STAGE/usr/share/doc/$NAME"
install -m 644 "$DIR"/czdecklink/*.py "$STAGE/usr/lib/$NAME/czdecklink/"
for f in setup_bt.sh bt_bridge.py setup_usb.sh remove_bt.sh remove_usb.sh; do
  install -m 644 "$DIR/scripts/$f" "$STAGE/usr/lib/$NAME/scripts/$f"
done
cat > "$STAGE/usr/bin/$NAME" <<'EOF'
#!/usr/bin/env python3
import sys
sys.path.insert(0, "/usr/lib/cz-deck-link")
from czdecklink.app import main

raise SystemExit(main())
EOF
chmod 0755 "$STAGE/usr/bin/$NAME"
install -m 644 "$DIR/packaging/icon.png" "$STAGE/usr/share/APPLaunch/share/images/$NAME.png"
cat > "$STAGE/usr/share/APPLaunch/applications/$NAME.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=CZ Deck Link
Comment=Connect the CZ Deck phone app
Exec=/usr/bin/$NAME
Icon=share/images/$NAME.png
Terminal=false
Categories=System;
EOF
install -m 644 "$DIR/README.md" "$STAGE/usr/share/doc/$NAME/README.md"
install -m 644 "$DIR/packaging/copyright" "$STAGE/usr/share/doc/$NAME/copyright"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: $NAME
Version: $VERSION
Section: admin
Priority: optional
Architecture: arm64
Maintainer: Konstantinos Kourtis <Kostadinosk@users.noreply.github.com>
Installed-Size: $(du -sk "$STAGE/usr" | cut -f1)
Depends: python3 (>= 3.9), sudo, openssh-client
Recommends: openssh-server
Description: Connect the CZ Deck Android app to your Cardputer Zero
 Shows the address and SSH key to enter on the phone, and switches on SSH,
 Bluetooth or USB networking when you ask for it.
EOF
dpkg-deb --build --root-owner-group "$STAGE" "$OUT/${NAME}_${VERSION}_arm64.deb"
