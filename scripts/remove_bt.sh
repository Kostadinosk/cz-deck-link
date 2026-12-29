systemctl disable --now czdeck-bt.service 2>/dev/null || true
rm -f /etc/systemd/system/czdeck-bt.service /usr/local/lib/czdeck/bt_bridge.py
systemctl daemon-reload
echo "Bluetooth bridge removed."
