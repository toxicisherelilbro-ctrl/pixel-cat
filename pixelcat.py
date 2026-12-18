#!/usr/bin/env python3
"""Pixel Cat v2.5: chad in a window, on your Linux desktop.

Port of Adam's Kotlin files (PixelCat.kt + ChadChatScreen.kt) to PyQt5:
Material 3 dark chat card (one cat only: desktop sprite + header avatar),
Feed/Play/Pet chips, pill "Ask chad" input. Native local brain:
context, follow-ups, fuzzy verbs, remembered notes, optional Ollama
hook if already installed. No browser/webview.

Ask and it does it, no permission popups. Not just examples: install /
uninstall / update apps, open / close / restart, download files, create
folders/files/notes, rename/move/copy, search the web, play music,
wallpaper, brightness, wifi/bluetooth, kill processes, system info,
clean trash, zip/unzip, git clone, pip/apt install, run commands...
Only catastrophic disk-wiping commands are refused.
pynput is optional (global typing/scroll reactions).
"""
import configparser, datetime, glob, json, math, os, random, re, shlex
import shutil, subprocess, sys, time
import threading
import urllib.parse

VERSION = "2.5"
CFG = os.path.expanduser("~/.config/pixelcat.json")
W, H = 176, 168
CAT_W = 112  # smaller desktop cat (Adam v2.5)
IDLE_SLEEP = 90
STRETCH_EVERY = 45 * 60
WORK, BREAK = 25 * 60, 5 * 60
BUBBLES = ["you got this adam", "mrrp!", "hi adam", "drink water",
           "stretch a little?", "i believe in you", "purr purr"]
ASSET_NAMES = ["press-right-1", "press-right-2", "walk", "stretch",
               "jump-start", "jump", "toilet-paper-1", "toilet-paper-2"]
JOKES = ["why did the cat sit on the computer? to keep an eye on the mouse 🐱",
         "what do cats eat for breakfast? mice krispies 😭",
         "why was the cat so good at games? she had 9 lives",
         "what's a cat's favourite colour? purr-ple 🖤"]
FACTS = ["cats sleep about 70% of their lives adam. professional nappers 🐱",
         "a cat's nose print is unique, like your fingerprint",
         "cats can jump about 6 times their own length",
         "the first cat in space was Félicette, in 1963 🚀"]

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
    "chatgpt": "https://chatgpt.com",
    "roblox": "https://www.roblox.com", "twitch": "https://www.twitch.tv",
    "crunchyroll": "https://www.crunchyroll.com",
    "spacetoon": "https://www.spacetoon.com",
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

    def run(self, argv, timeout=900):
        """Run a long command (install/download), return (rc, output tail)."""
        env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
        try:
            r = subprocess.run(argv, capture_output=True, text=True,
                               timeout=timeout, env=env)
            out = ((r.stdout or "") + (r.stderr or "")).strip()
            return r.returncode, out[-1500:]
        except subprocess.TimeoutExpired:
            return 124, "timed out"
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


KNOWN_VERBS = ("open", "close", "launch", "start", "stop", "kill",
               "quit", "install", "uninstall", "remove", "update",
               "upgrade", "download", "search", "play", "pause",
               "type", "write", "run", "execute", "enter", "create",
               "make", "delete", "rename", "move", "copy", "zip",
               "unzip", "feed", "pet", "stretch", "screenshot",
               "lock", "mute", "unmute", "restart", "show", "give")


def _fuzzy_verb(word):
    """Typo'd verb -> real verb: opn/clsoe/instal/paly/typen..."""
    w = word.lower()
    if w in KNOWN_VERBS or len(w) < 3:
        return w
    best = []
    for v in KNOWN_VERBS:
        if w[0] != v[0]:
            continue
        if sorted(w) == sorted(v):
            best.append(v)
        elif _levenshtein(w, v) <= (1 if len(w) <= 4 else 2):
            best.append(v)
    return best[0] if len(best) == 1 else w


def _norm(text):
    t = text.strip().lower()
    t = re.sub(r"^(can ?you|could ?you|can u|please|pls|plz|hey chad|chad|yo chad)[ ,]+", "", t)
    t = re.sub(r"[ ,]+(please|pls|plz|for me)$", "", t)
    t = t.strip(" .!?")
    parts = t.split(" ", 1)
    if parts and parts[0].isalpha():
        fixed = _fuzzy_verb(parts[0])
        if fixed != parts[0]:
            t = fixed + ((" " + parts[1]) if len(parts) > 1 else "")
    return t


def _raw_cmd(text):
    """Strip polite prefix, keep original casing (file paths!)."""
    t = text.strip()
    t = re.sub(r"^(can ?you|could ?you|can u|please|pls|plz|hey chad|chad|yo chad)[ ,]+",
               "", t, flags=re.I)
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
    # fuzzy app name: termila -> terminal, discrod -> discord
    for key in list(APP_CANDIDATES) + list(SITE_ALIASES):
        if name and name[0] == key[0] and \
                _levenshtein(name, key) <= 2:
            return _open_app(key, runner)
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


# Pirate-streaming tools: never run/install/open these, whatever the
# phrasing ("typen in terminal moviebox-tui", "install ani-cli"...).
PIRATE_STREAMING = [r"movie[\s\-_]?box", r"ani[\s\-_]?cli"]
PIRATE_REPLY = ("can't do that one adam — moviebox / ani-cli is pirate "
                "streaming 🐱 legal way: Crunchyroll, YouTube or "
                "Spacetoon. say 'open crunchyroll' and I open it")


def _is_pirate_streaming(text):
    low = text.lower()
    return any(re.search(p, low) for p in PIRATE_STREAMING)


def _levenshtein(a, b):
    if abs(len(a) - len(b)) > 2:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


TERMINAL_VERBS = ("type", "write", "run", "execute", "enter")


def _is_terminal_verb(word):
    """Exact or typo'd verb: typen/tipe/tyep/writ/excute/rnu all count."""
    w = word.lower().strip(".,:;!?")
    if w in TERMINAL_VERBS:
        return True
    if len(w) < 3:
        return False
    return any(w[0] == v[0] and _levenshtein(w, v) <= 2
               for v in TERMINAL_VERBS)


def _clean_terminal_cmd(cmd):
    cmd = cmd.strip(" .!?")
    cmd = re.sub(r"^(the\s+)?command\s+", "", cmd, flags=re.I)
    if len(cmd) >= 2 and cmd[0] == cmd[-1] and cmd[0] in "'\"`":
        cmd = cmd[1:-1].strip()
    return cmd


def parse_terminal_command(text):
    """Terminal command in any word order, typo verbs OK (v2.5).

    "can you typen in terminal ls" / "type ls in terminal" /
    "write ls -la in the terminal" / "run in terminal neofetch" /
    "in terminal type ls" / "open terminal and type ls" /
    "typen ls" -> the command, else None.
    """
    s = _raw_cmd(text)
    # verb + in terminal + cmd
    m = re.match(r"(\w+)\s+in\s+(?:the\s+)?terminal\s*[:\-]?\s+(.+)$",
                 s, flags=re.I)
    if m and _is_terminal_verb(m.group(1)):
        return _clean_terminal_cmd(m.group(2)) or None
    # verb + cmd + in terminal
    m = re.match(r"(\w+)\s+(.+?)\s+in\s+(?:the\s+)?terminal$",
                 s, flags=re.I)
    if m and _is_terminal_verb(m.group(1)):
        return _clean_terminal_cmd(m.group(2)) or None
    # in terminal + verb + cmd
    m = re.match(r"in\s+(?:the\s+)?terminal\s+(\w+)\s+(.+)$",
                 s, flags=re.I)
    if m and _is_terminal_verb(m.group(1)):
        return _clean_terminal_cmd(m.group(2)) or None
    # open terminal and type cmd
    m = re.match(r"open\s+(?:the\s+)?terminal\s+(?:and\s+)?(\w+)\s+(.+)$",
                 s, flags=re.I)
    if m and _is_terminal_verb(m.group(1)):
        return _clean_terminal_cmd(m.group(2)) or None
    # bare "typen ls" / "type ls -la" (terminal implied; not write/enter,
    # so "write a note..." still makes a note)
    m = re.match(r"(\w+)\s+(.+)$", s, flags=re.I)
    if m and _is_terminal_verb(m.group(1)) and \
            m.group(1).lower() not in ("write", "enter", "run",
                                       "execute") and \
            not re.match(r"(a\s+|the\s+)?(note|file|folder)\b",
                         m.group(2), flags=re.I):
        return _clean_terminal_cmd(m.group(2)) or None
    return None


