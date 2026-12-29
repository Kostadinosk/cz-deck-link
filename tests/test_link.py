from __future__ import annotations

import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from czdecklink import __version__, app, system  # noqa: E402


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.calls = self.tmp / "calls"
        patcher = mock.patch.dict(os.environ, {"PATH": f"{self.tmp}:{os.environ['PATH']}", "CALLS": str(self.calls)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def fake(self, name, body):
        path = self.tmp / name
        path.write_text("#!/bin/sh\n" + textwrap.dedent(body))
        path.chmod(0o755)


class Status(Sandbox):
    def test_reads_what_the_phone_needs(self):
        self.fake("hostname", '[ "$1" = -I ] && echo "192.168.1.5 10.55.0.1 fe80::1" || echo cz\n')
        self.fake("systemctl", '[ "$3" = ssh ] || [ "$2" = ssh ] && exit 0\nexit 3\n')
        keys = self.tmp / "ssh"
        keys.mkdir()
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(keys / "ssh_host_ed25519_key")], check=True)
        with mock.patch.object(system, "SSH_KEY_DIR", keys), mock.patch.object(system, "USB_UNIT", self.tmp / "none"):
            status = system.read_status()
        self.assertEqual(status.hostname, "cz.local")
        self.assertEqual(status.addresses, ["192.168.1.5", "10.55.0.1"])
        self.assertEqual((status.ssh, status.bluetooth, status.usb), (True, False, False))
        kind, value = status.fingerprints[0]
        self.assertEqual(kind, "ED25519")
        self.assertRegex(value, r"^SHA256:[A-Za-z0-9+/]{43}$")


    def test_key_order_is_fixed_whatever_the_disk_returns(self):
        files = [Path(f"ssh_host_{k}_key.pub") for k in ("rsa", "ed25519", "ecdsa")]
        with mock.patch.object(Path, "glob", return_value=files), mock.patch.object(system, "_output", lambda *c: "256 SHA256:x n (" + Path(c[-1]).name.split("_")[2].upper() + ")" if c[0] == "ssh-keygen" else ""), mock.patch.object(system, "_active", return_value=False):
            self.assertEqual([k for k, _ in system.read_status().fingerprints], ["ED25519", "ECDSA", "RSA"])


class Findable(Sandbox):
    def test_status_says_whether_phones_can_find_it(self):
        advert = self.tmp / "czdeck.service"
        with mock.patch.object(system, "ADVERT", advert), mock.patch.object(system, "_active", return_value=True), mock.patch.object(system, "SSH_KEY_DIR", self.tmp):
            self.assertFalse(system.read_status().findable)
            advert.write_text("x")
            self.assertTrue(system.read_status().findable)

    def test_turning_on_ssh_also_announces_the_cardputer(self):
        import xml.dom.minidom
        script = system.script("ssh")
        self.assertIn(str(system.ADVERT), script)
        advert = script.split("<<'CZ_XML'\n", 1)[1].split("CZ_XML", 1)[0]
        doc = xml.dom.minidom.parseString(advert)
        self.assertIn("Cardputer Zero", doc.getElementsByTagName("name")[0].firstChild.data)
        self.assertEqual(doc.getElementsByTagName("type")[0].firstChild.data, "_ssh._tcp")


class Privileged(Sandbox):
    def setUp(self):
        super().setUp()
        # Accepts one password; records every argument list and whatever reaches the shell.
        self.fake("sudo", '''
            echo "$*" >> "$CALLS"
            case "$*" in
              *-v*) read pw; [ "$pw" = hunter2 ] ;;
              *) cat >> "$CALLS"; echo "last line of output" ;;
            esac
            ''')

    def test_password_is_checked_and_never_reaches_the_shell(self):
        ok, message = system.run_privileged("echo hello", "hunter2")
        self.assertEqual((ok, message), (True, "last line of output"))
        self.assertNotIn("hunter2", self.calls.read_text())

    def test_wrong_password_runs_nothing(self):
        ok, message = system.run_privileged("echo hello", "nope")
        self.assertEqual((ok, message), (False, "Wrong password"))
        self.assertNotIn("echo hello", self.calls.read_text())

    def test_setup_scripts_are_the_ones_the_phone_app_installs(self):
        assets = ROOT.parent / "app" / "src" / "main" / "assets"
        bluetooth = system.script("bluetooth")
        self.assertIn((assets / "bt_bridge.py").read_text(), bluetooth)
        self.assertNotIn("@BRIDGE@", bluetooth)
        self.assertEqual(system.script("usb"), (assets / "setup_usb.sh").read_text())
        for name in ("ssh", "remove_bluetooth", "remove_usb"):
            subprocess.run(["sh", "-n"], input=system.script(name), text=True, check=True)


