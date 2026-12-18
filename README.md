# 🐱 Pixel Cat

<p align="center">
  <img src="assets/pixelcat-icon.svg" width="160" alt="Pixel Cat icon — black pixel cat on black background">
</p>

A tiny pixel cat that lives on your Linux desktop. She breathes, watches your
cursor, taps her paws while you type, and naps when you go idle. 🖤

<p align="center">
  <img src="assets/pixelcat-preview.svg" width="480" alt="Pixel Cat moving preview">
</p>

## ✨ Features

- 🐾 **Desktop pet** — transparent, always on top, drag her anywhere with left click
- ⌨️ **Typing paws** — paws tap while you type, eyes follow your cursor
- 😴 **Naps** — falls asleep with floating `zzz` after 60 seconds idle
- 🍅 **Pomodoro timer** — 25 min focus / 5 min break, with a speech bubble
- 🧘 **Stretch reminders** — every 45 minutes
- 🎨 **Right-click menu** — pick a color, pattern (solid / tabby / tuxedo / spots),
  start/stop Pomodoro, stretch now, quit. Your color + pattern are saved.

Default look: black cat with mint spots on a black background. 🖤

> 🔒 This is Adam's private repo.

## 📦 Install on Ubuntu (easy way)

1. Download `pixelcat_1.0_amd64.deb` from the
   [Releases](../../releases) page (or the `dist/` folder in this repo).
2. Make sure internet is on — the first install downloads PyQt5.
3. Double-click the `.deb` and press **Install**, or in a terminal:

   ```bash
   sudo apt install ./pixelcat_1.0_amd64.deb
   ```

4. Open **Pixel Cat** from your apps menu. 🐱

To remove it: `sudo apt remove pixelcat`

### No-password install (tar.gz)

```bash
tar -xzf pixelcat-1.0.tar.gz
cd pixelcat-1.0
./install.sh
```

This installs to `~/.local` with app-menu + Desktop icons, no password needed.

## 🐍 Run from source

Requirements: Python 3 + PyQt5. `pynput` is optional — without it the cat
still runs (drag, menu, Pomodoro), she just won't react to typing/scrolling
or sleep on idle. X11 works best for the global key/mouse hooks.

```bash
sudo apt install python3-pyqt5 python3-pynput
python3 pixelcat.py
```

## 🖱️ Controls

| Action | What it does |
|---|---|
| Left-click + drag | Move the cat |
| Right-click | Color, pattern, Pomodoro, stretch, quit |

Settings are saved in `~/.config/pixelcat.json`.

## 📁 Repo layout

- `pixelcat.py` — the whole app, one file
- `install.sh` — no-password installer (`~/.local`)
- `packaging/` — `.desktop` entry, Debian control file, launcher
- `assets/` — icon + moving preview
- `dist/` — ready-to-install `.deb` / `.tar.gz` (also on Releases)

## 📄 License

MIT — see [LICENSE](LICENSE). Made by Adam. 🐱