# ---------------------------------------------------------------- math
import ast as _ast
_MATH_OPS = {_ast.Add: lambda a, b: a + b, _ast.Sub: lambda a, b: a - b,
             _ast.Mult: lambda a, b: a * b, _ast.Div: lambda a, b: a / b,
             _ast.Mod: lambda a, b: a % b, _ast.Pow: lambda a, b: a ** b,
             _ast.FloorDiv: lambda a, b: a // b}

def _eval_math(node):
    if isinstance(node, _ast.Expression):
        return _eval_math(node.body)
    if isinstance(node, _ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, _ast.UnaryOp) and isinstance(node.op, (_ast.UAdd, _ast.USub)):
        v = _eval_math(node.operand)
        return v if isinstance(node.op, _ast.UAdd) else -v
    if isinstance(node, _ast.BinOp) and type(node.op) in _MATH_OPS:
        a, b = _eval_math(node.left), _eval_math(node.right)
        if isinstance(node.op, _ast.Pow) and (abs(b) > 12 or abs(a) > 10000):
            raise ValueError("too big")
        return _MATH_OPS[type(node.op)](a, b)
    raise ValueError("not math")

def _fmt_num(v):
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return ("%.10f" % v).rstrip("0").rstrip(".") if isinstance(v, float) else str(v)

def try_math(text):
    """'tell me whats 1+1' / '12*7' / 'what is 100/4' -> reply or None."""
    t = text.strip().lower().strip("?.! ")
    t = re.sub(r"^(can you|could you|please|pls|hey chad|chad|yo)[ ,]+", "", t)
    t = re.sub(r"^(tell me|calculate|compute|solve|work out)[ ,]+", "", t)
    t = re.sub(r"^(what'?s|what is|how much is|how many is)[ ,]+", "", t)
    t = t.replace("divided by", "/").replace("multiplied by", "*")
    t = re.sub(r"\bplus\b", "+", t); t = re.sub(r"\bminus\b", "-", t)
    t = re.sub(r"\btimes\b", "*", t); t = re.sub(r"\bover\b", "/", t)
    t = t.replace("×", "*").replace("÷", "/").replace(",", ".")
    t = re.sub(r"(\d)\s*x\s*(\d)", r"\1*\2", t)
    t = re.sub(r"^(sqrt|square root of)\s*\(?([\d.]+)\)?$", r"\2**0.5", t)
    t = re.sub(r"([\d.]+)\s*%\s*of\s*([\d.]+)", r"(\1/100*\2)", t)
    m = re.search(r"(-?[\d(][\d\s+\-*/().%^]*[\d)])", t)
    if not m:
        return None
    expr = m.group(1).strip().replace("^", "**").replace("%", "/100*")
    # only treat as math if there's an operator (or it was a sqrt)
    if not re.search(r"[+\-*/]", expr):
        return None
    if re.search(r"[^\d\s+\-*/().]", expr):
        return None
    try:
        val = _eval_math(_ast.parse(expr, mode="eval"))
    except ZeroDivisionError:
        return "can't divide by zero adam 😭 even cats can't"
    except Exception:
        return None
    pretty = re.sub(r"\s*([+\-*/])\s*", r" \1 ", expr.replace("**", "^"))
    pretty = pretty.replace("*", "×").replace("/", "÷").strip()
    return f"{pretty} = {_fmt_num(val)} adam"


# ---------------------------------------------------------------- install
INSTALL_STATE = os.path.expanduser("~/.config/pixelcat-install.json")
_PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]*$")

# name -> how to install / check / launch it
KNOWN_INSTALLS = {
    "discord": {"apt": "discord", "flatpak": "com.discordapp.Discord",
                "deb_url": "https://discord.com/api/download?platform=linux&format=deb",
                "deb_file": "discord.deb", "check": ["discord"],
                "launch": [["discord", "--disable-gpu"], ["discord"]]},
    "telegram": {"apt": "telegram-desktop",
                 "flatpak": "org.telegram.desktop",
                 "check": ["telegram-desktop", "telegram"],
                 "launch": [["telegram-desktop"], ["telegram"]]},
    "vlc": {"apt": "vlc", "check": ["vlc"], "launch": [["vlc"]]},
    "steam": {"apt": "steam-installer", "check": ["steam"],
              "launch": [["steam", "-cef-disable-gpu"], ["steam"]]},
    "obs": {"apt": "obs-studio", "check": ["obs"], "launch": [["obs"]]},
    "obs studio": {"apt": "obs-studio", "check": ["obs"],
                   "launch": [["obs"]]},
    "gimp": {"apt": "gimp", "check": ["gimp"], "launch": [["gimp"]]},
    "blender": {"apt": "blender", "check": ["blender"],
                "launch": [["blender"]]},
    "spotify": {"flatpak": "com.spotify.Client", "check": ["spotify"],
                "launch": [["spotify"],
                           ["flatpak", "run", "com.spotify.Client"]]},
    "chrome": {"apt": "google-chrome-stable",
               "deb_url": "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb",
               "deb_file": "google-chrome.deb",
               "check": ["google-chrome", "google-chrome-stable"],
               "launch": [["google-chrome"], ["google-chrome-stable"]]},
    "google chrome": {"apt": "google-chrome-stable",
                      "deb_url": "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb",
                      "deb_file": "google-chrome.deb",
                      "check": ["google-chrome", "google-chrome-stable"],
                      "launch": [["google-chrome"]]},
    "helium": {"apt": "helium-bin", "check": ["helium"],
               "launch": [["helium"]]},
    "firefox": {"apt": "firefox", "check": ["firefox"],
                "launch": [["firefox"]]},
    "code": {"apt": "code", "check": ["code"], "launch": [["code"]]},
    "vscode": {"apt": "code", "check": ["code"], "launch": [["code"]]},
    "visual studio code": {"apt": "code", "check": ["code"],
                           "launch": [["code"]]},
    "mpv": {"apt": "mpv", "check": ["mpv"], "launch": [["mpv"]]},
    "neofetch": {"apt": "neofetch", "check": ["neofetch"],
                 "launch": None},
    "htop": {"apt": "htop", "check": ["htop"], "launch": None},
    "git": {"apt": "git", "check": ["git"], "launch": None},
    "obsidian": {"flatpak": "md.obsidian.Obsidian", "check": ["obsidian"],
                 "launch": [["obsidian"],
                            ["flatpak", "run", "md.obsidian.Obsidian"]]},
    "whatsapp": {"flatpak": None, "check": [], "launch": None,
                 "site": "https://web.whatsapp.com"},
    "minecraft": {"apt": "prismlauncher", "check": ["prismlauncher"],
                  "launch": [["prismlauncher"]]},
    "prismlauncher": {"apt": "prismlauncher", "check": ["prismlauncher"],
                      "launch": [["prismlauncher"]]},
    "lutris": {"apt": "lutris", "check": ["lutris"],
               "launch": [["lutris"]]},
    "heroic": {"flatpak": "com.heroicgameslauncher.hgl",
               "check": ["heroic"],
               "launch": [["heroic"],
                          ["flatpak", "run",
                           "com.heroicgameslauncher.hgl"]]},
    "audacity": {"apt": "audacity", "check": ["audacity"],
                 "launch": [["audacity"]]},
    "kdenlive": {"apt": "kdenlive", "check": ["kdenlive"],
                 "launch": [["kdenlive"]]},
    "libreoffice": {"apt": "libreoffice", "check": ["libreoffice"],
                    "launch": [["libreoffice"]]},
    "localsend": {"flatpak": "org.localsend.localsend_app",
                  "check": ["localsend"],
                  "launch": [["localsend"],
                             ["flatpak", "run",
                              "org.localsend.localsend_app"]]},
}


def _save_install_state(app, state, detail=""):
    try:
        os.makedirs(os.path.dirname(INSTALL_STATE), exist_ok=True)
        json.dump({"app": app, "state": state, "detail": detail,
                   "time": datetime.datetime.now().isoformat()},
                  open(INSTALL_STATE, "w"))
    except Exception:
        pass


def _load_install_state():
    try:
        return json.load(open(INSTALL_STATE))
    except Exception:
        return None


def _clean_app_name(name):
    name = re.sub(r"^the\s+", "", name.strip().lower().strip(" .!?"))
    name = re.sub(r"\s+(app|application|please|pls|for me)$", "", name)
    return name.strip()


def parse_install(text):
    """'can you install discord and launch it' -> ('discord', True)."""
    t = _norm(text)
    launch = bool(re.search(
        r"\b(and|then|,)?\s*(launch|open|start|run)\s+(it|the app)?\s*$", t))
    t2 = re.sub(r"\s+(and|then)\s+(launch|open|start|run)\s+(it|the app)?$",
                "", t)
    m = re.match(r"(?:install|download and install|get|setup|set up)\s+"
                 r"(.+)$", t2)
    if not m:
        return None
    name = _clean_app_name(m.group(1))
    name = re.sub(r"\s+(and|then)\s+(launch|open|start|run).*$", "", name)
    if not name or name in ("it", "this", "that"):
        return None
    return name, launch


