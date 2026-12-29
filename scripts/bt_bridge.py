#!/usr/bin/env python3
"""CZ Deck Bluetooth bridge: forwards an RFCOMM serial connection to the local SSH server.

SSH still authenticates and encrypts everything. Pairing is accepted only while the service
was started with the flag file /run/czdeck-bt-pair present, and for three minutes.
"""
import os
import socket
import threading

UUID = "7a1c3b52-9f0e-4d6a-8b2e-5c0d1e2f3a4b"
PAIR_FLAG = "/run/czdeck-bt-pair"
SSH_ADDRESS = ("127.0.0.1", 22)


def pump(read, write, done):
    try:
        while True:
            data = read(4096)
            if not data:
                break
            write(data)
    except OSError:
        pass
    finally:
        done()


def bridge(fd, address=SSH_ADDRESS):
    """Copy bytes both ways between file descriptor `fd` and a new TCP connection."""
    os.set_blocking(fd, True)
    sock = socket.create_connection(address, timeout=10)
    sock.settimeout(None)

    def write_fd(data):
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view) :]

    def stop():
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    down = threading.Thread(target=pump, args=(sock.recv, write_fd, lambda: None), daemon=True)
    down.start()
    pump(lambda n: os.read(fd, n), sock.sendall, stop)
    down.join(timeout=5)
    sock.close()
    os.close(fd)


def main():
    import dbus
    import dbus.mainloop.glib
    import dbus.service
    from gi.repository import GLib

    class Profile(dbus.service.Object):
        @dbus.service.method("org.bluez.Profile1", in_signature="oha{sv}", out_signature="")
        def NewConnection(self, device, fd, properties):
            threading.Thread(target=bridge, args=(fd.take(),), daemon=True).start()

        @dbus.service.method("org.bluez.Profile1", in_signature="o", out_signature="")
        def RequestDisconnection(self, device):
            pass

        @dbus.service.method("org.bluez.Profile1")
        def Release(self):
            pass

    class Agent(dbus.service.Object):
        @dbus.service.method("org.bluez.Agent1", in_signature="ou", out_signature="")
        def RequestConfirmation(self, device, passkey):
            pass

        @dbus.service.method("org.bluez.Agent1", in_signature="o", out_signature="")
        def RequestAuthorization(self, device):
            pass

        @dbus.service.method("org.bluez.Agent1", in_signature="os", out_signature="")
        def AuthorizeService(self, device, uuid):
            pass

        @dbus.service.method("org.bluez.Agent1")
        def Cancel(self):
            pass

    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SystemBus()
    root = bus.get_object("org.bluez", "/org/bluez")
    Profile(bus, "/czdeck/profile")
    dbus.Interface(root, "org.bluez.ProfileManager1").RegisterProfile(
        "/czdeck/profile",
        UUID,
        {"Name": "CZ Deck", "Role": "server", "Channel": dbus.UInt16(22), "RequireAuthentication": True},
    )

    adapter = dbus.Interface(bus.get_object("org.bluez", "/org/bluez/hci0"), "org.freedesktop.DBus.Properties")
    adapter.Set("org.bluez.Adapter1", "Powered", dbus.Boolean(True))

    if os.path.exists(PAIR_FLAG):
        os.unlink(PAIR_FLAG)
        Agent(bus, "/czdeck/agent")
        agents = dbus.Interface(root, "org.bluez.AgentManager1")
        agents.RegisterAgent("/czdeck/agent", "NoInputNoOutput")
        agents.RequestDefaultAgent("/czdeck/agent")
        adapter.Set("org.bluez.Adapter1", "DiscoverableTimeout", dbus.UInt32(180))
        adapter.Set("org.bluez.Adapter1", "Pairable", dbus.Boolean(True))
        adapter.Set("org.bluez.Adapter1", "Discoverable", dbus.Boolean(True))

        def close_window():
            agents.UnregisterAgent("/czdeck/agent")
            adapter.Set("org.bluez.Adapter1", "Pairable", dbus.Boolean(False))
            return False

        GLib.timeout_add_seconds(180, close_window)

    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
