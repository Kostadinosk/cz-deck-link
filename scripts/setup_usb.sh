set -e
command -v nmcli >/dev/null || { echo "E: NetworkManager (nmcli) is required for USB mode"; exit 1; }
CONFIG=/boot/firmware/config.txt
[ -f "$CONFIG" ] || CONFIG=/boot/config.txt
[ -f "$CONFIG" ] || { echo "E: boot config.txt not found"; exit 1; }
apt-get -y -o DPkg::Lock::Timeout=120 install --no-install-recommends dnsmasq-base
if ! grep -q '# czdeck-usb' "$CONFIG"; then
  cp "$CONFIG" "$CONFIG.czdeck-backup"
  printf '\n[all] # czdeck-usb\ndtoverlay=dwc2,dr_mode=peripheral # czdeck-usb\n' >> "$CONFIG"
fi
install -d -m 755 /usr/local/lib/czdeck
cat > /usr/local/lib/czdeck/usb_gadget.sh <<'CZ_SH'
#!/bin/sh
set -e
modprobe libcomposite
G=/sys/kernel/config/usb_gadget/czdeck
[ -d "$G" ] && exit 0
UDC=$(ls /sys/class/udc | head -n1)
[ -n "$UDC" ] || { echo "No USB device controller. Reboot after setup."; exit 1; }
mkdir -p "$G/strings/0x409" "$G/configs/c.1/strings/0x409" "$G/functions/ncm.usb0"
echo 0x1d6b > "$G/idVendor"
echo 0x0104 > "$G/idProduct"
echo "CZ Deck" > "$G/strings/0x409/manufacturer"
echo "Cardputer Zero" > "$G/strings/0x409/product"
echo "czdeck0001" > "$G/strings/0x409/serialnumber"
echo "Network" > "$G/configs/c.1/strings/0x409/configuration"
echo 02:43:5a:00:00:01 > "$G/functions/ncm.usb0/dev_addr"
echo 02:43:5a:00:00:02 > "$G/functions/ncm.usb0/host_addr"
ln -s "$G/functions/ncm.usb0" "$G/configs/c.1/"
echo "$UDC" > "$G/UDC"
CZ_SH
cat > /etc/systemd/system/czdeck-usb.service <<'CZ_UNIT'
[Unit]
Description=CZ Deck USB network gadget
After=systemd-modules-load.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh /usr/local/lib/czdeck/usb_gadget.sh

[Install]
WantedBy=multi-user.target
CZ_UNIT
nmcli -g NAME connection show | grep -qx czdeck-usb || \
  nmcli connection add type ethernet ifname usb0 con-name czdeck-usb autoconnect yes \
    ipv4.method shared ipv4.addresses 10.55.0.1/24 ipv6.method disabled
systemctl daemon-reload
systemctl enable czdeck-usb.service
echo "USB mode is set up. Reboot the Cardputer, then connect your phone to its right-hand USB-C port."
