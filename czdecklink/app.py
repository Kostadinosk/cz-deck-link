# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Konstantinos Kourtis
"""CZ Deck Link: shows how to connect the CZ Deck phone app and switches on what it needs."""

from __future__ import annotations

import argparse
import mmap
import os
import select
import struct
import threading
from typing import Callable

from . import __version__, gfx, system

_SHIFTED = (gfx.KEY_LEFTSHIFT, gfx.KEY_RIGHTSHIFT)
ACTIONS = {"ssh": "turn on SSH", "bluetooth": "set up Bluetooth", "remove_bluetooth": "remove Bluetooth",
           "usb": "set up USB", "remove_usb": "remove USB",
           "announce": "let your phone find it", "pair": "pair a phone"}


class LinkApp:
    def __init__(self, read_status: Callable = system.read_status, run: Callable = system.run_privileged) -> None:
        self._read_status = read_status
        self._run = run
        self.canvas = gfx.Canvas320x170()
        self.status = read_status()
        self.mode = "STATUS"  # STATUS | PASSWORD | BUSY
        self.password = ""
        self.message = ""
        self.pending = ""
        self.shift_held = False
        self.dirty = True
        self._worker: threading.Thread | None = None

    def wait(self) -> None:
        if self._worker:
            self._worker.join(5)

    def _ask(self, script_name: str) -> None:
        self.pending, self.password, self.mode = script_name, "", "PASSWORD"

    def _start(self) -> None:
        password, self.password, self.mode = self.password, "", "BUSY"
        body = system.script(self.pending)

        def work() -> None:
            try:
                ok, message = self._run(body, password)
                self.status = self._read_status()
                self.message = message if ok else f"Failed: {message}"
            except Exception as exc:  # noqa: BLE001 - must leave the busy screen
                self.message = f"Failed: {exc}"
            self.mode, self.dirty = "STATUS", True

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    def handle_key(self, key: str) -> bool:
        """Returns True when the app should exit."""
        self.dirty = True
        if self.mode == "BUSY":
            return False
        if self.mode == "PASSWORD":
            if key == "ESC":
                self.password, self.mode = "", "STATUS"
            elif key == "BACKSPACE":
                self.password = self.password[:-1]
            elif key == "ENTER":
                self._start()
            elif key == "SPACE":
                self.password += " "
            elif len(key) == 1:
                self.password += gfx.apply_shift(key, self.shift_held)
            return False
        if key in ("q", "ESC", "4"):
            return True
        if key == "s" and not (self.status.ssh and self.status.findable):
            self._ask("announce" if self.status.ssh else "ssh")
        elif key == "p" and self.status.bluetooth:
            self._ask("pair")
        elif key == "b":
            self._ask("remove_bluetooth" if self.status.bluetooth else "bluetooth")
        elif key == "u":
            self._ask("remove_usb" if self.status.usb else "usb")
        elif key == "r":
            self.status, self.message = self._read_status(), "Refreshed"
        return False

    def render(self) -> "gfx.Canvas320x170":
        c, s = self.canvas, self.status
        c.clear(gfx.COL_BG)
        c.fill_rect(0, 0, gfx.FB_WIDTH, 16, gfx.COL_HEADER)
        c.draw_text(4, 4, "CZ Deck Link", gfx.COL_HEADER_TEXT)
        c.fill_rect(0, 154, gfx.FB_WIDTH, 16, gfx.COL_BAR)
        if self.mode == "PASSWORD":
            c.draw_text(8, 34, f"sudo password to {ACTIONS.get(self.pending, 'continue')}:", gfx.COL_TEXT, max_chars=50)
            c.fill_rect(8, 54, 304, 18, gfx.COL_BAR)
            c.draw_text(14, 59, "*" * len(self.password) + "_", gfx.COL_CYAN, max_chars=48)
            c.draw_text(4, 158, "ENTER:OK  BKSP:Del  ESC:Cancel", gfx.COL_CYAN)
            return c
        if self.mode == "BUSY":
            c.draw_text(8, 60, "Working, this can take a few minutes...", gfx.COL_YELLOW, max_chars=50)
            c.draw_text(8, 76, "Keep the Cardputer powered.", gfx.COL_DIM)
            return c
        on = lambda flag: ("ON", gfx.COL_GREEN) if flag else ("off", gfx.COL_DIM)
        c.draw_text(8, 22, "In CZ Deck on your phone, add:", gfx.COL_DIM)
        c.draw_text(8, 36, f"{s.user}@{s.hostname}", gfx.COL_TEXT, max_chars=50)
        c.draw_text(8, 48, "or " + ", ".join(s.addresses or ["(no network)"]), gfx.COL_CYAN, max_chars=50)
        for i, (label, flag) in enumerate((("SSH", s.ssh), ("Bluetooth", s.bluetooth), ("USB", s.usb))):
            text, colour = on(flag)
            c.draw_text(8 + i * 104, 66, f"{label}:", gfx.COL_DIM)
            c.draw_text(8 + i * 104 + (len(label) + 2) * 6, 66, text, colour)
        c.draw_text(8, 86, "Check the phone shows the same key:", gfx.COL_DIM)
        for i, (kind, value) in enumerate(s.fingerprints[:2]):
            c.draw_text(8, 100 + i * 24, kind, gfx.COL_DIM)
            c.draw_text(8, 110 + i * 24, value, gfx.COL_TEXT, max_chars=50)
        if self.message:
            c.draw_text(8, 144, self.message, gfx.COL_YELLOW, max_chars=50)
        hints = [] if s.ssh and s.findable else ["s:Find" if s.ssh else "s:SSH"]
        hints += ["b:BT"] + (["p:Pair"] if s.bluetooth else []) + ["u:USB", "r:Refresh", "q:Quit"]
        c.draw_text(4, 158, "  ".join(hints), gfx.COL_CYAN, max_chars=52)
        return c

    def loop(self) -> int:
        fb_dev, kbd_dev = gfx.find_framebuffer_device(), gfx.find_keyboard_device()
        if not fb_dev or not kbd_dev:
            raise SystemExit("CZ Deck Link needs the Cardputer's screen and keyboard. Try: cz-deck-link --status")
        event = "llHHI"
        size = struct.calcsize(event)
        fb_fd = os.open(fb_dev, os.O_RDWR)
        kbd_fd = os.open(kbd_dev, os.O_RDONLY | os.O_NONBLOCK)
        try:
            info = gfx.probe_fb_info(fb_fd, fb_dev)
            with mmap.mmap(fb_fd, info.line_length * info.height, mmap.MAP_SHARED, mmap.PROT_WRITE | mmap.PROT_READ) as screen:
                while True:
                    if self.dirty:
                        self.dirty = False
                        gfx.flush(self.render(), screen, info)
                    if not select.select([kbd_fd], [], [], 0.2)[0]:
                        continue
                    data = os.read(kbd_fd, size)
                    if len(data) < size:
                        continue
                    _, _, kind, code, value = struct.unpack(event, data)
                    if kind != 1:
                        continue
                    if code in _SHIFTED:
                        self.shift_held = value in (1, 2)
                    elif value in (1, 2) and (key := gfx._EVDEV_KEYMAP.get(code)) and self.handle_key(key):
                        return 0
        finally:
            os.close(fb_fd)
            os.close(kbd_fd)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="cz-deck-link", description="Connect the CZ Deck phone app to this Cardputer.")
    parser.add_argument("--version", action="version", version=f"cz-deck-link {__version__}")
    parser.add_argument("--status", action="store_true", help="Print the connection details and exit")
    args = parser.parse_args(argv)
    if args.status:
        s = system.read_status()
        print(f"Add in CZ Deck: {s.user}@{s.hostname} ({', '.join(s.addresses) or 'no network'})")
        print(f"SSH: {'on' if s.ssh else 'off'}  Bluetooth: {'on' if s.bluetooth else 'off'}  USB: {'on' if s.usb else 'off'}")
        for kind, value in s.fingerprints:
            print(f"{kind} {value}")
        return 0
    return LinkApp().loop()
