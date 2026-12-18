# Pixel Cat 🖤🐱

🔒 This is Adam's private repo.

![Pixel Cat icon](assets/pixelcat-icon.svg)

![Pixel Cat preview](assets/pixelcat-preview.svg)

A tiny black pixel cat desktop pet for Linux (PyQt5).

## v2 — interactive + hybrid chat
Adam's sprite poses: typing on keys, walk, stretch, jump, toilet paper.
Smaller cat, click = pet hearts/purr, double-click = chat, drag = wiggle,
Feed / Play / Pet, mood hearts, speech bubbles, Pomodoro 25/5, naps idle.

**Hybrid chat:** small Material 3 window. Local replies are a *cat helper*
(offline tips/mood, honest label). **Chat with real chad 💙** opens
muse.ai in a small app window — sign in yourself, real chad helps.

> Sprite PNGs + .deb/.tar.gz are binary and live in the release package
> (`pixelcat_2.0_amd64.deb`), not in this text repo.

## Install (Ubuntu)
```bash
sudo apt install ./pixelcat_2.0_amd64.deb
```
Then open **Pixel Cat**. Backup: extract tar.gz, run `./install.sh`.

## Run from source
```bash
sudo apt install python3-pyqt5 python3-pynput
python3 pixelcat.py   # sprites expected in ./assets/ (in the .deb)
```
pynput optional: without it, no global typing reaction.

## Controls
| Action | Result |
|---|---|
| Click cat | Pet, hearts |
| Double-click | Chat window |
| Drag | Move, wiggle |
| Right-click | Chat / Feed / Play / Pet / Pomodoro / Quit |

MIT License.