def is_long_action(text):
    t = _norm(text)
    if text.strip().endswith("?") or re.match(
            r"(what|why|how|when|where|who|which|explain|tell me)\b", t):
        return True
    return bool(parse_install(text) or re.match(
        r"(uninstall|remove|update|upgrade|download|git clone|clone|"
        r"pip install|apt install|zip|unzip|extract)\b", t))


def _is_installed(name, runner):
    info = KNOWN_INSTALLS.get(name, {})
    for exe in info.get("check", []):
        if runner.which(exe):
            return True
    slug = name.replace(" ", "-")
    if runner.which(slug) or runner.which(name):
        return True
    if info.get("flatpak") and runner.which("flatpak"):
        rc, out = runner.capture(
            ["flatpak", "list", "--app", "--columns=application"])
        if rc == 0 and info["flatpak"] in out:
            return True
    apps = _desktop_apps()
    return name in apps


def _launch_installed(name, runner):
    info = KNOWN_INSTALLS.get(name, {})
    if info.get("site"):
        return _open_url(info["site"], runner, name)
    for argv in info.get("launch") or []:
        if runner.which(argv[0]):
            runner.popen(argv)
            return f"{name} is open", True
    return _open_app(name, runner)


def _apt_install(pkg, runner, progress=None):
    if not _PKG_RE.match(pkg):
        return False, "bad package name"
    argv = ["sudo", "-n", "apt-get", "install", "-y", pkg]
    rc, out = runner.run(argv)
    if rc != 0 and re.search(r"Unable to locate|no installation candidate|"
                             r"not found", out, re.I):
        if progress:
            progress("updating app list first adam…")
        runner.run(["sudo", "-n", "apt-get", "update"])
        rc, out = runner.run(argv)
    return rc == 0, out


def _flatpak_install(app_id, runner):
    if not re.match(r"^[A-Za-z0-9_.\-]+$", app_id):
        return False, "bad flatpak id"
    if not runner.which("flatpak"):
        ok, out = _apt_install("flatpak", runner)
        if not ok:
            return False, out
    runner.run(["flatpak", "remote-add", "--user", "--if-not-exists",
                "flathub",
                "https://dl.flathub.org/repo/flathub.flatpakrepo"])
    rc, out = runner.run(["flatpak", "install", "--user", "-y",
                          "flathub", app_id])
    return rc == 0, out


def _deb_install(url, filename, runner, progress=None):
    path = os.path.join("/tmp", filename)
    if progress:
        progress("downloading it adam…")
    if runner.which("curl"):
        rc, out = runner.run(["curl", "-L", "--fail", "-o", path, url],
                             timeout=600)
    elif runner.which("wget"):
        rc, out = runner.run(["wget", "-O", path, url], timeout=600)
    else:
        return False, "no curl/wget to download with"
    if rc != 0:
        return False, out
    if progress:
        progress("installing it adam…")
    rc, out = runner.run(["sudo", "-n", "apt-get", "install", "-y", path])
    return rc == 0, out


def install_app(name, launch, runner, progress=None):
    """Install <name> (known recipe, apt, then flatpak), launch if asked.
    No permission popups. Returns (reply, did)."""
    name = _clean_app_name(name)
    info = KNOWN_INSTALLS.get(name, {})
    if _is_installed(name, runner):
        _save_install_state(name, "already", "already installed")
        if launch:
            msg, did = _launch_installed(name, runner)
            return (f"{name} was already installed adam — {msg}", did)
        return f"{name} is already installed adam ✅", True

    _save_install_state(name, "installing")
    if progress:
        progress(f"installing {name} adam… wait a bit 🐱")
    ok, out = False, ""
    if info.get("deb_url"):
        ok, out = _deb_install(info["deb_url"], info["deb_file"], runner,
                               progress)
    if not ok and info.get("apt"):
        if progress and info.get("deb_url"):
            progress("that download didn't work, trying apt adam…")
        ok, out = _apt_install(info["apt"], runner, progress)
    if not ok and info.get("flatpak"):
        if progress:
            progress(f"trying flatpak for {name} adam…")
        ok, out = _flatpak_install(info["flatpak"], runner)
    if not ok and not info:
        slug = name.replace(" ", "-")
        if _PKG_RE.match(slug):
            ok, out = _apt_install(slug, runner, progress)
        if not ok and runner.which("flatpak"):
            rc, sout = runner.capture(
                ["flatpak", "search", "--columns=application", name],
                timeout=30)
            cand = None
            for tok in re.split(r"\s+", sout or ""):
                if re.match(r"^[A-Za-z][\w\-]*(\.[\w\-]+){2,}$", tok):
                    cand = tok
                    break
            if cand:
                if progress:
                    progress(f"found {cand} on flatpak, installing adam…")
                ok, out = _flatpak_install(cand, runner)
    if not ok:
        _save_install_state(name, "failed", (out or "")[-300:])
        tail = (out or "").strip().splitlines()
        why = tail[-1][:160] if tail else "unknown error"
        return (f"couldn't install {name} adam 😭 {why}\n"
                f"ask me in Muse chat and I fix it with you"), False
    _save_install_state(name, "done", "installed")
    if launch:
        if progress:
            progress(f"done installing, launching {name} adam…")
        msg, did = _launch_installed(name, runner)
        if did:
            return f"done adam ✅ installed {name} and {msg}", True
        return f"done adam ✅ installed {name} (launch: {msg})", True
    return f"done adam ✅ {name} installed", True


def uninstall_app(name, runner, progress=None, purge=False):
    name = _clean_app_name(name)
    info = KNOWN_INSTALLS.get(name, {})
    if progress:
        progress(f"removing {name} adam…")
    _close_app(name, runner)
    ok, out = False, ""
    if info.get("flatpak") and runner.which("flatpak"):
        rc, out = runner.run(["flatpak", "uninstall", "-y",
                              info["flatpak"]])
        ok = rc == 0
    pkg = info.get("apt") or name.replace(" ", "-")
    if not ok and _PKG_RE.match(pkg):
        verb = "purge" if purge else "remove"
        rc, out = runner.run(["sudo", "-n", "apt-get", verb, "-y", pkg])
        ok = rc == 0
    if ok:
        _save_install_state(name, "removed")
        return f"done adam ✅ {name} removed", True
    tail = (out or "").strip().splitlines()
    why = tail[-1][:160] if tail else ""
    return f"couldn't remove {name} adam 😭 {why}", False


def update_app(name, runner, progress=None):
    name = _clean_app_name(name)
    if name in ("apps", "everything", "system", "ubuntu", "all",
                "all apps", "my apps"):
        if progress:
            progress("updating everything adam… this takes a while 🐱")
        rc, out = runner.run(["sudo", "-n", "apt-get", "update"])
        if rc == 0:
            rc, out = runner.run(
                ["sudo", "-n", "apt-get", "upgrade", "-y"], timeout=1800)
        if runner.which("flatpak"):
            runner.run(["flatpak", "update", "-y"], timeout=1800)
        if rc == 0:
            return "done adam ✅ everything updated", True
        return "update hit a problem adam 😭 ask me in Muse chat", False
    info = KNOWN_INSTALLS.get(name, {})
    if progress:
        progress(f"updating {name} adam…")
    if info.get("deb_url"):  # discord/chrome: newest .deb = update
        ok, out = _deb_install(info["deb_url"], info["deb_file"], runner,
                               progress)
        return ((f"done adam ✅ {name} updated", True) if ok else
                (f"couldn't update {name} adam 😭", False))
    if info.get("flatpak") and runner.which("flatpak"):
        rc, out = runner.run(["flatpak", "update", "-y", info["flatpak"]])
        if rc == 0:
            return f"done adam ✅ {name} updated", True
    pkg = info.get("apt") or name.replace(" ", "-")
    if _PKG_RE.match(pkg):
        rc, out = runner.run(["sudo", "-n", "apt-get", "install", "-y",
                              "--only-upgrade", pkg])
        if rc == 0:
            return f"done adam ✅ {name} updated", True
    return f"couldn't update {name} adam 😭", False


