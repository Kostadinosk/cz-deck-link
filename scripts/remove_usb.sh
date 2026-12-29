CONFIG=/boot/firmware/config.txt
[ -f "$CONFIG" ] || CONFIG=/boot/config.txt
[ -f "$CONFIG" ] && sed -i '/# czdeck-usb/d' "$CONFIG"
systemctl disable czdeck-usb.service 2>/dev/null || true
rm -f /etc/systemd/system/czdeck-usb.service /usr/local/lib/czdeck/usb_gadget.sh
nmcli connection delete czdeck-usb 2>/dev/null || true
systemctl daemon-reload
echo "USB mode removed. Reboot to restore the USB port."
