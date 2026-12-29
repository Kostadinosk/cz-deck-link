# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Konstantinos Kourtis
"""320x170 framebuffer drawing and keyboard input (from CZ Batch Store)."""

from __future__ import annotations

import fcntl
import mmap
import os
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

FB_WIDTH = 320
FB_HEIGHT = 170
DEFAULT_FB_DEVICES = (os.environ.get("APPLAUNCH_LINUX_FBDEV_DEVICE", ""), os.environ.get("LV_LINUX_FBDEV_DEVICE", ""), "/dev/fb_lcd", "/dev/fb0")
DEFAULT_KBD_DEVICES = (
    os.environ.get("APPLAUNCH_LINUX_KEYBOARD_DEVICE", ""),
    os.environ.get("LV_LINUX_KEYBOARD_DEVICE", ""),
    "/dev/input/cardputer-zero-internal",
    "/dev/input/by-path/platform-3f804000.i2c-event",
)


_FONT_5X8: Dict[str, Tuple[int, ...]] = {
    " ": (0, 0, 0, 0, 0, 0, 0, 0),
    "!": (4, 4, 4, 4, 4, 0, 4, 0),
    '"': (10, 10, 0, 0, 0, 0, 0, 0),
    "#": (10, 31, 10, 10, 31, 10, 0, 0),
    "$": (4, 15, 20, 14, 5, 30, 4, 0),
    "%": (24, 25, 2, 4, 8, 19, 3, 0),
    "&": (12, 18, 20, 8, 21, 18, 13, 0),
    "'": (4, 4, 0, 0, 0, 0, 0, 0),
    "(": (2, 4, 8, 8, 8, 4, 2, 0),
    ")": (8, 4, 2, 2, 2, 4, 8, 0),
    "*": (0, 4, 21, 14, 21, 4, 0, 0),
    "+": (0, 4, 4, 31, 4, 4, 0, 0),
    ",": (0, 0, 0, 0, 0, 4, 4, 8),
    "-": (0, 0, 0, 31, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 6, 6, 0),
    "/": (1, 1, 2, 4, 8, 16, 16, 0),
    "0": (14, 17, 19, 21, 25, 17, 14, 0),
    "1": (4, 12, 4, 4, 4, 4, 14, 0),
    "2": (14, 17, 1, 6, 8, 16, 31, 0),
    "3": (30, 1, 1, 14, 1, 1, 30, 0),
    "4": (2, 6, 10, 18, 31, 2, 2, 0),
    "5": (31, 16, 30, 1, 1, 17, 14, 0),
    "6": (14, 16, 30, 17, 17, 17, 14, 0),
    "7": (31, 1, 2, 4, 8, 8, 8, 0),
    "8": (14, 17, 17, 14, 17, 17, 14, 0),
    "9": (14, 17, 17, 15, 1, 2, 12, 0),
    ":": (0, 6, 6, 0, 6, 6, 0, 0),
    ";": (0, 6, 6, 0, 6, 4, 4, 8),
    "<": (2, 4, 8, 16, 8, 4, 2, 0),
    "=": (0, 0, 31, 0, 31, 0, 0, 0),
    ">": (8, 4, 2, 1, 2, 4, 8, 0),
    "?": (14, 17, 1, 6, 4, 0, 4, 0),
    "@": (14, 17, 23, 21, 23, 16, 14, 0),
    "A": (14, 17, 17, 31, 17, 17, 17, 0),
    "B": (30, 17, 17, 30, 17, 17, 30, 0),
    "C": (14, 17, 16, 16, 16, 17, 14, 0),
    "D": (28, 18, 17, 17, 17, 18, 28, 0),
    "E": (31, 16, 16, 30, 16, 16, 31, 0),
    "F": (31, 16, 16, 30, 16, 16, 16, 0),
    "G": (14, 17, 16, 23, 17, 17, 15, 0),
    "H": (17, 17, 17, 31, 17, 17, 17, 0),
    "I": (14, 4, 4, 4, 4, 4, 14, 0),
    "J": (7, 2, 2, 2, 18, 18, 12, 0),
    "K": (17, 18, 20, 24, 20, 18, 17, 0),
    "L": (16, 16, 16, 16, 16, 16, 31, 0),
    "M": (17, 27, 21, 21, 17, 17, 17, 0),
    "N": (17, 25, 21, 19, 17, 17, 17, 0),
    "O": (14, 17, 17, 17, 17, 17, 14, 0),
    "P": (30, 17, 17, 30, 16, 16, 16, 0),
    "Q": (14, 17, 17, 17, 21, 18, 13, 0),
    "R": (30, 17, 17, 30, 20, 18, 17, 0),
    "S": (15, 16, 16, 14, 1, 1, 30, 0),
    "T": (31, 4, 4, 4, 4, 4, 4, 0),
    "U": (17, 17, 17, 17, 17, 17, 14, 0),
    "V": (17, 17, 17, 17, 17, 10, 4, 0),
    "W": (17, 17, 17, 21, 21, 27, 17, 0),
    "X": (17, 17, 10, 4, 10, 17, 17, 0),
    "Y": (17, 17, 10, 4, 4, 4, 4, 0),
    "Z": (31, 1, 2, 4, 8, 16, 31, 0),
    "[": (14, 8, 8, 8, 8, 8, 14, 0),
    "\\": (16, 16, 8, 4, 2, 1, 1, 0),
    "]": (14, 2, 2, 2, 2, 2, 14, 0),
    "^": (4, 10, 17, 0, 0, 0, 0, 0),
    "_": (0, 0, 0, 0, 0, 0, 0, 31),
    "`": (8, 4, 0, 0, 0, 0, 0, 0),
    "a": (0, 0, 14, 1, 15, 17, 15, 0),
    "b": (16, 16, 30, 17, 17, 17, 30, 0),
    "c": (0, 0, 14, 17, 16, 17, 14, 0),
    "d": (1, 1, 15, 17, 17, 17, 15, 0),
    "e": (0, 0, 14, 17, 31, 16, 14, 0),
    "f": (6, 8, 28, 8, 8, 8, 8, 0),
    "g": (0, 0, 15, 17, 17, 15, 1, 14),
    "h": (16, 16, 30, 17, 17, 17, 17, 0),
    "i": (4, 0, 12, 4, 4, 4, 14, 0),
    "j": (2, 0, 6, 2, 2, 2, 18, 12),
    "k": (16, 16, 18, 20, 24, 20, 18, 0),
    "l": (12, 4, 4, 4, 4, 4, 14, 0),
    "m": (0, 0, 26, 21, 21, 21, 17, 0),
    "n": (0, 0, 30, 17, 17, 17, 17, 0),
    "o": (0, 0, 14, 17, 17, 17, 14, 0),
    "p": (0, 0, 30, 17, 17, 30, 16, 16),
    "q": (0, 0, 15, 17, 17, 15, 1, 1),
    "r": (0, 0, 22, 25, 16, 16, 16, 0),
    "s": (0, 0, 15, 16, 14, 1, 30, 0),
    "t": (8, 8, 28, 8, 8, 9, 6, 0),
    "u": (0, 0, 17, 17, 17, 19, 13, 0),
    "v": (0, 0, 17, 17, 17, 10, 4, 0),
    "w": (0, 0, 17, 17, 21, 21, 10, 0),
    "x": (0, 0, 17, 10, 4, 10, 17, 0),
    "y": (0, 0, 17, 17, 17, 15, 1, 14),
    "z": (0, 0, 31, 2, 4, 8, 31, 0),
    "{": (6, 8, 8, 16, 8, 8, 6, 0),
    "|": (4, 4, 4, 4, 4, 4, 4, 0),
    "}": (12, 2, 2, 1, 2, 2, 12, 0),
    "~": (0, 0, 8, 21, 2, 0, 0, 0),
}