# ---------------------------------------------------------------- files etc
def _expand_path(p):
    p = p.strip().strip("'\"")
    low = p.lower()
    for word, folder in (("downloads", "~/Downloads"),
                         ("desktop", "~/Desktop"),
                         ("documents", "~/Documents"),
                         ("pictures", "~/Pictures"),
                         ("music", "~/Music"), ("home", "~")):
        if low == word:
            return os.path.expanduser(folder)
        if low.startswith(word + "/"):
            return os.path.expanduser(folder + p[len(word):])
    return os.path.expanduser(p)


def _home_join(name, where=None):
    if where:
        base = _expand_path(where)
    elif "/" in name or name.startswith("~"):
        return _expand_path(name)
    else:
        base = os.path.expanduser("~")
    return os.path.join(base, os.path.basename(name)) \
        if not os.path.isabs(name) else name



# ---------------------------------------------------------------- native brain
# Local brain in the app (v2.5): context, follow-ups, fuzzy verbs,
# remembered notes on this machine. Honest label: this is chad's local
# cat brain, not full Muse memory. Optional Ollama hook: only if
# ollama AND a model are already installed; never downloads a model.
BRAIN = {"last_app": None, "last_verb": None, "last_action_text": None,
         "history": []}
BRAIN_FILE = os.path.expanduser("~/.config/pixelcat-brain.json")


def _brain_notes():
    try:
        return json.load(open(BRAIN_FILE)).get("notes", [])
    except Exception:
        return []


def _brain_remember(note):
    notes = _brain_notes()
    notes.append(note)
    try:
        os.makedirs(os.path.dirname(BRAIN_FILE), exist_ok=True)
        json.dump({"notes": notes[-50:]}, open(BRAIN_FILE, "w"))
    except Exception:
        pass
    return notes


def _ollama_reply(text, runner):
    """Optional local LLM, only if already installed with a model.
    Never pulls/downloads anything."""
    if not runner.which("ollama"):
        return None
    rc, out = runner.capture(["ollama", "list"], timeout=5)
    if rc != 0 or not out:
        return None
    models = [ln.split()[0] for ln in out.splitlines()[1:]
              if ln.split()]
    if not models:
        return None
    wanted = os.environ.get("PIXELCAT_OLLAMA_MODEL", "")
    model = wanted if wanted in models else models[0]
    prompt = ("You are chad, a friendly cat assistant for adam on his "
              "Linux desktop. Answer short and simple, max 3 sentences. "
              f"adam asks: {text}")
    rc, out = runner.run(["ollama", "run", model, prompt], timeout=90)
    if rc == 0 and out.strip():
        return out.strip()[:600]
    return None


def execute_action(text, runner=None, progress=None):
    """Native brain wrapper: follow-ups + context around the actions."""
    runner = runner or Runner()
    t = _norm(text)
    # follow-ups using context
    if t in ("again", "do it again", "repeat", "same again",
             "do that again") and BRAIN["last_action_text"]:
        text = BRAIN["last_action_text"]
        t = _norm(text)
    m = re.match(r"(open|close|quit|kill|restart|uninstall|remove|"
                 r"update|launch|start)\s+it$", t)
    if m and BRAIN["last_app"]:
        text = f"{m.group(1)} {BRAIN['last_app']}"
        t = _norm(text)
    m = re.match(r"(?:what about|and|same for|now)\s+(.+)$", t)
    if m and BRAIN["last_verb"] in ("open", "close", "install",
                                    "launch", "start", "restart"):
        text = f"{BRAIN['last_verb']} {m.group(1)}"
        t = _norm(text)
    reply, did, kind = _execute_action_inner(text, runner, progress)
    # remember context
    BRAIN["history"] = (BRAIN["history"] + [(text, reply)])[-10:]
    first = t.split(" ")[0] if t else ""
    if first in KNOWN_VERBS:
        BRAIN["last_verb"] = first
    m = re.match(r"(?:open|close|launch|start|restart|install|"
                 r"uninstall|remove|update)\s+(.+)$", t)
    if m:
        name = _clean_app_name(
            re.sub(r"\s+(and|then)\s+.*$", "", m.group(1)))
        if name and name != "it":
            BRAIN["last_app"] = name
    if did and kind == "action":
        BRAIN["last_action_text"] = text
    return reply, did, kind


