import os
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("dpkg-deb"), "needs dpkg-deb")
class LauncherIconTest(unittest.TestCase):
    """APPLaunch looks relative Icon= paths up under share/images/ and draws them at 100x100."""

    def test_the_launcher_can_find_the_icon(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["bash", str(ROOT / "packaging" / "build_deb.sh"), tmp], check=True, capture_output=True)
            (deb,) = Path(tmp).glob("*.deb")
            root = Path(tmp) / "root"
            subprocess.run(["dpkg-deb", "-x", str(deb), str(root)], check=True)
            launch = root / "usr" / "share" / "APPLaunch"
            (desktop,) = (launch / "applications").glob("*.desktop")
            fields = dict(l.split("=", 1) for l in desktop.read_text().splitlines() if "=" in l)
            self.assertTrue(fields["Icon"].startswith("share/images/"), fields["Icon"])
            data = (launch / fields["Icon"]).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", data[16:24]), (100, 100))


if __name__ == "__main__":
    unittest.main()