COL_BG = (15, 23, 34)
COL_HEADER = (20, 184, 166)
COL_HEADER_WARN = (234, 179, 8)
COL_HEADER_TEXT = (9, 14, 22)
COL_BAR = (26, 38, 54)
COL_ROW_SEL = (38, 66, 98)
COL_TEXT = (236, 242, 248)
COL_DIM = (142, 160, 180)
COL_GREEN = (52, 211, 153)
COL_YELLOW = (251, 191, 36)
COL_RED = (248, 113, 113)
COL_CYAN = (56, 189, 248)
COL_BORDER = (51, 72, 96)

KEY_LEFTSHIFT = 42
KEY_RIGHTSHIFT = 54

_EVDEV_KEYMAP: Dict[int, str] = {
    1: "ESC", 14: "BACKSPACE", 15: "TAB", 28: "ENTER", 57: "SPACE",
    103: "UP", 108: "DOWN", 105: "LEFT", 106: "RIGHT", 104: "PGUP", 109: "PGDN",
    16: "q", 17: "w", 18: "e", 19: "r", 20: "t", 21: "y", 22: "u", 23: "i", 24: "o", 25: "p",
    30: "a", 31: "s", 32: "d", 33: "f", 34: "g", 35: "h", 36: "j", 37: "k", 38: "l",
    44: "z", 45: "x", 46: "c", 47: "v", 48: "b", 49: "n", 50: "m",
    53: "/", 12: "-", 13: "=", 26: "[", 27: "]", 39: ";", 40: "'", 51: ",", 52: ".",
    2: "1", 3: "2", 4: "3", 5: "4", 6: "5", 7: "6", 8: "7", 9: "8", 10: "9", 11: "0",
}

