<div align="center">

<img src="packaging/store-icon.png" width="96" alt="CZ Deck Link icon">

# CZ Deck Link

**Gets your Cardputer Zero ready for the CZ Deck Android app.**

[![Downloads](https://img.shields.io/github/downloads/Kostadinosk/cz-deck-link/total?logo=github)](https://github.com/Kostadinosk/cz-deck-link/releases)
[![Release](https://img.shields.io/github/v/release/Kostadinosk/cz-deck-link)](https://github.com/Kostadinosk/cz-deck-link/releases/latest)
[![Stars](https://img.shields.io/github/stars/Kostadinosk/cz-deck-link?style=flat&logo=github)](https://github.com/Kostadinosk/cz-deck-link/stargazers)
[![Forks](https://img.shields.io/github/forks/Kostadinosk/cz-deck-link?style=flat)](https://github.com/Kostadinosk/cz-deck-link/forks)
[![Issues](https://img.shields.io/github/issues/Kostadinosk/cz-deck-link)](https://github.com/Kostadinosk/cz-deck-link/issues)
[![Last commit](https://img.shields.io/github/last-commit/Kostadinosk/cz-deck-link)](https://github.com/Kostadinosk/cz-deck-link/commits/main)

![Version](https://img.shields.io/badge/version-0.2.0-brightgreen)
![Licence](https://img.shields.io/badge/licence-GPL--3.0--or--later-blue)
![Platform](https://img.shields.io/badge/Cardputer%20Zero-arm64-teal)
![Python](https://img.shields.io/badge/python-3.9%2B-yellow?logo=python&logoColor=white)

</div>

> [!NOTE]
> Neither this program nor its Bluetooth and USB setup has been tested on a real Cardputer Zero yet. Submitted to the Cardputer Store and [awaiting review](https://github.com/CardputerZero/packages/pull/2102).

## Install

On the Cardputer Zero:

```bash
wget https://raw.githubusercontent.com/Kostadinosk/cz-deck-link/main/dist/cz-deck-link_0.2.0_arm64.deb
sudo apt install ./cz-deck-link_0.2.0_arm64.deb
```

Then open **CZ Deck Link** from the launcher and [CZ Deck](https://github.com/Kostadinosk/cz-deck) on your phone.

## Keys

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

## Development

```bash
bash packaging/build_deb.sh        # writes dist/cz-deck-link_<version>_arm64.deb
python3 -B -m unittest discover -s tests
```

`scripts/` holds the Bluetooth and USB setup steps. The CZ Deck app ships its own copy, so change both together.

Neither this program nor its Bluetooth and USB setup has been tested on a real Cardputer yet.

## Related projects

| Project | What it does | Runs on |
|---|---|---|
| [CZ Batch Store](https://github.com/Kostadinosk/cz-batch-store) | Install, upgrade and remove many Store apps at once | Cardputer Zero |
| [CZ Deck](https://github.com/Kostadinosk/cz-deck) | Manage your Cardputer from your phone | Android |
| **CZ Deck Link** (this one) | Gets the Cardputer ready for CZ Deck | Cardputer Zero |

## Licence

Copyright (C) 2026 Konstantinos Kourtis. GPL-3.0-or-later; see [LICENSE](LICENSE).
