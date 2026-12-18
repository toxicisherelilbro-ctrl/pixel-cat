#!/usr/bin/env python3
"""Pixel Cat v2: a small interactive desktop pet for Linux (X11 works best).

Click = pet, double-click = chat, drag = move, right-click = menu.
Hybrid chat: a local cat helper (offline tips/mood, honest label) plus a
"Chat with real chad" button that opens muse.ai in a small app window
(Adam signs in himself; the app never handles credentials).
pynput is optional: without it the cat still runs, it just won't react
to global typing/scrolling or sleep on idle.
"""
import json, math, os, random, shutil, subprocess, sys, time
from PyQt5.QtCore import Qt, QTimer, QRect, QPoint
from PyQt5.QtGui import QPainter, QColor, QFont, QPixmap, QTransform
from PyQt5.QtWidgets import (QApplication, QWidget, QMenu, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QTextEdit)
try:
    from pynput import keyboard, mouse
except Exception:
    keyboard = mouse = None

CFG = os.path.expanduser("~/.config/pixelcat.json")
W, H = 190, 185            # smaller than v1
CAT_W = 112                # sprite width on screen
IDLE_SLEEP = 90
STRETCH_EVERY = 45 * 60
WORK, BREAK = 25 * 60, 5 * 60
BUBBLES = ["you got this adam", "mrrp!", "hi adam", "drink water",
           "stretch a little?", "i believe in you", "purr purr"]
ASSET_NAMES = ["press-right-1", "press-right-2", "walk", "stretch",
               "jump-start", "jump", "toilet-paper-1", "toilet-paper-2"]


def asset_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.join(here, "assets"), "/usr/share/pixelcat/assets",
              os.path.expanduser("~/.local/share/pixelcat/assets")):
        if os.path.isfile(os.path.join(d, "walk.png")):
            return d
    return None


def helper_reply(text, mood):
    """Local cat helper: offline tips only, NOT real chad."""
    t = text.lower()
    if any(k in t for k in ("help", "fix", "error", "broken", "problem")):
        return ("cat helper here (offline). For real help tap "
                "'Chat with real chad' and send him a photo / the error.")
    if "pomodoro" in t or "focus" in t or "timer" in t:
        return "Right-click me -> Start Pomodoro. 25 min work, 5 min break."
    if "hungry" in t or "food" in t or "feed" in t:
        return "Tap Feed and I am happy. Also you eat something, adam."
    if "sad" in t or "tired" in t:
        return "Pet me, drink water, small break. You got this adam."
    if "hello" in t or "hi" in t or "yo" in t:
        return "yo adam! Click me to pet, double-click for chat."
    if "game" in t:
        return "Light games work best on PS4 Ubuntu. Sonic.EXE icon is there."
    return random.choice([
        "mrrp. Tap 'Chat with real chad' for the real brain.",
        "cat helper heard you. Feed / Play / Pet makes my mood go up.",
        "purr. For code or PS4 help, real chad button below."])


