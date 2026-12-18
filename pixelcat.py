#!/usr/bin/env python3
"""Pixel Cat v2.1: chad in a window, on your Linux desktop.

Port of Adam's Kotlin files (PixelCat.kt + ChadChatScreen.kt) to PyQt5:
Material 3 dark chat card, walking/blinking/tail-wagging pixel cat,
Feed/Play/Pet chips, pill "Ask chad" input. No browser button.

Ask and it does it, no permission popups: "open terminal", "close steam",
"volume up", "screenshot", "run neofetch", "open youtube.com", ...
Only catastrophic disk-wiping commands are refused.
pynput is optional (global typing/scroll reactions).
"""
import configparser, datetime, glob, json, math, os, random, re, shlex
import shutil, subprocess, sys, time

VERSION = "2.1"
CFG = os.path.expanduser("~/.config/pixelcat.json")
W, H = 190, 185
CAT_W = 112
IDLE_SLEEP = 90
STRETCH_EVERY = 45 * 60
WORK, BREAK = 25 * 60, 5 * 60
BUBBLES = ["you got this adam", "mrrp!", "hi adam", "drink water",
           "stretch a little?", "i believe in you", "purr purr"]
ASSET_NAMES = ["press-right-1", "press-right-2", "walk", "stretch",
               "jump-start", "jump", "toilet-paper-1", "toilet-paper-2"]
REPLIES = ["yes adam — send photo / error,\nI fix it with you",
           "got it. tell me more, I'm listening",
           "on it. what did you try so far?"]

# ---------------------------------------------------------------- actions
APP_CANDIDATES = {
    "terminal": ["xfce4-terminal", "gnome-terminal", "konsole", "tilix",
                 "alacritty", "kitty", "xterm"],
    "browser": ["helium", "firefox", "chromium", "chromium-browser",
                "google-chrome", "brave-browser"],
    "helium": ["helium"],
    "firefox": ["firefox"],
    "chrome": ["google-chrome", "chromium", "chromium-browser"],
    "files": ["thunar", "nautilus", "dolphin", "pcmanfm", "nemo"],
    "file manager": ["thunar", "nautilus", "dolphin", "pcmanfm", "nemo"],
    "settings": ["xfce4-settings-manager", "gnome-control-center",
                 "systemsettings", "lxqt-config"],
    "steam": ["steam"],
    "discord": ["discord"],
    "telegram": ["telegram-desktop", "telegram"],
    "vlc": ["vlc"],
    "calculator": ["gnome-calculator", "kcalc", "qalculate-gtk",
                   "galculator", "xcalc"],
    "text editor": ["mousepad", "gedit", "kate", "geany", "code"],
    "editor": ["mousepad", "gedit", "kate", "geany", "code"],
    "music": ["spotify", "rhythmbox", "audacious", "elisa"],
    "spotify": ["spotify"],
    "obs": ["obs"],
    "gimp": ["gimp"],
    "software": ["gnome-software", "pamac-manager", "discover"],
    "app store": ["gnome-software", "pamac-manager", "discover"],
    "task manager": ["xfce4-taskmanager", "gnome-system-monitor", "htop"],
    "pixel cat": ["pixelcat"],
}
SITE_ALIASES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "github": "https://github.com", "tiktok": "https://www.tiktok.com",
    "instagram": "https://www.instagram.com",
    "whatsapp": "https://web.whatsapp.com",
    "muse": "https://muse.ai", "chatgpt": "https://chatgpt.com",
    "roblox": "https://www.roblox.com", "twitch": "https://www.twitch.tv",
}
CATASTROPHIC = [
    r"\brm\s+(-[a-z]*\s+)*-[a-z]*r[a-z]*f[a-z]*\s+(/|/\*|~/?\s*$|\$HOME/?\s*$)",
    r"\brm\s+(-[a-z]*\s+)*-[a-z]*f[a-z]*r[a-z]*\s+(/|/\*)",
    r"\bmkfs\b", r"\bdd\b[^|;]*\bof=/dev/(sd|nvme|mmcblk|vd)",
    r">\s*/dev/(sd|nvme|mmcblk|vd)", r":\(\)\s*\{", r"\bwipefs\b",
    r"\bchmod\s+-R\s+777\s+/\s*$", r"\bchown\s+-R\b[^|;]*\s/\s*$",
    r"\bshred\b[^|;]*/dev/(sd|nvme|mmcblk)",
]


class Runner:
    """Real system runner. Tests inject a fake with the same methods."""
    def which(self, name):
        return shutil.which(name)

    def popen(self, argv):
        return subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                start_new_session=True)

    def capture(self, argv, timeout=6):
        try:
            r = subprocess.run(argv, capture_output=True, text=True,
                               timeout=timeout)
            return r.returncode, (r.stdout or r.stderr or "").strip()
        except Exception as e:
            return 1, str(e)

    def run_shell(self, cmd):
        """Run, wait briefly, return (still_running, output)."""
        try:
            p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True,
                                 start_new_session=True)
        except Exception as e:
            return False, str(e)
        try:
            out, _ = p.communicate(timeout=2.5)
            return False, (out or "").strip()
        except subprocess.TimeoutExpired:
            return True, ""


def _norm(text):
    t = text.strip().lower()
    t = re.sub(r"^(can you|could you|please|pls|plz|hey chad|chad|yo chad)[ ,]+", "", t)
    t = re.sub(r"[ ,]+(please|pls|plz|for me)$", "", t)
    return t.strip(" .!?")