class Keys(Sandbox):
    def make(self, **status):
        values = dict(hostname="cz.local", user="pi", addresses=["192.168.1.5"], ssh=False, bluetooth=False, usb=False, findable=False,
                      fingerprints=[("ED25519", "SHA256:" + "a" * 43)])
        values.update(status)
        ran = []
        link = app.LinkApp(read_status=lambda: system.Status(**values), run=lambda script, pw: (ran.append((script, pw)), (True, "done"))[1])
        return link, ran

    def type(self, link, *keys):
        for key in keys:
            link.handle_key(key)
        link.wait()

    def test_enabling_ssh_asks_for_the_password_first(self):
        link, ran = self.make()
        self.type(link, "s")
        self.assertEqual((link.mode, ran), ("PASSWORD", []))
        self.type(link, *"hunter2", "ENTER")
        self.assertEqual((ran[0][1], link.mode, link.message), ("hunter2", "STATUS", "done"))
        self.assertIn("ssh", ran[0][0])
        self.assertEqual(link.password, "")

    def test_each_key_picks_setup_or_removal_from_the_current_state(self):
        for key, state, name in (("b", {}, "bluetooth"), ("b", {"bluetooth": True}, "remove_bluetooth"),
                                 ("u", {}, "usb"), ("u", {"usb": True}, "remove_usb")):
            link, ran = self.make(**state)
            self.type(link, key, "x", "ENTER")
            self.assertEqual(ran[0][0], system.script(name), name)

    def test_s_is_offered_until_ssh_is_on_and_announced(self):
        for state, offered in (({}, True), ({"ssh": True}, True), ({"ssh": True, "findable": True}, False)):
            link, _ = self.make(**state)
            self.type(link, "s")
            self.assertEqual(link.mode == "PASSWORD", offered, state)

    def test_p_reopens_pairing_only_while_bluetooth_is_on(self):
        link, ran = self.make()
        self.type(link, "p")
        self.assertEqual(link.mode, "STATUS")
        link, ran = self.make(bluetooth=True)
        self.type(link, "p", "x", "ENTER")
        self.assertIn("/run/czdeck-bt-pair", ran[0][0])
        self.assertIn("restart czdeck-bt", ran[0][0])

    def test_password_screen_says_what_will_happen_in_plain_words(self):
        for name, words in (("ssh", "turn on SSH"), ("bluetooth", "set up Bluetooth"), ("remove_bluetooth", "remove Bluetooth"),
                            ("usb", "set up USB"), ("remove_usb", "remove USB")):
            self.assertEqual(app.ACTIONS[name], words)

    def test_escape_cancels_and_q_quits(self):
        link, ran = self.make()
        self.type(link, "b", "x", "ESC")
        self.assertEqual((link.mode, link.password, ran), ("STATUS", "", []))
        self.assertTrue(link.handle_key("q"))

    def test_screens_render_at_320x170(self):
        link, _ = self.make()
        for mode in ("STATUS", "PASSWORD", "BUSY"):
            link.mode = mode
            self.assertEqual(len(link.render().to_bgra32()), 320 * 170 * 4)


class Package(Sandbox):
    def test_package_meets_the_store_rules(self):
        subprocess.run(["bash", str(ROOT / "packaging" / "build_deb.sh"), str(self.tmp)], check=True, capture_output=True)
        deb = self.tmp / f"cz-deck-link_{__version__}_arm64.deb"
        tar_bytes = subprocess.run(["dpkg-deb", "--fsys-tarfile", str(deb)], capture_output=True, check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as tar:
            files = [m.name.removeprefix("./") for m in tar.getmembers() if not m.isdir()]
        allowed = ("usr/bin/cz-deck-link", "usr/lib/cz-deck-link/", "usr/share/APPLaunch/", "usr/share/doc/")
        self.assertEqual([f for f in files if not f.startswith(allowed)], [])
        self.assertIn("usr/share/APPLaunch/applications/cz-deck-link.desktop", files)
        store = json.loads((ROOT / "app-builder.json").read_text())["store"]
        self.assertLessEqual(len(store["summary"]), 80)
        for shot in store["screenshots"]:
            self.assertEqual(struct.unpack(">II", (ROOT / shot).read_bytes()[16:24]), (320, 170))
        self.assertEqual(struct.unpack(">II", (ROOT / store["icon"]).read_bytes()[16:24]), (256, 256))
        # The packaged program finds its own scripts once installed.
        out = self.tmp / "root"
        subprocess.run(["dpkg-deb", "-x", str(deb), str(out)], check=True)
        env = dict(os.environ, PYTHONPATH=str(out / "usr/lib/cz-deck-link"), PYTHONDONTWRITEBYTECODE="1")
        probe = "from czdecklink import system; print(len(system.script('bluetooth')))"
        got = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True, cwd=self.tmp)
        self.assertGreater(int(got.stdout or 0), 500, got.stderr)


    def test_package_and_listing_are_gpl(self):
        subprocess.run(["bash", str(ROOT / "packaging" / "build_deb.sh"), str(self.tmp)], check=True, capture_output=True)
        out = self.tmp / "root"
        subprocess.run(["dpkg-deb", "-x", str(self.tmp / f"cz-deck-link_{__version__}_arm64.deb"), str(out)], check=True)
        notice = (out / "usr/share/doc/cz-deck-link/copyright").read_text()
        self.assertIn("GPL-3.0-or-later", notice)
        self.assertIn("Copyright: 2026 Konstantinos Kourtis", notice)
        self.assertEqual(json.loads((ROOT / "app-builder.json").read_text())["store"]["author"]["display_name"], "Konstantinos Kourtis")
        self.assertIn("/usr/share/common-licenses/GPL-3", notice)
        self.assertIn("GNU GENERAL PUBLIC LICENSE", (ROOT / "LICENSE").read_text())
        self.assertEqual(json.loads((ROOT / "app-builder.json").read_text())["store"]["license"], "GPL-3.0-or-later")


if __name__ == "__main__":
    unittest.main()