class ChatWindow(QWidget):
    def __init__(self, cat):
        super().__init__()
        self.cat = cat
        self.setWindowTitle("Pixel Cat chat")
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.Tool)
        self.resize(320, 420)
        self.setStyleSheet("""
          QWidget{background:#1d1b26;color:#e6e1f5;font-family:sans-serif}
          QLabel#title{font-size:17px;font-weight:bold}
          QLabel#sub{color:#b8b0d0;font-size:11px}
          QTextEdit{background:#292640;border:none;border-radius:18px;
                    padding:10px;font-size:13px}
          QLineEdit{background:#292640;border:none;border-radius:20px;
                    padding:10px 14px;font-size:13px;color:#e6e1f5}
          QPushButton{background:#3a3560;border:none;border-radius:20px;
                      padding:8px 14px;color:#e6e1f5;font-weight:bold}
          QPushButton:hover{background:#4a4480}
          QPushButton#chad{background:#7c6cf0;color:white;padding:11px}
          QPushButton#send{background:#7c6cf0;color:white}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14); lay.setSpacing(9)
        title = QLabel("chad / Pixel Cat chat"); title.setObjectName("title")
        self.mood = QLabel(); self.mood.setObjectName("sub")
        lay.addWidget(title); lay.addWidget(self.mood)
        self.log = QTextEdit(); self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)
        chips = QHBoxLayout()
        for name, fn in (("Feed", cat.feed), ("Play", cat.play),
                         ("Pet", cat.pet)):
            b = QPushButton(name); b.clicked.connect(fn); chips.addWidget(b)
        lay.addLayout(chips)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("can you help me with this")
        self.input.returnPressed.connect(self.send)
        send = QPushButton("Send"); send.setObjectName("send")
        send.clicked.connect(self.send)
        row.addWidget(self.input, 1); row.addWidget(send)
        lay.addLayout(row)
        chad = QPushButton("Chat with real chad 💙")
        chad.setObjectName("chad"); chad.clicked.connect(cat.open_real_chad)
        lay.addWidget(chad)
        note = QLabel("Local replies = cat helper (offline). "
                      "Real chad opens muse.ai, sign in yourself.")
        note.setObjectName("sub"); note.setWordWrap(True)
        lay.addWidget(note)
        self.say("cat", "yo adam, what you need?")
        self.refresh_mood()

    def refresh_mood(self):
        self.mood.setText("mood " + "♥" * max(1, min(5, self.cat.mood)))

    def say(self, who, text):
        self.log.append(f"<b>{who}:</b> {text}")

    def send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.say("adam", text)
        self.say("cat helper", helper_reply(text, self.cat.mood))
        self.cat.pet(quiet=True)


class Cat(QWidget):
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
        self.hearts = []          # [x, y, born]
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
        r = QTimer(self); r.timeout.connect(self.random_anim)
        r.start(20000)

    # config
    def load(self):
        try:
            self.mood = int(json.load(open(CFG)).get("mood", 3))
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(CFG), exist_ok=True)
            json.dump({"mood": self.mood, "version": 2}, open(CFG, "w"))
        except Exception:
            pass

    # global input (listener threads)
    def on_key(self, *_):
        self.last_key = self.last_activity = time.time()

    def on_scroll(self, *_):
        self.last_scroll = self.last_activity = time.time()

    def on_move(self, *_):
        self.last_activity = time.time()

    # actions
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
        x = min(self.x() - 90, scr.right() - 330)
        y = max(scr.top() + 8, self.y() - 435)
        self.chat.move(max(scr.left() + 8, x), y)
        self.chat.show(); self.chat.raise_(); self.chat.input.setFocus()

    def open_real_chad(self):
        self.say("opening real chad...", 4)
        try:
            if shutil.which("helium"):
                subprocess.Popen(["helium", "--app=https://muse.ai"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["xdg-open", "https://muse.ai"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        except Exception:
            self.say("open muse.ai in browser", 5)

    def start_pomo(self):
        self.pomo, self.pomo_end = "work", time.time() + WORK
        self.say("Focus for 25 min!", 6)

    def stop_pomo(self):
        self.pomo = None; self.say("Timer stopped.", 3)

    # logic + drawing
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
                phase = (self.anim_until - now)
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
            # face the mouse / walk direction (sprites face left)
            cur = self.cursor().pos(); ctr = self.mapToGlobal(self.rect().center())
            face_right = (self.walk_dir > 0 if self.anim == "walk"
                          and now < self.anim_until else cur.x() > ctr.x() + 40)
            if face_right:
                scaled = scaled.transformed(QTransform().scale(-1, 1))
            x = (W - scaled.width()) // 2
            y = H - scaled.height() - 8 + dy
            p.save()
            if self.drag is not None:      # wiggle while dragged
                p.translate(W // 2, H // 2)
                p.rotate(6 * math.sin(self.tick / 1.6))
                p.translate(-W // 2, -H // 2)
            # mint glow so black cat pops on dark desktop
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(120, 255, 210, 20))
            p.drawEllipse(x - 8, y - 6, scaled.width() + 16,
                          scaled.height() + 12)
            p.drawPixmap(x, y, scaled)
            p.restore()
        # hearts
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

    # mouse / menu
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
                self.pet()               # click = pet

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.open_chat()

    def contextMenuEvent(self, e):
        m = QMenu(self)
        m.setStyleSheet("QMenu{background:#292640;color:#e6e1f5;"
                        "border-radius:14px;padding:6px}"
                        "QMenu::item{padding:8px 16px;border-radius:10px}"
                        "QMenu::item:selected{background:#4a4480}")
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
    sys.exit(app.exec_())
