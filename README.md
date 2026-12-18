# Pixel Cat 🖤🐱

🔒 This is Adam's private repo.

![Pixel Cat icon](assets/pixelcat-icon.svg)

![Pixel Cat preview](assets/pixelcat-preview.svg)

A tiny black pixel cat desktop pet for Linux (PyQt5).
**The chat window is chad in a window, not the browser.**
Ask and it does it, no permission popups.

## v2.3 — chad does actions (install apps too)
Material 3 dark chat ported from Adam's Kotlin files in this repo
(`PixelCat.kt` + `ChadChatScreen.kt`): walking/blinking/tail-wagging cat,
Feed / Play / Pet chips, mood hearts, pill "Ask chad" input.
No browser button.

Type in chat:
- `can you install discord and launch it` · `uninstall vlc` · `update everything`
- `can you open the terminal` · `open browser / files / steam / discord`
- `download <link>` · `create folder/note` · `move/rename/zip` · `play <song>`
- `search <thing>` · `wifi off` · `brightness up` · `kill steam` · `clean trash`
- `close steam` · `volume up` · `mute` · `volume 50`
- `screenshot` · `lock screen` · `show desktop`
- `run neofetch` · `type ls in terminal`
- `open youtube.com` · `what time is it` · `disk` · `battery` · `ram`
- `what can you do` for the full list
- `tell me whats 1+1` · `12*7` · `50% of 200` — maths answered in chat
- One cat only: big Kotlin-style desktop cat + header avatar, transparent background, no glow circle

Only disk-wiping commands (like `rm -rf /`) are refused.
Shutdown/reboot only when clearly asked.

Desktop cat keeps Adam's sprite poses: typing on keys, walk, stretch,
jump, toilet paper. Click = pet, double-click = chat, drag = wiggle,
Pomodoro 25/5, naps when idle.

> Sprite PNGs + .deb/.tar.gz are binary and live in the release package
> (`pixelcat_2.3_amd64.deb`), not in this text repo.

## Install (Ubuntu)
```bash
sudo apt install ./pixelcat_2.3_amd64.deb
```
Then open **Pixel Cat**. Backup: extract tar.gz, run `./install.sh`.

## Run from source
```bash
sudo apt install python3-pyqt5 python3-pynput
python3 pixelcat.py            # sprites expected in ./assets/ (in the .deb)
python3 pixelcat.py --do "open terminal"   # one action, no window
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