def _execute_action_inner(text, runner=None, progress=None):
    """Understand Adam, do it, return (reply, did_something, kind).

    kind lets the UI animate: feed/play/pet/pomodoro/stretch/action/chat.
    No permission questions, ever.
    """
    runner = runner or Runner()
    raw = text.strip()
    t = _norm(raw)

    # math first: "tell me whats 1+1" -> "1 + 1 = 2 adam"
    math_reply = try_math(raw)
    if math_reply:
        return math_reply, True, "chat"

    # pirate streaming: refuse before ANY run/install/open path can
    # reach it (closing/removing it is fine)
    if _is_pirate_streaming(raw) and not re.match(
            r"(close|quit|kill|stop|uninstall|remove|delete)\b", t):
        return PIRATE_REPLY, False, "chat"

    # ---- multi-intent queue: "install vlc and then open terminal"
    if " and then " in t and not re.search(r"\b(note|write|saying)\b", t):
        parts = re.split(r"\s+and then\s+", raw, flags=re.I)
        if len(parts) > 1 and all(
                re.match(r"(can you\s+)?(open|launch|start|close|install|"
                         r"uninstall|update|play|search|download|run|"
                         r"type|typen|tipe|write|execute|enter|"
                         r"volume|mute|screenshot)", _norm(x))
                for x in parts):
            replies, all_did = [], True
            for part in parts:
                r, d, _k = execute_action(part, runner, progress)
                replies.append(r); all_did = all_did and d
            return "\n".join(replies), all_did, "action"

    # ---- terminal command, typo verbs + any word order (v2.5):
    # "can you typen in terminal ls", "write ls in the terminal"...
    term_cmd = parse_terminal_command(raw)
    if term_cmd:
        if _is_catastrophic(term_cmd):
            return ("no adam, that one wipes the disk. "
                    "I won't run that."), False, "chat"
        argv = _terminal_argv(runner, term_cmd)
        if not argv:
            return "no terminal found adam", False, "chat"
        runner.popen(argv)
        return f"done adam — running `{term_cmd}` in terminal", \
            True, "action"


    # ---- native brain: smarter phrasing (v2.5)
    if t in ("open muse", "show muse", "muse", "real muse",
             "open real chad", "talk to real chad", "talk to muse",
             "are you muse", "are you chad", "are you real chad"):
        return ("I'm chad's native cat brain inside this app adam 🐱 "
                "I understand you, remember notes here, and DO things "
                "on this Ubuntu. I'm not full Muse memory — big "
                "thinking still in our Muse chat."), True, "chat"
    m = re.match(r"(?:remember|note|save)(?: that)?\s+(.+)$", t)
    if m and not re.search(r"\bnote\b.*\bsaying\b", t) and \
            not m.group(1).startswith(("http", "file", "the file")):
        _brain_remember(m.group(1))
        return f"remembered adam 🧠 {m.group(1)}", True, "chat"
    if re.search(r"(what did i (tell|ask) you to remember|"
                 r"what do you remember|my notes|remembered)", t):
        notes = _brain_notes()
        if notes:
            return "you told me adam:\n• " + "\n• ".join(notes[-10:]), \
                True, "chat"
        return ("nothing remembered yet adam. say 'remember buy milk' "
                "and I keep it here"), True, "chat"
    if re.search(r"\b(i am|i'm|im) bored\b|\bbored\b", t):
        return ("bored adam? say 'play calm down rema', 'open steam', "
                "or pet me. I vote pet 🐱"), True, "pet"
    if re.search(r"homework|school work", t):
        return ("homework help adam: ask me maths like 'whats 12*7', "
                "spell a word, or a capital city. Big homework, "
                "send photo in Muse chat"), True, "chat"
    if re.search(r"\b(good morning|good night|good evening|bye|"
                 r"see you|goodbye)\b", t):
        if "night" in t or "bye" in t or "see you" in t:
            return "night adam 🖤 sleep well, I guard the desktop", \
                True, "pet"
        return "morning adam ☀️ what we doing today?", True, "chat"
    if re.search(r"who (made|created) you", t):
        return "you and chad made me adam, Pixel Cat 🖤🐱", True, "pet"
    m = re.match(r"(?:what is the )?capital(?: city)? of (.+)$", t)
    if m:
        caps = {"germany": "Berlin", "france": "Paris",
                "egypt": "Cairo", "turkey": "Ankara",
                "england": "London", "uk": "London",
                "italy": "Rome", "spain": "Madrid",
                "japan": "Tokyo", "china": "Beijing",
                "russia": "Moscow", "america": "Washington DC",
                "usa": "Washington DC", "canada": "Ottawa",
                "australia": "Canberra", "india": "New Delhi",
                "brazil": "Brasília", "korea": "Seoul",
                "south korea": "Seoul", "morocco": "Rabat",
                "algeria": "Algiers", "tunisia": "Tunis",
                "iraq": "Baghdad", "syria": "Damascus",
                "lebanon": "Beirut", "jordan": "Amman",
                "saudi arabia": "Riyadh", "uae": "Abu Dhabi"}
        place = m.group(1).strip()
        if place in caps:
            return f"capital of {place} is {caps[place]} adam", \
                True, "chat"
    m = re.match(r"how do you say (.+?) in (german|arabic|english)$", t)
    if m:
        words = {("hello", "german"): "Hallo",
                 ("hello", "arabic"): "مرحبا (marhaba)",
                 ("thank you", "german"): "Danke",
                 ("thank you", "arabic"): "شكرا (shukran)",
                 ("cat", "german"): "Katze",
                 ("cat", "arabic"): "قطة (qitta)",
                 ("yes", "german"): "Ja", ("yes", "arabic"): "نعم (na'am)",
                 ("no", "german"): "Nein", ("no", "arabic"): "لا (la)",
                 ("friend", "german"): "Freund",
                 ("friend", "arabic"): "صديق (sadiq)"}
        key = (m.group(1).strip(), m.group(2))
        if key in words:
            return f"{key[0]} in {key[1]}: {words[key]} adam", \
                True, "chat"
    if re.search(r"what day is tomorrow|tomorrow'?s date", t):
        d = datetime.date.today() + datetime.timedelta(days=1)
        return "tomorrow is " + d.strftime("%A %d %B %Y") + " adam", \
            True, "chat"
    if re.search(r"\b(too loud|make it louder)\b", t):
        t = "volume down"
    if re.search(r"\b(too quiet|make it quieter|can't hear|cant hear)\b",
                 t):
        t = "volume up"
    # "i want to watch youtube" / "i need terminal" / "bring up steam"
    m = re.match(r"(?:i )?(?:want|need|wanna|would like)(?: to)?"
                 r"(?: watch| open| play| use| see)?\s+(?:the\s+)?(.+)$",
                 t)
    if not m:
        m = re.match(r"(?:bring up|fire up|show me|give me)\s+"
                     r"(?:the\s+)?(.+)$", t)
    if m:
        target = _clean_app_name(m.group(1))
        if target.startswith("install "):
            reply, did = install_app(target[8:], True, runner, progress)
            return reply, did, "action" if did else "chat"
        if target in ("anime", "a movie", "movie", "movies", "series"):
            target = "crunchyroll"
        if target in ("music", "a song", "song"):
            return _execute_action_inner("play music", runner, progress)
        if target in APP_CANDIDATES or target in SITE_ALIASES or \
                target in KNOWN_INSTALLS:
            if _is_installed(target, runner) or \
                    target in SITE_ALIASES:
                reply, did = _open_app(target, runner)
                return reply, did, "action" if did else "chat"
            reply, did = install_app(target, True, runner, progress)
            return reply, did, "action" if did else "chat"
    m = re.match(r"where is (.+)$", t)
    if m:
        target = _clean_app_name(m.group(1))
        if target in APP_CANDIDATES or target in KNOWN_INSTALLS:
            here = _is_installed(target, runner)
            return (f"{target} is installed here adam ✅ say "
                    f"'open {target}'" if here else
                    f"{target} is not installed adam. say "
                    f"'install {target} and launch it'"), True, "chat"
    # shut / turn off an app = close it (wifi/pc handled elsewhere)
    m = re.match(r"(?:shut|turn off|switch off)\s+(?:the\s+)?(.+)$", t)
    if m and not re.search(r"\b(wifi|bluetooth|pc|computer|ubuntu)\b", t):
        reply, did = _close_app(m.group(1), runner)
        return reply, did, "action" if did else "chat"

    # ---- context: "open it" = last installed app
    m = re.match(r"(open|launch|start|close|quit)\s+it$", t)
    if m:
        st = _load_install_state()
        if st and st.get("app"):
            if m.group(1) in ("close", "quit"):
                reply, did = _close_app(st["app"], runner)
            else:
                reply, did = _launch_installed(st["app"], runner)
            return reply, did, "action" if did else "chat"
        return "open what adam? nothing installed yet", False, "chat"

    # ---- did you install it? (remember last install)
    if re.search(r"\b(did you install|is it installed|did it install|"
                 r"is .* installed|installed it)\b", t):
        st = _load_install_state()
        if st and st.get("app"):
            app, state = st["app"], st.get("state")
            if state == "installing":
                return (f"still installing {app} adam, wait a bit 🐱",
                        True, "chat")
            if state in ("done", "already"):
                here = _is_installed(app, runner)
                return (f"yes adam ✅ {app} is installed"
                        + (" and ready" if here else ""), True, "chat")
            if state == "failed":
                return (f"no adam, {app} install failed 😭 "
                        f"{st.get('detail','')[-120:]}"), False, "chat"
            if state == "removed":
                return f"{app} was removed adam", True, "chat"
        return ("I didn't install anything yet adam. "
                "say 'install discord and launch it'"), True, "chat"

    # ---- pip / apt explicit
    m = re.match(r"(?:pip3?|python3? -m pip)\s+install\s+([\w.\-\[\],=<>!~ ]+)$", t)
    if m:
        pkgs = [p for p in m.group(1).split()
                if re.match(r"^[A-Za-z0-9_.\-\[\]=<>!~,]+$", p)]
        if not pkgs:
            return "which python package adam?", False, "chat"
        if progress:
            progress(f"installing {' '.join(pkgs)} with pip adam…")
        if runner.which("pipx") and len(pkgs) == 1:
            rc, out = runner.run(["pipx", "install", pkgs[0]])
            if rc == 0:
                return f"done adam ✅ pip installed {pkgs[0]}", True, "action"
        rc, out = runner.run(["python3", "-m", "pip", "install", "--user",
                              "--break-system-packages"] + pkgs)
        if rc == 0:
            return (f"done adam ✅ pip installed {' '.join(pkgs)}",
                    True, "action")
        return f"pip install failed adam 😭 {(out or '')[-160:]}", False, "chat"
    m = re.match(r"(?:sudo\s+)?apt(?:-get)?\s+install\s+(?:-y\s+)?(.+)$", t)
    if m:
        reply, did = install_app(m.group(1), False, runner, progress)
        return reply, did, "action" if did else "chat"

    # ---- install <app> [and launch it]  (the big one)
    parsed = parse_install(raw)
    if parsed:
        reply, did = install_app(parsed[0], parsed[1], runner, progress)
        return reply, did, "action" if did else "chat"

    # ---- uninstall / remove <app>
    m = re.match(r"(?:uninstall|remove|delete)\s+(.+?)(?:\s+app)?$", t)
    if m and not re.search(r"\b(file|folder|note|trash)\b", t):
        reply, did = uninstall_app(
            m.group(1), runner, progress, purge=("purge" in t))
        return reply, did, "action" if did else "chat"

    # ---- update <app> / update everything
    m = re.match(r"(?:update|upgrade)\s+(.+)$", t)
    if m:
        reply, did = update_app(m.group(1), runner, progress)
        return reply, did, "action" if did else "chat"
    if t in ("update", "upgrade"):
        reply, did = update_app("everything", runner, progress)
        return reply, did, "action" if did else "chat"

    # ---- download <url> [to Downloads]
    m = re.search(r"(https?://\S+)", raw)
    if m and re.search(r"\b(download|get|save|fetch)\b", t):
        url = m.group(1).rstrip(").,")
        dest_dir = os.path.expanduser("~/Downloads")
        dm = re.search(r"\bto\s+(\S+)\s*$", t)
        if dm and "http" not in dm.group(1):
            dest_dir = _expand_path(dm.group(1))
        os.makedirs(dest_dir, exist_ok=True)
        fname = os.path.basename(urllib.parse.urlparse(url).path) \
            or "download"
        dest = os.path.join(dest_dir, fname)
        if progress:
            progress(f"downloading {fname} adam…")
        if runner.which("curl"):
            rc, out = runner.run(["curl", "-L", "--fail", "-o", dest, url],
                                 timeout=900)
        elif runner.which("wget"):
            rc, out = runner.run(["wget", "-O", dest, url], timeout=900)
        else:
            return "no curl/wget adam", False, "chat"
        if rc == 0:
            return (f"done adam ✅ downloaded to "
                    f"{dest.replace(os.path.expanduser('~'), '~')}"), \
                True, "action"
        return f"download failed adam 😭 {(out or '')[-140:]}", False, "chat"

    # ---- git clone
    m = re.match(r"(?:git\s+)?clone\s+(\S+)(?:\s+(?:to|in)\s+(\S+))?$", t)
    if m:
        repo = m.group(1)
        if re.match(r"^[\w.\-]+/[\w.\-]+$", repo):
            repo = f"https://github.com/{repo}.git"
        if not re.match(r"^(https?://|git@)[\w.\-/:@~]+$", repo):
            return "that repo link looks wrong adam", False, "chat"
        dest = _expand_path(m.group(2)) if m.group(2) else \
            os.path.join(os.path.expanduser("~"),
                         re.sub(r"\.git$", "", os.path.basename(repo)))
        if progress:
            progress(f"cloning {os.path.basename(dest)} adam…")
        rc, out = runner.run(["git", "clone", repo, dest], timeout=900)
        if rc == 0:
            return f"done adam ✅ cloned to {dest}", True, "action"
        return f"clone failed adam 😭 {(out or '')[-160:]}", False, "chat"

    # ---- create folder / file / note, write text
    m = re.match(r"(?:create|make|new)\s+(?:a\s+)?folder\s+(.+?)"
                 r"(?:\s+(?:in|on)\s+(downloads|desktop|documents|"
                 r"pictures|home))?$", t)
    if m:
        path = _home_join(m.group(1).strip(), m.group(2))
        try:
            os.makedirs(path, exist_ok=True)
            return f"done adam ✅ folder {path}", True, "action"
        except Exception as e:
            return f"couldn't make folder adam 😭 {e}", False, "chat"
    m = re.match(r"(?:create|make|write|new)\s+(?:a\s+)?note\s+"
                 r"(?:called\s+|named\s+)?(.+?)(?:\s+(?:saying|with text|"
                 r"that says|:)\s+(.+))?$", raw, re.I)
    if m and "note" in t:
        name = m.group(1).strip()
        if not name.lower().endswith(".txt"):
            name += ".txt"
        path = _home_join(name, "documents") \
            if "/" not in name else _expand_path(name)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write((m.group(2) or "") + "\n")
            return f"done adam ✅ note saved: {path}", True, "action"
        except Exception as e:
            return f"couldn't save note adam 😭 {e}", False, "chat"
    m = re.match(r"(?:create|make|new)\s+(?:a\s+)?file\s+(.+?)"
                 r"(?:\s+(?:in|on)\s+(downloads|desktop|documents|home))?$",
                 t)
    if m:
        path = _home_join(m.group(1).strip(), m.group(2))
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            open(path, "a").close()
            return f"done adam ✅ file {path}", True, "action"
        except Exception as e:
            return f"couldn't make file adam 😭 {e}", False, "chat"
    m = re.match(r"write\s+(.+?)\s+(?:in|to|into)\s+(\S+)$", raw, re.I)
    if m:
        path = _expand_path(m.group(2))
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "a") as f:
                f.write(m.group(1) + "\n")
            return f"done adam ✅ wrote it in {path}", True, "action"
        except Exception as e:
            return f"couldn't write adam 😭 {e}", False, "chat"

    # ---- rename / move / copy (explicit paths)
    m = re.match(r"rename\s+(.+?)\s+to\s+(.+)$", _raw_cmd(raw), re.I)
    if m:
        src = _expand_path(m.group(1))
        dst = m.group(2).strip()
        dst = os.path.join(os.path.dirname(src), dst) \
            if "/" not in dst and not dst.startswith("~") \
            else _expand_path(dst)
        try:
            os.rename(src, dst)
            return f"done adam ✅ renamed to {dst}", True, "action"
        except Exception as e:
            return f"rename failed adam 😭 {e}", False, "chat"
    m = re.match(r"(move|copy)\s+(.+?)\s+to\s+(.+)$", _raw_cmd(raw), re.I)
    if m:
        src, dst = _expand_path(m.group(2)), _expand_path(m.group(3))
        if os.path.isdir(dst):
            dst = os.path.join(dst, os.path.basename(src))
        try:
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            if m.group(1).lower() == "move":
                shutil.move(src, dst)
            elif os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
            return f"done adam ✅ {m.group(1).lower()}d to {dst}", True, "action"
        except Exception as e:
            return f"{m.group(1).lower()} failed adam 😭 {e}", False, "chat"
    m = re.match(r"(?:delete|trash)\s+(?:file\s+|folder\s+)?(\S+)$",
                 _raw_cmd(raw), re.I)
    if m and ("/" in m.group(1) or "." in m.group(1)):
        path = _expand_path(m.group(1))
        if runner.which("gio"):
            rc, out = runner.capture(["gio", "trash", path])
            if rc == 0:
                return f"done adam ✅ {path} in trash", True, "action"
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
            return f"done adam ✅ deleted {path}", True, "action"
        except Exception as e:
            return f"delete failed adam 😭 {e}", False, "chat"

    # ---- zip / unzip
    m = re.match(r"zip\s+(.+)$", _raw_cmd(raw), re.I)
    if m:
        src = _expand_path(m.group(1))
        dest = src.rstrip("/") + ".zip"
        if progress:
            progress("zipping adam…")
        if runner.which("zip"):
            rc, out = runner.run(
                ["zip", "-r", dest, os.path.basename(src.rstrip("/"))],
                timeout=600) if False else (1, "")
            # run from parent dir so paths inside zip are clean
            try:
                r = subprocess.run(
                    ["zip", "-r", dest, os.path.basename(src.rstrip("/"))],
                    cwd=os.path.dirname(src.rstrip("/")) or "/",
                    capture_output=True, text=True, timeout=600)
                rc, out = r.returncode, (r.stdout or r.stderr or "")
            except Exception as e:
                rc, out = 1, str(e)
        else:
            try:
                shutil.make_archive(src.rstrip("/"), "zip",
                                    os.path.dirname(src.rstrip("/")) or "/",
                                    os.path.basename(src.rstrip("/")))
                rc, out = 0, ""
            except Exception as e:
                rc, out = 1, str(e)
        if rc == 0:
            return f"done adam ✅ {dest}", True, "action"
        return f"zip failed adam 😭 {(out or '')[-140:]}", False, "chat"
    m = re.match(r"(?:unzip|extract)\s+(\S+)(?:\s+(?:to|in)\s+(\S+))?$",
                 _raw_cmd(raw), re.I)
    if m:
        src = _expand_path(m.group(1))
        dest = _expand_path(m.group(2)) if m.group(2) else \
            os.path.splitext(src)[0]
        if progress:
            progress("unzipping adam…")
        try:
            shutil.unpack_archive(src, dest)
            return f"done adam ✅ extracted to {dest}", True, "action"
        except Exception as e:
            return f"unzip failed adam 😭 {e}", False, "chat"

    # ---- clean trash
    if re.search(r"\b(empty|clean|clear)\b.*\btrash\b|\btrash\b.*\b(empty|clean)\b", t):
        if runner.which("gio"):
            rc, out = runner.capture(["gio", "trash", "--empty"],
                                     timeout=30)
            if rc == 0:
                return "done adam ✅ trash empty", True, "action"
        trash = os.path.expanduser("~/.local/share/Trash")
        try:
            for sub in ("files", "info"):
                d = os.path.join(trash, sub)
                if os.path.isdir(d):
                    for n in os.listdir(d):
                        p = os.path.join(d, n)
                        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            return "done adam ✅ trash empty", True, "action"
        except Exception as e:
            return f"trash clean failed adam 😭 {e}", False, "chat"

    # ---- restart / kill
    m = re.match(r"restart\s+(.+)$", t)
    if m and not re.search(r"\b(pc|computer|ubuntu|system)\b", t):
        name = _clean_app_name(m.group(1))
        _close_app(name, runner)
        time.sleep(0.6)
        reply, did = _open_app(name, runner)
        return (f"done adam ✅ restarted {name}" if did else reply), \
            did, "action" if did else "chat"
    m = re.match(r"kill\s+(?:process\s+)?(.+)$", t)
    if m:
        name = _clean_app_name(m.group(1))
        if name in ("pixel cat", "yourself", "cat", "sshd", "systemd",
                    "init"):
            return "no adam, not that one 🐱", False, "chat"
        reply, did = _close_app(name, runner)
        return reply, did, "action" if did else "chat"

    # ---- wifi / bluetooth / brightness / wallpaper
    m = re.search(r"\b(wifi|wi-fi|bluetooth)\b.*\b(on|off)\b|"
                  r"\b(turn|switch)\s+(on|off)\s+(wifi|wi-fi|bluetooth)\b", t)
    if m:
        what = m.group(1) or m.group(5)
        on = (m.group(2) or m.group(4)) == "on"
        if "wifi" in what or "wi-fi" in what:
            if runner.which("nmcli"):
                rc, out = runner.capture(
                    ["nmcli", "radio", "wifi", "on" if on else "off"])
                if rc == 0:
                    return f"done adam ✅ wifi {'on' if on else 'off'}", \
                        True, "action"
            return "wifi control not found adam", False, "chat"
        if runner.which("bluetoothctl"):
            rc, out = runner.capture(
                ["bluetoothctl", "power", "on" if on else "off"],
                timeout=15)
            if rc == 0:
                return (f"done adam ✅ bluetooth "
                        f"{'on' if on else 'off'}"), True, "action"
        if runner.which("rfkill"):
            rc, out = runner.capture(
                ["rfkill", "unblock" if on else "block", "bluetooth"])
            if rc == 0:
                return (f"done adam ✅ bluetooth "
                        f"{'on' if on else 'off'}"), True, "action"
        return "bluetooth control not found adam", False, "chat"
    if re.search(r"\bbrightness\b", t):
        arg = None
        mm = re.search(r"brightness\s+(?:to\s+)?(\d{1,3})\s*%?", t)
        if mm:
            arg = f"{max(1, min(100, int(mm.group(1))))}%"
        elif re.search(r"\b(up|brighter|more)\b", t):
            arg = "+10%"
        elif re.search(r"\b(down|darker|less)\b", t):
            arg = "10%-"
        if arg and runner.which("brightnessctl"):
            rc, out = runner.capture(["brightnessctl", "set", arg])
            if rc == 0:
                return f"done adam ✅ brightness {arg}", True, "action"
        return ("brightness control not found here adam "
                "(PS4 HDMI has none)"), False, "chat"
    m = re.match(r"(?:set\s+)?wallpaper\s*(?:to\s+)?(\S.*)?$",
                 _raw_cmd(raw), re.I)
    if m and "wallpaper" in t:
        target = (m.group(1) or "").strip()
        if target.startswith("http"):
            dest = os.path.expanduser("~/Pictures/wallpaper.jpg")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if runner.which("curl"):
                runner.run(["curl", "-L", "--fail", "-o", dest, target],
                           timeout=120)
            target = dest
        path = _expand_path(target) if target else None
        if not path or not os.path.isfile(path):
            pics = sorted(glob.glob(os.path.expanduser(
                "~/Pictures/*.[jp][pn]g")), key=os.path.getmtime)
            path = pics[-1] if pics else None
        if not path:
            return "which picture adam? give me a path or link", False, "chat"
        done = False
        if runner.which("xfconf-query"):
            rc, out = runner.capture(["xfconf-query", "-c",
                                      "xfce4-desktop", "-l"])
            for prop in out.splitlines():
                if "last-image" in prop:
                    r2, _ = runner.capture(
                        ["xfconf-query", "-c", "xfce4-desktop", "-p",
                         prop.strip(), "-s", path])
                    done = done or r2 == 0
        if runner.which("gsettings"):
            rc, _ = runner.capture(
                ["gsettings", "set", "org.gnome.desktop.background",
                 "picture-uri", "file://" + path])
            done = done or rc == 0
        if done:
            return "done adam ✅ wallpaper changed", True, "action"
        return "couldn't set wallpaper here adam", False, "chat"

    # ---- play music / song, pause
    if re.search(r"\b(pause|stop)\b.*\b(music|song)\b", t) or \
            t in ("pause", "stop music"):
        if runner.which("playerctl"):
            runner.capture(["playerctl", "pause"])
        if runner.which("pkill"):
            runner.capture(["pkill", "-x", "mpv"])
        return "done adam ✅ music paused", True, "action"
    m = re.match(r"play\s+(?:music\s+|song\s+|me\s+)?(.+)$", t)
    if m and "pomodoro" not in t and not re.search(
            r"\b(game|games|steam|sonic|roblox|minecraft)\b", t):
        query = m.group(1).strip()
        if query in ("music", "a song", "something", ""):
            if runner.which("playerctl"):
                rc, _ = runner.capture(["playerctl", "play"])
                if rc == 0:
                    return "done adam ✅ music playing 🎵", True, "action"
            query = "lofi hip hop"
        if runner.which("mpv"):
            runner.popen(["mpv", "--no-video",
                          f"ytdl://ytsearch1:{query}"])
            return f"done adam ✅ playing {query} 🎵", True, "action"
        reply, did = _open_url(
            "https://www.youtube.com/results?search_query=" +
            urllib.parse.quote_plus(query), runner, f"youtube: {query}")
        return reply, did, "action" if did else "chat"

    # ---- search the web
    m = re.match(r"(?:search|google|look up|find)\s+(?:for\s+)?(.+)$", t)
    if m and not re.search(r"\b(file|folder)\b", t):
        q = m.group(1).strip()
        reply, did = _open_url(
            "https://www.google.com/search?q=" +
            urllib.parse.quote_plus(q), runner, f"search: {q}")
        return reply, did, "action" if did else "chat"

    # ---- system info: cpu / temp
    if re.search(r"\b(temperature|temp|how hot)\b", t):
        for f in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
            try:
                v = int(open(f).read().strip()) / 1000.0
                return f"temp {v:.0f}°C adam 🌡️", True, "chat"
            except Exception:
                pass
        if runner.which("sensors"):
            rc, out = runner.capture(["sensors"])
            if out:
                return out[:400], True, "chat"
        return "no temp sensor readable here adam", False, "chat"
    if re.search(r"\bcpu\b", t):
        try:
            load = os.getloadavg()
            return (f"CPU load adam: {load[0]:.2f} / {load[1]:.2f} / "
                    f"{load[2]:.2f} (1/5/15 min)"), True, "chat"
        except Exception:
            return "couldn't read CPU adam", False, "chat"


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
                    "Here I can also DO things for you, just ask."), True, "chat"
        return ("I do things adam, just ask, no permission popups:\n"
                "• install discord and launch it · uninstall vlc\n"
                "• update discord · update everything\n"
                "• open / close / restart terminal, steam, browser…\n"
                "• download <link> · git clone owner/repo\n"
                "• create folder games in Downloads\n"
                "• create note todo saying buy milk\n"
                "• move / rename / copy / zip / unzip files\n"
                "• search cute cats · open youtube.com\n"
                "• play calm down rema · pause music\n"
                "• volume / brightness · wifi off · bluetooth on\n"
                "• set wallpaper <picture> · screenshot · lock screen\n"
                "• kill steam · clean trash · pip install requests\n"
                "• run neofetch · type ls in terminal\n"
                "• time · disk · ram · cpu · temp · battery\n"
                "• feed / play / pet · start pomodoro · whats 12*7"), \
            True, "chat"

    # conversation (Kotlin replies + a bit more)
    if re.search(r"^(hi|hello|hey|yo|hallo|selam)\b", t):
        return "yo adam! what you need?", True, "chat"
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
    if re.search(r"\bhow are you\b", t):
        return "purring and ready adam 🖤 how are you?", True, "pet"
    if re.search(r"\b(joke|funny)\b", t):
        return random.choice(JOKES), True, "chat"
    if re.search(r"\b(fact|interesting)\b", t):
        return random.choice(FACTS), True, "chat"
    if re.search(r"\b(weather|rain|sunny|temperature outside)\b", t):
        return ("I can't see the weather from inside the cat window adam. "
                "say 'open google' and check there, or ask me in Muse chat"), True, "chat"
    m = re.match(r"(?:how do you spell|spell)\s+(\w+)$", t)
    if m:
        w = m.group(1)
        return f"{w}: {'-'.join(w.upper())} adam", True, "chat"
    m = re.match(r"(?:reverse|backwards?)\s+(.+)$", t)
    if m:
        return f"{m.group(1)[::-1]} adam", True, "chat"
    if re.search(r"\b(where are you|are you (real|alive|an ai))\b", t):
        return ("I'm chad living in this cat window on your Ubuntu 🐱 "
                "I do actions here, big thinking in our Muse chat"), True, "chat"
    if re.search(r"\b(how old are you|your age)\b", t):
        return f"born today adam, Pixel Cat v{VERSION} 🐱", True, "chat"
    # unknown: best effort before giving up — app named in the sentence?
    for known in list(APP_CANDIDATES) + list(KNOWN_INSTALLS):
        if re.search(r"\b" + re.escape(known) + r"\b", t) and \
                re.search(r"\b(open|launch|start|show|go|want|need)\b", t):
            reply, did = _open_app(known, runner)
            if did:
                return reply, True, "action"
    # a bare command that exists on PATH? run it
    words = t.split()
    if 1 <= len(words) <= 3 and runner.which(words[0]) and \
            words[0] not in ("rm", "sudo", "sh", "bash", "dd", "mkfs"):
        running, out = runner.run_shell(raw.strip())
        if running:
            return f"done adam — `{raw.strip()}` is running", True, "action"
        if out:
            return f"done adam:\n{out[:600]}", True, "action"
        return f"done adam — ran `{raw.strip()}`", True, "action"
    # optional local LLM (only if already installed, never downloads)
    ollama_reply = _ollama_reply(raw, runner)
    if ollama_reply:
        return ollama_reply, True, "chat"
    # unknown question: be honest, no canned loop
    if raw.strip().endswith("?") or re.match(
            r"(what|why|how|when|where|who|which|can|could|do|does|is|are|will|should)\b", t):
        return ("I don't know that one yet adam 🐱 my brain here is local, "
                "and I answer properly. Here I DO things: install apps, "
                "open/close, files, music, maths — "
                "say 'what can you do'"), False, "chat"
    return "hmm adam, I didn't get that one 🐱 say it another way?", \
        False, "chat"