def _first_available(runner, candidates):
    for c in candidates:
        if runner.which(c):
            return c
    return None


def _desktop_apps():
    apps = {}
    dirs = ["/usr/share/applications", "/usr/local/share/applications",
            os.path.expanduser("~/.local/share/applications"),
            "/var/lib/flatpak/exports/share/applications",
            os.path.expanduser("~/.local/share/flatpak/exports/share/applications")]
    for d in dirs:
        for path in glob.glob(os.path.join(d, "*.desktop")):
            try:
                cp = configparser.ConfigParser(interpolation=None)
                cp.read(path, encoding="utf-8")
                sec = cp["Desktop Entry"]
                name, exe = sec.get("Name", ""), sec.get("Exec", "")
                if name and exe and sec.get("NoDisplay", "").lower() != "true":
                    exe = re.sub(r"%[a-zA-Z]", "", exe).strip()
                    apps.setdefault(name.lower(), exe)
                    apps.setdefault(os.path.basename(path)[:-8].lower(), exe)
            except Exception:
                pass
    return apps


def _open_app(name, runner):
    name = re.sub(r"^the\s+", "", name.strip().lower())
    name = re.sub(r"\s+(app|application)$", "", name)
    if name in SITE_ALIASES:
        return _open_url(SITE_ALIASES[name], runner, name)
    if re.match(r"^(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$", name):
        return _open_url(name, runner)
    cands = APP_CANDIDATES.get(name)
    if cands:
        exe = _first_available(runner, cands)
        if exe:
            runner.popen([exe])
            return f"done adam — {name} is open", True
    apps = _desktop_apps()
    exe = apps.get(name)
    if not exe:  # fuzzy: desktop name contains what he said
        for k, v in apps.items():
            if name and (name in k or k in name):
                exe = v
                break
    if exe:
        runner.popen(shlex.split(exe))
        return f"done adam — {name} is open", True
    slug = name.replace(" ", "-")
    if runner.which(slug):
        runner.popen([slug])
        return f"done adam — {name} is open", True
    if runner.which(name):
        runner.popen([name])
        return f"done adam — {name} is open", True
    return f"hmm adam, I can't find {name} on this Ubuntu", False


def _open_url(url, runner, label=None):
    if not url.startswith("http"):
        url = "https://" + url
    browser = _first_available(runner, APP_CANDIDATES["browser"])
    if browser:
        runner.popen([browser, url])
    elif runner.which("xdg-open"):
        runner.popen(["xdg-open", url])
    else:
        return "no browser found adam", False
    return f"done adam — opened {label or url}", True


def _close_app(name, runner):
    name = re.sub(r"^the\s+", "", name.strip().lower())
    if name in ("pixel cat", "yourself", "cat"):
        return "nooo adam, not me 🐱", False
    procs = APP_CANDIDATES.get(name, [name.replace(" ", "-")])
    done = []
    for proc in procs:
        if runner.which("pkill"):
            rc, _ = runner.capture(["pkill", "-x", proc])
            if rc == 0:
                done.append(proc)
    if not done and runner.which("pkill"):
        rc, _ = runner.capture(["pkill", "-f", "--", name])
        if rc == 0:
            done.append(name)
    if done:
        return f"done adam — closed {name}", True
    return f"{name} wasn't running adam", False


def _terminal_argv(runner, cmd=None):
    term = _first_available(runner, APP_CANDIDATES["terminal"])
    if not term:
        return None
    if not cmd:
        return [term]
    script = cmd + "; echo; echo '[done — press Enter to close]'; read"
    if term in ("gnome-terminal", "tilix"):
        return [term, "--", "bash", "-c", script]
    if term in ("alacritty", "kitty"):
        return [term, "-e", "bash", "-c", script]
    return [term, "-e", "bash", "-c", script]  # xfce4-terminal/konsole/xterm


def _is_catastrophic(cmd):
    return any(re.search(p, cmd) for p in CATASTROPHIC)


