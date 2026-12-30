"""Draw the icons (needs Pillow) and render the store screenshots with the app's own drawing code."""

import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from czdecklink import app, system  # noqa: E402


def icon(path: Path, pixels: int) -> None:
    s = 256
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 8, 247, 247], radius=52, fill=(18, 28, 38), outline=(45, 212, 191), width=8)
    d.rounded_rectangle([40, 76, 112, 196], radius=14, outline=(56, 189, 248), width=10)  # phone
    d.rounded_rectangle([144, 112, 220, 196], radius=12, fill=(45, 212, 191))  # Cardputer
    d.rectangle([156, 124, 208, 156], fill=(9, 14, 22))
    for r in (24, 48):  # link waves
        d.arc([128 - r, 76 - r, 128 + r, 76 + r], 200, 340, fill=(251, 191, 36), width=9)
    img.resize((pixels, pixels), Image.LANCZOS).save(path)


def png(path: Path, bgra: bytes) -> None:
    rows = bytearray()
    for y in range(170):
        rows.append(0)
        row = bgra[y * 1280 : (y + 1) * 1280]
        for x in range(0, 1280, 4):
            rows += bytes((row[x + 2], row[x + 1], row[x]))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path.parent.mkdir(exist_ok=True)
    head = struct.pack(">IIBBBBB", 320, 170, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b""))


if __name__ == "__main__":
    icon(ROOT / "packaging" / "store-icon.png", 256)
    icon(ROOT / "packaging" / "icon.png", 100)
    # Example values, not a real device.
    example = system.Status(
        "cardputerzero.local", "pi", ["192.168.1.42"], True, True, False,
        [("ED25519", "SHA256:Zk3example9Qm1vT7cLpYw2Rb8HnAa0dUe5sGfJxKoI"), ("ECDSA", "SHA256:p4EXAMPLEx7Lr2QsVd9TnBc6MwHaY1jUz8FgKoR3eXi")],
        findable=True,
    )
    link = app.LinkApp(read_status=lambda: example)
    png(ROOT / "screenshots" / "status.png", link.render().to_bgra32())
    link.handle_key("b")
    for ch in "secret":
        link.handle_key(ch)
    png(ROOT / "screenshots" / "password.png", link.render().to_bgra32())
