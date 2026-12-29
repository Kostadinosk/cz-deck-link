# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Konstantinos Kourtis
"""What the phone needs to know about this device, and the setup steps it can switch on."""

from __future__ import annotations

import getpass
import socket
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

SSH_KEY_DIR = Path("/etc/ssh")
USB_UNIT = Path("/etc/systemd/system/czdeck-usb.service")
# Installed beside the package; in the source tree they are the phone app's own assets.
_PACKAGED = Path(__file__).resolve().parent.parent / "scripts"
SCRIPT_DIR = _PACKAGED if _PACKAGED.is_dir() else Path(__file__).resolve().parents[2] / "app" / "src" / "main" / "assets"

# Announces the Cardputer on the local network so the phone app can list it.
ADVERT = Path("/etc/avahi/services/czdeck.service")

PAIR = """set -e
: > /run/czdeck-bt-pair
systemctl restart czdeck-bt.service
echo "Pair your phone within 3 minutes."
"""

ENABLE_SSH = """set -e
command -v sshd >/dev/null || apt-get -y -o DPkg::Lock::Timeout=120 install --no-install-recommends openssh-server
systemctl enable --now ssh
command -v avahi-daemon >/dev/null || apt-get -y -o DPkg::Lock::Timeout=120 install --no-install-recommends avahi-daemon
mkdir -p /etc/avahi/services
cat > /etc/avahi/services/czdeck.service <<'CZ_XML'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">Cardputer Zero (%h)</name>
  <service>
    <type>_ssh._tcp</type>
    <port>22</port>
  </service>
</service-group>
CZ_XML
systemctl enable --now avahi-daemon
echo "SSH is on. Your phone can find this Cardputer."
"""


@dataclass
class Status:
    hostname: str = ""
    user: str = ""
    addresses: list[str] = field(default_factory=list)
    ssh: bool = False
    bluetooth: bool = False
    usb: bool = False
    fingerprints: list[tuple[str, str]] = field(default_factory=list)
    findable: bool = False


def _output(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _active(unit: str) -> bool:
    try:
        return subprocess.run(["systemctl", "is-active", "--quiet", unit], timeout=10, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def read_status() -> Status:
    name = _output("hostname") or socket.gethostname()
    fingerprints = []
    for key in sorted(SSH_KEY_DIR.glob("ssh_host_*_key.pub"), key=lambda p: ("ed25519" not in p.name, p.name)):
        parts = _output("ssh-keygen", "-l", "-f", str(key)).split()
        if len(parts) >= 2:
            fingerprints.append((parts[-1].strip("()"), parts[1]))
    return Status(
        hostname=f"{name}.local",
        user=getpass.getuser(),
        addresses=[a for a in _output("hostname", "-I").split() if ":" not in a],
        ssh=_active("ssh"),
        bluetooth=_active("czdeck-bt"),
        usb=USB_UNIT.is_file(),
        findable=ADVERT.is_file() and _active("avahi-daemon"),
        fingerprints=fingerprints,
    )


def script(name: str) -> str:
    if name in ("ssh", "announce"):
        return ENABLE_SSH
    if name == "pair":
        return PAIR
    if name == "bluetooth":
        return (SCRIPT_DIR / "setup_bt.sh").read_text().replace("@BRIDGE@", (SCRIPT_DIR / "bt_bridge.py").read_text())
    file = {"usb": "setup_usb.sh", "remove_bluetooth": "remove_bt.sh", "remove_usb": "remove_usb.sh"}[name]
    return (SCRIPT_DIR / file).read_text()


def run_privileged(body: str, password: str) -> tuple[bool, str]:
    """Run a shell script as root. The password goes only to sudo's own check, never to the shell."""
    try:
        check = subprocess.run(
            ["sudo", "-S", "-p", "", "-k", "-v"], input=password + "\n", capture_output=True, text=True, timeout=30, check=False
        )
        if check.returncode != 0:
            return False, "Wrong password"
        # `-v` with -k does not cache, so prime the ticket the next call uses.
        subprocess.run(["sudo", "-S", "-p", "", "-v"], input=password + "\n", capture_output=True, text=True, timeout=30, check=False)
        result = subprocess.run(["sudo", "-n", "sh", "-s"], input=body, capture_output=True, text=True, check=False)  # no timeout: never interrupt apt
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    lines = [ln for ln in (result.stdout + result.stderr).splitlines() if ln.strip()]
    return result.returncode == 0, lines[-1] if lines else f"exit code {result.returncode}"
