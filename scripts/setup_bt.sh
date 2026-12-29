set -e
apt-get -y -o DPkg::Lock::Timeout=120 install --no-install-recommends python3-dbus python3-gi bluez
install -d -m 755 /usr/local/lib/czdeck
cat > /usr/local/lib/czdeck/bt_bridge.py <<'CZ_PY'
@BRIDGE@
CZ_PY
cat > /etc/systemd/system/czdeck-bt.service <<'CZ_UNIT'
[Unit]
Description=CZ Deck Bluetooth bridge
After=bluetooth.service
Requires=bluetooth.service

[Service]
ExecStart=/usr/bin/python3 /usr/local/lib/czdeck/bt_bridge.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
CZ_UNIT
systemctl daemon-reload
command -v rfkill >/dev/null && rfkill unblock bluetooth || true
: > /run/czdeck-bt-pair
systemctl enable czdeck-bt.service
systemctl restart czdeck-bt.service
sleep 2
systemctl is-active czdeck-bt.service
echo "Bluetooth is ready. Pair your phone within 3 minutes."