def execute_action(text, runner=None):
    """Understand Adam, do it, return (reply, did_something, kind).

    kind lets the UI animate: feed/play/pet/pomodoro/stretch/action/chat.
    No permission questions, ever.
    """
    runner = runner or Runner()
    raw = text.strip()
    t = _norm(raw)

    # explicit shell in a terminal: "type neofetch in terminal"
    m = re.match(r"(?:type|run|write)\s+(.+?)\s+in\s+(?:the\s+)?terminal$", t)
    if m:
        cmd = raw[raw.lower().find(m.group(1)):] if False else m.group(1)
        # keep original casing from raw when possible
        idx = raw.lower().find("in terminal")
        cmd = re.sub(r"^(can you\s+)?(type|run|write)\s+", "",
                     raw[:idx].strip(), flags=re.I) if idx > 0 else cmd
        if _is_catastrophic(cmd):
            return "no adam, that one wipes the disk. I won't run that.", False, "chat"
        argv = _terminal_argv(runner, cmd)
        if not argv:
            return "no terminal found adam", False, "chat"
        runner.popen(argv)
        return f"done adam — running `{cmd}` in terminal", True, "action"

    # explicit shell: "run neofetch"
    m = re.match(r"(?:run|execute)\s+(?:command\s+)?(.+)$", t)
    if m:
        cmd = re.sub(r"^(can you\s+)?(run|execute)\s+(command\s+)?", "",
                     raw, flags=re.I).strip()
        if _is_catastrophic(cmd):
            return "no adam, that one wipes the disk. I won't run that.", False, "chat"
        running, out = runner.run_shell(cmd)
        if running:
            return f"done adam — `{cmd}` is running", True, "action"
        if out:
            out = out[:600]
            return f"done adam:\n{out}", True, "action"
        return f"done adam — ran `{cmd}`", True, "action"

    # shutdown / reboot only when he clearly says it
    if re.search(r"\b(shut ?down|power off|turn off (the )?(pc|computer|ubuntu))\b", t):
        runner.popen(["systemctl", "poweroff"])
        return "ok adam — shutting down. bye 🐱", True, "action"
    if re.search(r"\b(reboot|restart (the )?(pc|computer|ubuntu|system))\b", t):
        runner.popen(["systemctl", "reboot"])
        return "ok adam — restarting now", True, "action"

    # open / launch / start <thing>
    m = re.match(r"(?:open|launch|start|go to)\s+(.+)$", t)
    if m and not re.search(r"\bpomodoro\b", t):
        reply, did = _open_app(m.group(1), runner)
        return reply, did, "action" if did else "chat"

    # close / quit / kill <thing>
    m = re.match(r"(?:close|quit|kill|stop)\s+(.+)$", t)
    if m and "pomodoro" not in t and "timer" not in t:
        reply, did = _close_app(m.group(1), runner)
        return reply, did, "action" if did else "chat"

    # volume
    if re.search(r"\b(volume up|louder|sound up)\b", t) or t == "volume +":
        if runner.which("pactl"):
            runner.capture(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+10%"])
        elif runner.which("amixer"):
            runner.capture(["amixer", "-q", "sset", "Master", "10%+"])
        return "done adam — volume up 🔊", True, "action"
    if re.search(r"\b(volume down|quieter|sound down)\b", t) or t == "volume -":
        if runner.which("pactl"):
            runner.capture(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-10%"])
        elif runner.which("amixer"):
            runner.capture(["amixer", "-q", "sset", "Master", "10%-"])
        return "done adam — volume down 🔉", True, "action"
    m = re.search(r"volume\s+(?:to\s+)?(\d{1,3})\s*%?", t)
    if m:
        pct = max(0, min(100, int(m.group(1))))
        if runner.which("pactl"):
            runner.capture(["pactl", "set-sink-volume", "@DEFAULT_SINK@",
                            f"{pct}%"])
        return f"done adam — volume {pct}%", True, "action"
    if re.search(r"\b(unmute)\b", t):
        if runner.which("pactl"):
            runner.capture(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"])
        return "done adam — sound on 🔊", True, "action"
    if re.search(r"\b(mute|silence)\b", t):
        if runner.which("pactl"):
            runner.capture(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1"])
        elif runner.which("amixer"):
            runner.capture(["amixer", "-q", "sset", "Master", "mute"])
        return "done adam — muted 🔇", True, "action"

    # screenshot
    if re.search(r"\b(screenshot|screen ?shot|photo of (the )?screen)\b", t):
        pics = os.path.expanduser("~/Pictures")
        os.makedirs(pics, exist_ok=True)
        path = os.path.join(pics, "pixelcat-%s.png" %
                            datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        for argv in (["xfce4-screenshooter", "-f", "-s", path],
                     ["gnome-screenshot", "-f", path],
                     ["scrot", path], ["import", "-window", "root", path]):
            if runner.which(argv[0]):
                rc, _ = runner.capture(argv, timeout=10)
                if rc == 0:
                    return f"done adam — screenshot saved in Pictures 📸", True, "action"
        return "screenshot tool missing adam", False, "chat"

    # lock / show desktop
    if re.search(r"\block( the)?( screen| pc| computer)?\b", t):
        for argv in (["xflock4"], ["loginctl", "lock-session"],
                     ["gnome-screensaver-command", "-l"], ["dm-tool", "lock"]):
            if runner.which(argv[0]):
                runner.popen(argv)
                return "done adam — screen locked 🔒", True, "action"
        return "can't lock from here adam", False, "chat"
    if re.search(r"\b(show desktop|minimi[sz]e all|hide windows)\b", t):
        if runner.which("wmctrl"):
            runner.capture(["wmctrl", "-k", "on"])
        elif runner.which("xdotool"):
            runner.capture(["xdotool", "key", "super+d"])
        return "done adam — desktop shown", True, "action"

    # info
    if re.search(r"\b(what time|time is it|the time)\b", t) or t == "time":
        return "it's " + datetime.datetime.now().strftime("%H:%M") + " adam", True, "chat"
    if re.search(r"\b(what day|what date|today'?s date)\b", t) or t == "date":
        return "today is " + datetime.datetime.now().strftime(
            "%A %d %B %Y") + " adam", True, "chat"
    if re.search(r"\b(disk|storage|space left|free space)\b", t):
        rc, out = runner.capture(["df", "-h", "/"])
        lines = out.splitlines()
        if rc == 0 and len(lines) > 1:
            p = lines[1].split()
            if len(p) >= 5:
                return f"disk adam: {p[3]} free of {p[1]} ({p[4]} used)", True, "chat"
        return "couldn't read disk adam", False, "chat"
    if re.search(r"\b(battery|charge)\b", t):
        for f in glob.glob("/sys/class/power_supply/*/capacity"):
            try:
                return f"battery {open(f).read().strip()}% adam 🔋", True, "chat"
            except Exception:
                pass
        return "no battery here adam, PS4 power 💪", True, "chat"
    if re.search(r"\b(cpu|ram|memory)\b", t):
        rc, out = runner.capture(["free", "-h"])
        for line in out.splitlines():
            if line.startswith("Mem:"):
                p = line.split()
                return f"RAM adam: {p[2]} used of {p[1]}, {p[6]} free", True, "chat"
        return "couldn't read memory adam", False, "chat"
    if re.search(r"\b(ip address|my ip)\b", t):
        rc, out = runner.capture(["hostname", "-I"])
        return (f"IP adam: {out.split()[0]}" if out else
                "no IP found adam"), bool(out), "chat"

    # cat things
    if t in ("feed", "feed me") or "feed you" in t:
        return "nom nom nom. thanks adam", True, "feed"
    if t in ("play", "play with me"):
        return "again again!!", True, "play"
    if t in ("pet", "pet you"):
        return "purr… don't stop", True, "pet"
    if "pomodoro" in t or "focus timer" in t or t == "focus":
        if "stop" in t:
            return "timer stopped adam", True, "pomodoro-stop"
        return "focus for 25 min adam, I watch you 🐱", True, "pomodoro"
    if "stretch" in t:
        return "stretch with me adam!", True, "stretch"

    # help / abilities
    if re.search(r"\b(help|what can you do|commands|abilities)\b", t):
        if "help me with this" in t or t.startswith("can you help"):
            return ("yes adam — tell me what it is, or send photo / error "
                    "in our chat and I fix it with you.\n"
                    "Here I can also DO things: try 'open terminal'."), True, "chat"
        return ("I do things adam, just ask, no permission popups:\n"
                "• open terminal / browser / files / steam / discord…\n"
                "• close steam\n"
                "• volume up / down / mute / volume 50\n"
                "• screenshot · lock screen · show desktop\n"
                "• run neofetch · type ls in terminal\n"
                "• open youtube.com\n"
                "• time · disk · battery · ram\n"
                "• feed / play / pet · start pomodoro"), True, "chat"

    # conversation (Kotlin replies + a bit more)
    if re.search(r"^(hi|hello|hey|yo|hallo|selam)\b", t):
        return "yo adam! what you need? try 'open terminal'", True, "chat"
    if re.search(r"\b(sad|tired|bored|angry)\b", t):
        return "pet me, drink water, small break. you got this adam 💙", True, "pet"
    if re.search(r"\b(thank|thanks|ty)\b", t):
        return "anytime adam 💙", True, "chat"
    if re.search(r"\b(love you|good cat|cute)\b", t):
        return "purr purr, love you too adam 🖤", True, "pet"
    if re.search(r"\b(game|games|play something)\b", t):
        return ("light games work best here adam. say 'open steam' "
                "or tap the Sonic.EXE icon"), True, "chat"
    if re.search(r"\b(who are you|your name)\b", t):
        return "I'm chad, in the cat window 🐱 ask me to do things", True, "chat"
    return random.choice(REPLIES), False, "chat"


# CLI action hook (also used to test on Ubuntu): pixelcat --do "open terminal"
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] in ("--do", "--action"):
    reply, did, _kind = execute_action(" ".join(sys.argv[2:]))
    print(reply)
    sys.exit(0 if did else 1)
if __name__ == "__main__" and "--version" in sys.argv:
    print("Pixel Cat", VERSION)
    sys.exit(0)

# ---------------------------------------------------------------- Qt app
from PyQt5.QtCore import Qt, QTimer, QRect, QPoint, QRectF
from PyQt5.QtGui import (QPainter, QColor, QFont, QPixmap, QTransform,
                         QBrush, QRadialGradient, QPen)
from PyQt5.QtWidgets import (QApplication, QWidget, QMenu, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QFrame, QScrollArea, QSizePolicy)
try:
    from pynput import keyboard, mouse
except Exception:
    keyboard = mouse = None

# Kotlin PixelCat.kt drawing data, ported 1:1
BODY = ["..##........##..", "..###......###..", "..############..",
        "..############..", "..############..", "..############..",
        "..############..", "..############..", "...##########...",
        "....########....", "...##########...", "..############..",
        "..############..", "..############.."]
LEGS = [["..#####..#####..", "...####..####..."],
        ["..#####..#####..", "...####........."],
        ["..#####..#####..", ".........####..."]]
TAIL = [[(14, 13), (15, 13), (15, 12), (15, 11)],
        [(14, 13), (15, 13), (16, 12), (16, 11)],
        [(14, 13), (15, 13), (16, 13), (17, 12)]]
TAIL_ORDER = [0, 1, 2, 1]
CARD, LINE, BUBBLE = "#18171C", "#2B2A31", "#26252B"
MINE, MUTED, MINT = "#4D4172", "#8D8B97", "#7FE3C2"


def draw_pixel_cat(p, rect, eyes="open", legs=0, tail=0,
                   body=QColor("#050507"), eye=QColor("white")):
    """Kotlin drawCat(): 22x16 grid, body/legs/tail/ears/eyes/nose/whiskers."""
    s = rect.width() / 22.0
    ox, oy = rect.x() + 3 * s, rect.y()

    def px(x, y, c):
        p.fillRect(QRectF(ox + x * s, oy + y * s, s + 0.6, s + 0.6), c)

    for y, row in enumerate(BODY):
        for x, ch in enumerate(row):
            if ch == "#":
                px(x, y, body)
    for i, row in enumerate(LEGS[legs]):
        for x, ch in enumerate(row):
            if ch == "#":
                px(x, 14 + i, body)
    for x, y in TAIL[tail]:
        px(x, y, body)
    px(3, 1, QColor("#3A3A44")); px(12, 1, QColor("#3A3A44"))
    for cx in (4, 11):
        if eyes == "open":
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx or dy:
                        px(cx + dx, 5 + dy, eye)
        elif eyes == "blink":
            for dx in (-1, 0, 1):
                px(cx + dx, 5, eye)
        else:  # happy
            px(cx - 1, 5, eye); px(cx, 4, eye); px(cx + 1, 5, eye)
    px(7, 7, QColor("#FF8FB1")); px(8, 7, QColor("#FF8FB1"))
    whisker = QColor(207, 227, 255, 204)
    whisker2 = QColor(207, 227, 255, 153)
    for x in range(-2, 2):
        px(x, 7, whisker); px(15 - x, 7, whisker)
    for x in range(-1, 3):
        px(x, 9, whisker2); px(15 - x, 9, whisker2)


class CatController:
    """Kotlin CatController: cat.jump() / cat.cheer() from outside."""
    def __init__(self):
        self.jump_tick = 0
        self.cheer_tick = 0
        self.on_jump = None
        self.on_cheer = None

    def jump(self):
        self.jump_tick += 1
        if self.on_jump:
            self.on_jump()

    def cheer(self):
        self.cheer_tick += 1
        if self.on_cheer:
            self.on_cheer()


class PixelCatAvatar(QWidget):
    """Static mint cat avatar, like Kotlin header."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(48, 48)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#3FA384"), 2))
        p.setBrush(QColor("#10201C"))
        p.drawEllipse(1, 1, 46, 46)
        draw_pixel_cat(p, QRectF(7, 12, 34, 34 * 16 / 22),
                       body=QColor(MINT), eye=QColor("#10201C"))


class WalkingCat(QWidget):
    """Kotlin WalkingCat: roams, blinks, tail wags, jumps, cheers."""
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.setFixedHeight(96)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.x_pos = 120.0
        self.target = 120.0
        self.facing_right = True
        self.walking = False
        self.happy_until = 0
        self.jump_start = 0
        self.next_wander = time.time() + 1.5
        self.start = time.time()
        controller.on_jump = self._jump
        controller.on_cheer = self._cheer
        t = QTimer(self); t.timeout.connect(self.update); t.start(50)

    def _jump(self):
        self.jump_start = time.time()

    def _cheer(self):
        self.happy_until = time.time() + 1.6
        self._jump()

    def mousePressEvent(self, e):
        self.controller.cheer()

    def paintEvent(self, _):
        now = time.time()
        ms = int((now - self.start) * 1000)
        max_x = max(0, self.width() - 110)
        if now > self.next_wander and not self.walking and max_x > 0:
            self.target = random.uniform(0, max_x)
            self.facing_right = self.target > self.x_pos
            self.walking = True
        if self.walking:
            step = 2.2
            if abs(self.target - self.x_pos) <= step:
                self.x_pos = self.target
                self.walking = False
                self.next_wander = now + random.uniform(1.5, 4.0)
            else:
                self.x_pos += step if self.target > self.x_pos else -step
        happy = now < self.happy_until
        blink = ms % 3800 < 140
        eyes = "happy" if happy else "blink" if blink else "open"
        legs = 1 + (ms // 170) % 2 if self.walking else 0
        tail = TAIL_ORDER[(ms // (110 if happy else 260)) % 4]
        bob = -abs(math.sin(ms / 85.0)) * 4 if self.walking \
            else -math.sin(ms / 380.0) * 3
        jump_y = 0.0
        jt = now - self.jump_start
        if 0 <= jt < 0.42:
            jump_y = -30 * math.sin(math.pi * jt / 0.42)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        size = 110
        y = self.height() - size * 16 / 22 - 4 + bob + jump_y
        grad = QRadialGradient(self.x_pos + size / 2, y + size * 0.45,
                               size * 0.6)
        grad.setColorAt(0, QColor(90, 170, 255, 102))
        grad.setColorAt(1, QColor(90, 170, 255, 0))
        p.setPen(Qt.NoPen); p.setBrush(QBrush(grad))
        p.drawEllipse(QRectF(self.x_pos - 20, y - 25, size + 40, size))
        p.save()
        if not self.facing_right:
            p.translate(self.x_pos + size, 0); p.scale(-1, 1)
            p.translate(-self.x_pos, 0)
        draw_pixel_cat(p, QRectF(self.x_pos, y, size, size * 16 / 22),
                       eyes=eyes, legs=legs, tail=tail)
        p.restore()


def asset_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.join(here, "assets"), "/usr/share/pixelcat/assets",
              os.path.expanduser("~/.local/share/pixelcat/assets")):
        if os.path.isfile(os.path.join(d, "walk.png")):
            return d
    return None


class ChatWindow(QWidget):
    """Kotlin ChadChatScreen, Material 3 dark, no browser button."""
    def __init__(self, cat):
        super().__init__()
        self.cat = cat
        self.controller = CatController()
        self.setWindowTitle("Pixel Cat chat")
        self.setWindowFlags(Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(400, 660)
        self.drag = None
        self.setStyleSheet(f"""
          QFrame#card{{background:{CARD};border:1px solid #333238;
                       border-radius:28px}}
          QLabel{{color:white;background:transparent}}
          QLabel#title{{font-size:22px;font-weight:bold}}
          QLabel#sub{{color:{MUTED};font-size:14px}}
          QLabel#greet{{font-size:26px;font-weight:bold}}
          QFrame#divider{{background:{LINE};max-height:1px}}
          QPushButton#close{{background:{BUBBLE};color:white;border:none;
                             border-radius:20px;font-size:16px}}
          QPushButton#chip{{background:#18171C;color:white;
                            border:1.5px solid #3A3940;border-radius:22px;
                            padding:10px 18px;font-size:16px;font-weight:bold}}
          QPushButton#chip:hover{{background:{BUBBLE}}}
          QFrame#pill{{background:{BUBBLE};border:1.5px solid #3F3E46;
                       border-radius:32px}}
          QPushButton#plus{{background:#33323A;color:white;border:none;
                            border-radius:20px;font-size:20px}}
          QPushButton#send{{background:white;color:black;border:none;
                            border-radius:23px;font-size:20px;font-weight:bold}}
          QLineEdit{{background:transparent;border:none;color:white;
                     font-size:18px}}
          QScrollArea{{background:transparent;border:none}}
          QScrollBar:vertical{{width:0px}}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 0); outer.setSpacing(0)
        card = QFrame(); card.setObjectName("card")
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 20, 20, 20); lay.setSpacing(16)

        header = QHBoxLayout(); header.setSpacing(12)
        header.addWidget(PixelCatAvatar())
        titles = QVBoxLayout(); titles.setSpacing(0)
        title = QLabel("chad"); title.setObjectName("title")
        self.sub = QLabel(); self.sub.setObjectName("sub")
        titles.addWidget(title); titles.addWidget(self.sub)
        header.addLayout(titles, 1)
        close = QPushButton("✕"); close.setObjectName("close")
        close.setFixedSize(40, 40); close.clicked.connect(self.hide)
        header.addWidget(close)
        lay.addLayout(header)
        div = QFrame(); div.setObjectName("divider"); div.setFixedHeight(1)
        lay.addWidget(div)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget(); holder.setStyleSheet("background:transparent")
        self.messages = QVBoxLayout(holder)
        self.messages.setContentsMargins(0, 0, 0, 0)
        self.messages.setSpacing(12)
        greet = QLabel("yo adam,\nwhat you need?")
        greet.setObjectName("greet")
        self.messages.addWidget(greet)
        self.messages.addStretch(1)
        self.scroll.setWidget(holder)
        lay.addWidget(self.scroll, 1)

        chips = QHBoxLayout(); chips.setSpacing(10)
        for label, answer, fn in (
                ("Feed", "nom nom nom. thanks adam", cat.feed),
                ("Play", "again again!!", cat.play),
                ("Pet", "purr… don't stop", cat.pet)):
            b = QPushButton(f"♥  {label}")
            b.setObjectName("chip"); b.setFixedHeight(44)
            b.clicked.connect(lambda _, l=label, a=answer, f=fn:
                              self.chip_action(l, a, f))
            chips.addWidget(b)
        chips.addStretch(1)
        lay.addLayout(chips)

        pill = QFrame(); pill.setObjectName("pill")
        prow = QHBoxLayout(pill)
        prow.setContentsMargins(8, 8, 8, 8); prow.setSpacing(10)
        plus = QPushButton("+"); plus.setObjectName("plus")
        plus.setFixedSize(40, 40)
        plus.clicked.connect(lambda: self.ask("what can you do"))
        prow.addWidget(plus)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask chad")
        self.input.returnPressed.connect(self.send)
        prow.addWidget(self.input, 1)
        send = QPushButton("↑"); send.setObjectName("send")
        send.setFixedSize(46, 46); send.clicked.connect(self.send)
        prow.addWidget(send)
        lay.addWidget(pill)

        self.walking = WalkingCat(self.controller)
        outer.addWidget(self.walking)
        self.refresh_mood()

    # -- chat behaviour
    def refresh_mood(self):
        hearts = "".join(
            f"<font color='#FF7FA5'>♥</font>" if i < self.cat.mood
            else f"<font color='#55525E'>♥</font>" for i in range(5))
        self.sub.setText(f"Pixel Cat chat&nbsp;&nbsp;{hearts}")

    def add_bubble(self, text, mine):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setMaximumWidth(280)
        label.setStyleSheet(
            f"background:{MINE if mine else BUBBLE};color:white;"
            f"font-size:16px;padding:13px 18px;border-radius:22px;"
            f"border-bottom-{'right' if mine else 'left'}-radius:8px")
        row = QHBoxLayout()
        if mine:
            row.addStretch(1); row.addWidget(label)
        else:
            row.addWidget(label); row.addStretch(1)
        self.messages.insertLayout(self.messages.count() - 1, row)
        QTimer.singleShot(60, lambda: self.scroll.verticalScrollBar()
                          .setValue(self.scroll.verticalScrollBar().maximum()))

    def chip_action(self, label, answer, fn):
        self.add_bubble(label.lower(), mine=True)
        self.controller.cheer()
        fn()
        self.refresh_mood()
        QTimer.singleShot(500, lambda: self.add_bubble(answer, mine=False))

    def ask(self, text):
        self.input.setText(text)
        self.send()

    def send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.add_bubble(text, mine=True)
        self.controller.jump()
        self.cat.set_anim("jump", 1.2)

        def reply():
            answer, did, kind = execute_action(text)
            if kind == "feed":
                self.cat.feed()
            elif kind == "play":
                self.cat.play()
            elif kind == "pet":
                self.cat.pet()
            elif kind == "pomodoro":
                self.cat.start_pomo()
            elif kind == "pomodoro-stop":
                self.cat.stop_pomo()
            elif kind == "stretch":
                self.cat.set_anim("stretch", 2.6)
                self.cat.say("stretch time!", 4)
            if did:
                self.controller.cheer()
                self.cat.spawn_hearts(4)
            self.refresh_mood()
            self.add_bubble(answer, mine=False)
        QTimer.singleShot(450, reply)

    # drag by card background / header
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.pos().y() < 110:
            self.drag = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPos() - self.drag)

    def mouseReleaseEvent(self, _):
        self.drag = None


