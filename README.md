# CZ Deck Link

Runs on the Cardputer Zero and gets it ready for the **CZ Deck** Android app.

| Key | Action |
|---|---|
| `s` | Turn on SSH and announce the Cardputer on your network, so the phone app can find it |
| `p` | While Bluetooth is set up: allow pairing for another 3 minutes |
| `b` | Set up or remove the Bluetooth bridge. After setup, pair your phone within 3 minutes. |
| `u` | Set up or remove USB networking. Reboot afterwards. |
| `r` | Refresh |
| `q` / `Esc` / `4` | Quit |

Every change asks for your sudo password. When the phone app first connects, compare the key it shows with the one on this screen.

Removing the package leaves what you switched on. To stop the announcement: `sudo rm /etc/avahi/services/czdeck.service`.

`cz-deck-link --status` prints the same details over SSH.

## Licence

Copyright (C) 2026 Konstantinos Kourtis. GPL-3.0-or-later; see [LICENSE](LICENSE).