# CLI action hook (also used to test on Ubuntu): pixelcat --do "open terminal"
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] in ("--do", "--action"):
    reply, did, _kind = execute_action(
        " ".join(sys.argv[2:]),
        progress=lambda msg: print(msg, flush=True))
    print(reply)
    sys.exit(0 if did else 1)
if __name__ == "__main__" and "--version" in sys.argv:
    print("Pixel Cat", VERSION)
    sys.exit(0)

# ---------------------------------------------------------------- Qt app
from PyQt5.QtCore import Qt, QTimer, QRect, QPoint, QRectF, QUrl, pyqtSignal
from PyQt5.QtGui import (QPainter, QColor, QFont, QPixmap, QTransform,
                         QBrush, QRadialGradient, QPen)
from PyQt5.QtWidgets import (QApplication, QWidget, QMenu, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QFrame, QScrollArea, QSizePolicy )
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



def asset_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.join(here, "assets"), "/usr/share/pixelcat/assets",
              os.path.expanduser("~/.local/share/pixelcat/assets")):
        if os.path.isfile(os.path.join(d, "walk.png")):
            return d
    return None


class ChatWindow(QWidget):
    """Kotlin ChadChatScreen, Material 3 dark, no browser button."""
    progress_msg = pyqtSignal(str)
    action_done = pyqtSignal(str, bool, str)

    def __init__(self, cat):
        super().__init__()
        self.cat = cat
        self.controller = CatController()
        self.setWindowTitle("Pixel Cat chat")
        self.setWindowFlags(Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(400, 564)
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
          QPushButton#tab{{background:{BUBBLE};color:{MUTED};border:none;
                           border-radius:20px;padding:10px 16px;
                           font-size:15px;font-weight:bold}}
          QPushButton#tab:checked{{background:{MINE};color:white}}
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

        # ONE cat only: jump/cheer animate the desktop sprite cat
        self.controller.on_jump = lambda: self.cat.set_anim("jump", 1.2)
        self.controller.on_cheer = lambda: (self.cat.set_anim("jump", 1.2),
                                            self.cat.spawn_hearts(4))
        self.busy = False
        self.progress_msg.connect(
            lambda msg: self.add_bubble(msg, mine=False))
        self.action_done.connect(self._finish_action)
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

        if is_long_action(text):
            if self.busy:
                self.add_bubble("still working on the last one adam, "
                                "wait a bit 🐱", mine=False)
                return
            self.busy = True
            # install/download/update/... in a thread, UI stays alive,
            # progress bubbles in chat, no permission popups
            self.add_bubble("on it adam… 🐱", mine=False)

            def work():
                try:
                    answer, did, kind = execute_action(
                        text,
                        progress=lambda m: self.progress_msg.emit(m))
                except Exception as e:
                    answer, did, kind = f"that broke adam 😭 {e}", \
                        False, "chat"
                self.action_done.emit(answer, did, kind)
            threading.Thread(target=work, daemon=True).start()
            return

        def reply():
            answer, did, kind = execute_action(text)
            self._finish_action(answer, did, kind)
        QTimer.singleShot(450, reply)

    def _finish_action(self, answer, did, kind):
        self.busy = False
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
    """Desktop cat: Kotlin pixel-drawn cat, big. ONE cat total."""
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
                                H - 125 + random.randint(-8, 8), now])

    def pet(self, quiet=False):
        self.spawn_hearts(); self.bump_mood()
        if not quiet:
            self.say("purr purr", 3)

    def feed(self):
        self.spawn_hearts(7); self.bump_mood()
        self.set_anim("jump", 1.4); self.say("yum yum, thank you adam", 4)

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
        y = max(scr.top() + 8, self.y() - 580)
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

    def paintEvent(self, _):
        """Kotlin-style cat, big: black body, white square eyes, pink
        nose, whiskers, tail. Animations in the same style."""
        now = time.time()
        p = QPainter(self)
        sleeping = now - self.last_activity > IDLE_SLEEP
        typing = now - self.last_key < 0.45
        anim = self.anim if now < self.anim_until else "idle"
        ms = self.tick * 110
        legs, dy, sx, sy = 0, int(2 * math.sin(self.tick / 7.0)), 1.0, 1.0
        eyes = "blink" if sleeping or ms % 3800 < 150 else "open"
        if typing:
            legs = 1 + (self.tick // 2) % 2
            dy = -abs(int(3 * math.sin(self.tick / 1.5)))
        elif anim == "walk":
            legs = 1 + (self.tick // 2) % 2
            dy = -abs(int(4 * math.sin(self.tick / 2.0)))
        elif anim == "jump":
            eyes = "happy"
            dy = -int(30 * abs(math.sin(self.tick / 3.0)))
        elif anim == "stretch":
            sx, sy, dy = 1.22, 0.78, 0
        elif anim == "toilet":
            eyes = "open"
        if self.hearts:
            eyes = "happy"
        tail = TAIL_ORDER[(ms // 260) % 4]
        cat_h = CAT_W * 16 / 22
        x = (W - CAT_W) // 2
        y = H - cat_h - 14 + dy
        p.save()
        if self.drag is not None:
            p.translate(W // 2, H // 2)
            p.rotate(6 * math.sin(self.tick / 1.6))
            p.translate(-W // 2, -H // 2)
        # transparent background only, no glow circle (Adam v2.3, kept v2.4)
        # face mouse / walk direction
        cur = self.cursor().pos()
        ctr = self.mapToGlobal(self.rect().center())
        face_right = (self.walk_dir > 0 if anim == "walk"
                      else cur.x() > ctr.x() + 40)
        p.translate(W / 2, H - 14)
        p.scale((-sx if face_right else sx), sy)
        p.translate(-W / 2, -(H - 14))
        draw_pixel_cat(p, QRectF(x, y, CAT_W, cat_h),
                       eyes=eyes, legs=legs, tail=tail)
        p.restore()
        if typing:  # two grey keys under her paws
            p.setPen(Qt.NoPen)
            for i, kx in enumerate((W // 2 - 52, W // 2 + 8)):
                pressed = (self.tick // 2) % 2 == i
                p.setBrush(QColor("#9aa0aa" if pressed else "#c9ced6"))
                p.drawRoundedRect(QRectF(kx, H - 20 + (3 if pressed else 0),
                                         44, 15), 4, 4)
        if anim == "toilet":  # toilet roll, unrolling
            unroll = 26 + 18 * abs(math.sin(self.tick / 4.0))
            p.setPen(Qt.NoPen); p.setBrush(QColor("#f2f2f2"))
            p.drawRoundedRect(QRectF(18, H - 78, 34, 44), 8, 8)
            p.drawRect(QRectF(24, H - 40, 22, unroll))
            p.setBrush(QColor("#b9bec7"))
            p.drawEllipse(QRectF(29, H - 68, 12, 14))
        p.setPen(QColor("#ff7fa5"))
        p.setFont(QFont("sans-serif", 16, QFont.Bold))
        for hx, hy, born in self.hearts:
            p.drawText(hx, int(hy - (now - born) * 34), "♥")
        if sleeping:
            p.setPen(QColor("white"))
            p.setFont(QFont("monospace", 14, QFont.Bold))
            off = (self.tick // 6) % 3
            p.drawText(W - 46, 56 - off * 7, "z" * (off + 1))
        text = ""
        if now < self.msg_until:
            text = self.msg
        elif self.pomo:
            left = int(self.pomo_end - now)
            text = f"{'Work' if self.pomo == 'work' else 'Break'} " \
                   f"{left // 60:02d}:{left % 60:02d}"
        if text:
            p.setFont(QFont("sans-serif", 10, QFont.Bold))
            r = QRect(8, 4, W - 16, 32)
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 238))
            p.drawRoundedRect(r, 15, 15)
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