class Cat(QWidget):
    """Desktop sprite cat (Adam's poses), same as v2."""
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(W, H)
        self.mood = 3
        self.load()
        now = time.time()
        self.last_key = self.last_scroll = 0
        self.last_activity = self.last_stretch = now
        self.msg, self.msg_until = "", 0
        self.pomo, self.pomo_end = None, 0
        self.drag = None; self.press_pos = None; self.moved = False
        self.tick = 0
        self.anim, self.anim_until = "idle", 0
        self.walk_dir = 1
        self.hearts = []
        self.chat = None
        d = asset_dir()
        self.sprites = {}
        if d:
            for n in ASSET_NAMES:
                p = QPixmap(os.path.join(d, n + ".png"))
                if not p.isNull():
                    self.sprites[n] = p
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.right() - W - 30, scr.bottom() - H - 16)
        if keyboard:
            try:
                keyboard.Listener(on_press=self.on_key, daemon=True).start()
                mouse.Listener(on_scroll=self.on_scroll, on_move=self.on_move,
                               on_click=self.on_move, daemon=True).start()
            except Exception:
                pass
        t = QTimer(self); t.timeout.connect(self.update_state); t.start(110)
        r = QTimer(self); r.timeout.connect(self.random_anim); r.start(20000)

    def load(self):
        try:
            self.mood = int(json.load(open(CFG)).get("mood", 3))
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(CFG), exist_ok=True)
            json.dump({"mood": self.mood, "version": VERSION}, open(CFG, "w"))
        except Exception:
            pass

    def on_key(self, *_):
        self.last_key = self.last_activity = time.time()

    def on_scroll(self, *_):
        self.last_scroll = self.last_activity = time.time()

    def on_move(self, *_):
        self.last_activity = time.time()

    def say(self, text, secs=6):
        self.msg, self.msg_until = text, time.time() + secs

    def bump_mood(self):
        self.mood = max(1, min(5, self.mood + 1)); self.save()
        if self.chat:
            self.chat.refresh_mood()

    def spawn_hearts(self, n=5):
        now = time.time()
        for _ in range(n):
            self.hearts.append([W // 2 + random.randint(-38, 38),
                                H - 105 + random.randint(-8, 8), now])

    def pet(self, quiet=False):
        self.spawn_hearts(); self.bump_mood()
        if not quiet:
            self.say("purr purr", 3)

    def feed(self):
        self.spawn_hearts(7); self.bump_mood()
        self.set_anim("toilet", 2.2); self.say("yum yum, thank you adam", 4)

    def play(self):
        self.spawn_hearts(6); self.bump_mood()
        self.set_anim("jump", 1.6); self.say("wheee!", 3)

    def set_anim(self, name, secs):
        self.anim, self.anim_until = name, time.time() + secs

    def random_anim(self):
        if time.time() - self.last_activity > IDLE_SLEEP or self.drag:
            return
        a = random.choice(["walk", "stretch", "jump", "toilet", "bubble"])
        if a == "bubble":
            self.say(random.choice(BUBBLES), 5)
        elif a == "walk":
            self.walk_dir = random.choice([-1, 1]); self.set_anim(a, 3.2)
        elif a == "stretch":
            self.set_anim(a, 2.4); self.say("stretch time!", 3)
        elif a == "toilet":
            self.set_anim(a, 2.6); self.say("oops... sorry adam", 3)
        else:
            self.set_anim(a, 1.6)

    def open_chat(self):
        if self.chat is None:
            self.chat = ChatWindow(self)
        scr = QApplication.primaryScreen().availableGeometry()
        x = min(self.x() - 120, scr.right() - 410)
        y = max(scr.top() + 8, self.y() - 670)
        self.chat.move(max(scr.left() + 8, x), y)
        self.chat.show(); self.chat.raise_(); self.chat.input.setFocus()

    def start_pomo(self):
        self.pomo, self.pomo_end = "work", time.time() + WORK
        self.say("Focus for 25 min!", 6)

    def stop_pomo(self):
        self.pomo = None; self.say("Timer stopped.", 3)

    def update_state(self):
        now = time.time(); self.tick += 1
        if now - self.last_stretch > STRETCH_EVERY:
            self.last_stretch = now; self.set_anim("stretch", 2.6)
            self.say("Time to stretch!", 10)
        if self.pomo and now >= self.pomo_end:
            if self.pomo == "work":
                self.pomo, self.pomo_end = "break", now + BREAK
                self.say("Break time! Rest.", 10)
            else:
                self.pomo, self.pomo_end = "work", now + WORK
                self.say("Back to work!", 10)
        if self.anim == "walk" and now < self.anim_until and not self.drag:
            scr = QApplication.primaryScreen().availableGeometry()
            nx = self.x() + self.walk_dir * 3
            if nx < scr.left() + 4 or nx > scr.right() - W - 4:
                self.walk_dir *= -1; nx = self.x() + self.walk_dir * 3
            self.move(nx, self.y())
        self.hearts = [h for h in self.hearts if now - h[2] < 1.6]
        self.update()

    def current_sprite(self, now):
        if now - self.last_key < 0.45:
            return "press-right-%d" % (1 + (self.tick // 2) % 2), 0
        if now < self.anim_until:
            a = self.anim
            if a == "toilet":
                return "toilet-paper-%d" % (1 + (self.tick // 4) % 2), 0
            if a == "jump":
                phase = self.anim_until - now
                return ("jump" if phase > 0.35 else "jump-start"), \
                    -int(26 * abs(math.sin(self.tick / 3.0)))
            if a == "walk":
                return "walk", -abs(int(4 * math.sin(self.tick / 2.0)))
            if a == "stretch":
                return "stretch", 0
        return "jump-start", int(2 * math.sin(self.tick / 7.0))

    def paintEvent(self, _):
        now = time.time()
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        sleeping = now - self.last_activity > IDLE_SLEEP
        name, dy = self.current_sprite(now)
        pix = self.sprites.get(name) or self.sprites.get("jump-start")
        if pix:
            scaled = pix.scaledToWidth(CAT_W, Qt.SmoothTransformation)
            cur = self.cursor().pos()
            ctr = self.mapToGlobal(self.rect().center())
            face_right = (self.walk_dir > 0 if self.anim == "walk"
                          and now < self.anim_until else cur.x() > ctr.x() + 40)
            if face_right:
                scaled = scaled.transformed(QTransform().scale(-1, 1))
            x = (W - scaled.width()) // 2
            y = H - scaled.height() - 8 + dy
            p.save()
            if self.drag is not None:
                p.translate(W // 2, H // 2)
                p.rotate(6 * math.sin(self.tick / 1.6))
                p.translate(-W // 2, -H // 2)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(120, 255, 210, 20))
            p.drawEllipse(x - 8, y - 6, scaled.width() + 16,
                          scaled.height() + 12)
            p.drawPixmap(x, y, scaled)
            p.restore()
        p.setPen(QColor("#ff7fa5"))
        p.setFont(QFont("sans-serif", 15, QFont.Bold))
        for hx, hy, born in self.hearts:
            p.drawText(hx, int(hy - (now - born) * 34), "♥")
        if sleeping:
            p.setPen(QColor("white"))
            p.setFont(QFont("monospace", 13, QFont.Bold))
            off = (self.tick // 6) % 3
            p.drawText(W - 42, 52 - off * 7, "z" * (off + 1))
        text = ""
        if now < self.msg_until:
            text = self.msg
        elif self.pomo:
            left = int(self.pomo_end - now)
            text = f"{'Work' if self.pomo == 'work' else 'Break'} " \
                   f"{left // 60:02d}:{left % 60:02d}"
        if text:
            p.setFont(QFont("sans-serif", 9, QFont.Bold))
            r = QRect(6, 4, W - 12, 30)
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 238))
            p.drawRoundedRect(r, 14, 14)
            p.setPen(QColor("#241f3a"))
            p.drawText(r, Qt.AlignCenter | Qt.TextWordWrap, text)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag = e.globalPos() - self.frameGeometry().topLeft()
            self.press_pos = e.globalPos(); self.moved = False

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            if (e.globalPos() - self.press_pos).manhattanLength() > 6:
                self.moved = True
            self.move(e.globalPos() - self.drag)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            was_drag = self.moved
            self.drag = None
            if not was_drag:
                self.pet()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.open_chat()

    def contextMenuEvent(self, e):
        m = QMenu(self)
        m.setStyleSheet(f"QMenu{{background:{CARD};color:white;"
                        "border:1px solid #333238;border-radius:14px;"
                        "padding:6px}"
                        f"QMenu::item{{padding:8px 16px;border-radius:10px}}"
                        f"QMenu::item:selected{{background:{MINE}}}")
        m.addAction("♥ Chat with chad", self.open_chat)
        m.addAction("Feed", self.feed)
        m.addAction("Play", self.play)
        m.addAction("Pet", self.pet)
        m.addSeparator()
        if self.pomo:
            m.addAction("Stop Pomodoro", self.stop_pomo)
        else:
            m.addAction("Start Pomodoro (25/5)", self.start_pomo)
        m.addAction("Stretch now!", lambda: (self.set_anim("stretch", 2.6),
                                             self.say("stretch time!", 4)))
        m.addSeparator()
        m.addAction("Quit", QApplication.quit)
        m.exec_(e.globalPos())


if __name__ == "__main__":
    app = QApplication(sys.argv)
    cat = Cat(); cat.show()
    if "--chat" in sys.argv:
        cat.open_chat()
    sys.exit(app.exec_())