_SHIFT_MAP: Dict[str, str] = {
    "1": "!", "2": "@", "3": "#", "4": "$", "5": "%", "6": "^", "7": "&", "8": "*", "9": "(", "0": ")",
    "-": "_", "=": "+", "[": "{", "]": "}", ";": ":", "'": '"', ",": "<", ".": ">", "/": "?",
}


# Linux fbdev ioctl constants
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602


@dataclass
class FramebufferInfo:
    width: int = FB_WIDTH
    height: int = FB_HEIGHT
    bpp: int = 16
    line_length: int = FB_WIDTH * 2
    bgr: bool = False


def probe_fb_info(fb_fd: int, fb_path: str) -> FramebufferInfo:
    """Read real screen geometry, stride, and channel order via Linux fbdev ioctls."""
    info = FramebufferInfo()
    try:
        vinfo = bytearray(160)
        fcntl.ioctl(fb_fd, FBIOGET_VSCREENINFO, vinfo)
        xres, yres = struct.unpack_from("II", vinfo, 0)
        bpp = struct.unpack_from("I", vinfo, 24)[0]
        red_offset = struct.unpack_from("I", vinfo, 32)[0]
        blue_offset = struct.unpack_from("I", vinfo, 56)[0]
        if xres > 0 and yres > 0:
            info.width = xres
            info.height = yres
        if bpp in (16, 32):
            info.bpp = bpp
        info.bgr = blue_offset > red_offset
    except OSError:
        name = os.path.basename(fb_path)
        bpp_file = Path(f"/sys/class/graphics/{name}/bits_per_pixel")
        if bpp_file.is_file():
            try:
                info.bpp = int(bpp_file.read_text().strip())
            except (OSError, ValueError):
                pass

    try:
        finfo = bytearray(68)
        fcntl.ioctl(fb_fd, FBIOGET_FSCREENINFO, finfo)
        line_len = struct.unpack_from("I", finfo, 48)[0]
        if line_len >= info.width * (info.bpp // 8):
            info.line_length = line_len
        else:
            info.line_length = info.width * (info.bpp // 8)
    except OSError:
        info.line_length = info.width * (info.bpp // 8)
    return info


class Canvas320x170:
    """In-memory 320x170 RGB888 canvas with RGB565/BGR565/BGRA32 + stride export."""

    def __init__(self, width: int = FB_WIDTH, height: int = FB_HEIGHT) -> None:
        self.width = width
        self.height = height
        self.buf = bytearray(width * height * 3)

    def clear(self, color: Tuple[int, int, int] = COL_BG) -> None:
        self.buf[:] = bytes(color) * (self.width * self.height)

    def fill_rect(self, x: int, y: int, w: int, h: int, color: Tuple[int, int, int]) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        row_bytes = bytes(color) * (x1 - x0)
        stride = self.width * 3
        for yy in range(y0, y1):
            start = yy * stride + x0 * 3
            self.buf[start : start + len(row_bytes)] = row_bytes

    def draw_text(self, x: int, y: int, text: str, color: Tuple[int, int, int], max_chars: Optional[int] = None) -> None:
        if max_chars is not None and len(text) > max_chars:
            text = text[: max(0, max_chars - 1)] + "~" if max_chars > 1 else text[:max_chars]
        r, g, b = color
        stride = self.width * 3
        cx = x
        for ch in text:
            if cx + 5 > self.width:
                break
            glyph = _FONT_5X8.get(ch, _FONT_5X8["?"])
            for row_i, mask in enumerate(glyph):
                py = y + row_i
                if py < 0 or py >= self.height:
                    continue
                row_off = py * stride
                for col_i in range(5):
                    if mask & (16 >> col_i):
                        px = cx + col_i
                        if 0 <= px < self.width:
                            idx = row_off + px * 3
                            self.buf[idx] = r
                            self.buf[idx + 1] = g
                            self.buf[idx + 2] = b
            cx += 6

    def to_rgb565(self, *, bgr: bool = False) -> bytes:
        out = bytearray(self.width * self.height * 2)
        b = self.buf
        j = 0
        if bgr:
            for i in range(0, len(b), 3):
                val = ((b[i + 2] & 0xF8) << 8) | ((b[i + 1] & 0xFC) << 3) | (b[i] >> 3)
                out[j] = val & 0xFF
                out[j + 1] = (val >> 8) & 0xFF
                j += 2
        else:
            for i in range(0, len(b), 3):
                val = ((b[i] & 0xF8) << 8) | ((b[i + 1] & 0xFC) << 3) | (b[i + 2] >> 3)
                out[j] = val & 0xFF
                out[j + 1] = (val >> 8) & 0xFF
                j += 2
        return bytes(out)

    def to_bgra32(self) -> bytes:
        out = bytearray(self.width * self.height * 4)
        b = self.buf
        j = 0
        for i in range(0, len(b), 3):
            out[j] = b[i + 2]
            out[j + 1] = b[i + 1]
            out[j + 2] = b[i]
            out[j + 3] = 255
            j += 4
        return bytes(out)


def find_framebuffer_device() -> Optional[str]:
    for dev in DEFAULT_FB_DEVICES:
        if dev and os.path.exists(dev):
            return dev
    return None


def find_keyboard_device() -> Optional[str]:
    """Locate the Cardputer Zero keyboard evdev node via env vars or /sys/class/input names."""
    for dev in DEFAULT_KBD_DEVICES:
        if dev and os.path.exists(dev):
            return dev

    # Inspect /sys/class/input/event*/device/name to prefer actual keyboards over IMUs/buttons
    sys_input = Path("/sys/class/input")
    if sys_input.is_dir():
        preferred_tokens = ("cardputer", "tca8418", "keyboard", "kbd", "keypad")
        candidates: List[Tuple[int, str]] = []
        for ev_dir in sorted(sys_input.glob("event*")):
            dev_node = f"/dev/input/{ev_dir.name}"
            if not os.path.exists(dev_node):
                continue
            name_file = ev_dir / "device" / "name"
            name = ""
            if name_file.is_file():
                try:
                    name = name_file.read_text(encoding="utf-8", errors="replace").strip().lower()
                except OSError:
                    pass
            score = 0
            for idx, tok in enumerate(preferred_tokens):
                if tok in name:
                    score = len(preferred_tokens) - idx
                    break
            if score > 0:
                candidates.append((score, dev_node))
        if candidates:
            candidates.sort(key=lambda x: -x[0])
            return candidates[0][1]
    return None


def apply_shift(key: str, shift_held: bool) -> str:
    if not shift_held or len(key) != 1:
        return key
    if key.isalpha():
        return key.upper()
    return _SHIFT_MAP.get(key, key)


def flush(canvas, fb_mmap: mmap.mmap, fb_info: FramebufferInfo) -> None:
    raw = canvas.to_bgra32() if fb_info.bpp == 32 else canvas.to_rgb565(bgr=fb_info.bgr)
    px_bytes = 4 if fb_info.bpp == 32 else 2
    row_bytes = FB_WIDTH * px_bytes
    if fb_info.line_length == row_bytes:
        fb_mmap.seek(0)
        fb_mmap.write(raw[: len(fb_mmap)])
    else:
        # Handle padded stride cleanly
        for y in range(min(FB_HEIGHT, fb_info.height)):
            dst_off = y * fb_info.line_length
            if dst_off + row_bytes > len(fb_mmap):
                break
            fb_mmap.seek(dst_off)
            fb_mmap.write(raw[y * row_bytes : (y + 1) * row_bytes])
