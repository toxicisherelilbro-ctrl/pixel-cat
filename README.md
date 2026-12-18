# Pixel Cat v2.5 🖤🐱

Small black pixel cat desktop pet for Linux. The chat window is **chad in a
window, not the browser**: ask and it does it, no permission popups.
One cat only (smaller, ~112px), transparent background (no glow circle).

**v2.5:** native local brain in the app (no browser/webview):
smarter conversation + action understanding, fuzzy typo verbs,
context follow-ups ("close it", "what about steam", "do it again"),
remembered notes on this machine, optional Ollama hook if a model
is already installed (never downloads one). Honest label: local cat
brain, not full Muse memory. Typo-tolerant terminal commands
(`can you typen in terminal ls`, `typen ls`, `write ls in the
terminal`). Pirate-streaming tools (moviebox / ani-cli) are refused
with a legal alternative (Crunchyroll / YouTube / Spacetoon).

Material 3 dark chat ported from Adam's Kotlin files
(`PixelCat.kt` + `ChadChatScreen.kt`, in the GitHub repo).

## Install (Ubuntu)
1. Double-click `pixelcat_2.5_amd64.deb` → Install
   (or in Downloads: `sudo apt install ./pixelcat_2.5_amd64.deb`)
2. Open **Pixel Cat** from the app menu.

Backup: extract `pixelcat-2.5.tar.gz`, run `./install.sh` (no password).

## Use
- Click cat = pet (hearts, purr) · Double-click = chat · Drag = move
- Right-click = Chat with chad, Feed / Play / Pet, Pomodoro 25/5, Stretch, Quit
- She types when you type, walks/stretches/jumps by herself, naps when idle.

## Ask chad, he does it (not just examples)
Type in the chat, no permission questions:
- `can you install discord and launch it` · `uninstall vlc`
- `update discord` · `update everything` · `did you install it`
- `open terminal / browser / files / steam` · `close steam` · `restart steam`
- `download <link>` · `git clone owner/repo` · `pip install requests`
- `create folder games in Downloads` · `create note todo saying buy milk`
- `move ~/file.txt to Downloads` · `rename a.txt to b.txt` · `zip ~/folder`
- `search cute cats` · `open youtube.com` · `play calm down rema`
- `volume up` · `brightness down` · `wifi off` · `bluetooth on`
- `set wallpaper ~/Pictures/w.jpg` · `screenshot` · `lock screen`
- `kill steam` · `clean trash` · `run neofetch` · `type ls in terminal`
- `time` · `disk` · `ram` · `cpu` · `temp` · `battery`
- `tell me whats 1+1` · `12*7` · `what can you do` for the full list

Installs show progress in chat and don't freeze the window.
Only disk-wiping commands (like `rm -rf /`) are refused.
Shutdown/reboot only when you clearly say it.

Remove: `sudo apt remove pixelcat`
