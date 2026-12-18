#!/usr/bin/env python3
"""Pixel Cat: a desktop pet for Linux (X11 works best).

Run: pixelcat  (or: python3 pixelcat.py)
Right-click the cat for color, pattern, Pomodoro and quit. Drag with left click.
pynput is optional: without it the cat still runs (drag, menu, Pomodoro),
it just won't react to typing/scrolling or sleep on idle.
"""
import json, math, os, sys, time
from PyQt5.QtCore import Qt, QTimer, QRect
from PyQt5.QtGui import QPainter, QColor, QFont
from PyQt5.QtWidgets import QApplication, QWidget, QMenu, QColorDialog
try:
    from pynput import keyboard, mouse
except Exception:
    keyboard = mouse = None

CFG = os.path.expanduser("~/.config/pixelcat.json")
S = 8                      # pixel scale
W, H = 16 * S + 48, 16 * S + 64

SPRITE = [
    "................",
    "..##........##..",
    "..###......###..",
    "..############..",
    ".##############.",
    ".##############.",
    ".##############.",
    ".##############.",
    ".##############.",
    "..############..",
    "...##########...",
    "..############..",
    "..############..",
    ".##############.",
    ".##############.",
    "..##..####..##..",
]
CELLS = {(r, c) for r, row in enumerate(SPRITE) for c, ch in enumerate(row) if ch == "#"}

PATTERNS = ["solid", "tabby", "tuxedo", "spots"]
IDLE_SLEEP = 60            # seconds until the cat naps
STRETCH_EVERY = 45 * 60    # stretch reminder interval
WORK, BREAK = 25 * 60, 5 * 60


class Cat(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(W, H)
        # Default matches Adam's black-cat icon: charcoal + mint spots.
        self.color, self.pattern = QColor("#2b2b30"), "spots"
        self.load()
        now = time.time()
        self.last_key = self.last_scroll = 0
        self.last_activity = self.last_stretch = now
        self.msg, self.msg_until = "", 0
        self.pomo, self.pomo_end = None, 0
        self.drag = None
        self.tick = 0

        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.right() - W - 40, scr.bottom() - H - 20)

        if keyboard is not None and mouse is not None:
            try:
                keyboard.Listener(on_press=self.on_key, daemon=True).start()
                mouse.Listener(on_scroll=self.on_scroll, on_move=self.on_move,
                               on_click=self.on_move, daemon=True).start()
            except Exception:
                pass  # no global input hooks (e.g. Wayland) - cat still works
        t = QTimer(self); t.timeout.connect(self.update_state); t.start(120)

    # ---- config ----
    def load(self):
        try:
            d = json.load(open(CFG))
            self.color, self.pattern = QColor(d["color"]), d["pattern"]
        except Exception:
            pass

    def save(self):
        os.makedirs(os.path.dirname(CFG), exist_ok=True)
        json.dump({"color": self.color.name(), "pattern": self.pattern}, open(CFG, "w"))

    # ---- input hooks (run in listener threads) ----
    def on_key(self, *_):
        self.last_key = self.last_activity = time.time()

    def on_scroll(self, *_):
        self.last_scroll = self.last_activity = time.time()

    def on_move(self, *_):
        self.last_activity = time.time()

    # ---- logic ----
    def say(self, text, secs=8):
        self.msg, self.msg_until = text, time.time() + secs

    def update_state(self):
        now = time.time()
        self.tick += 1
        if now - self.last_stretch > STRETCH_EVERY:
            self.last_stretch = now
            self.say("Time to stretch!", 12)
        if self.pomo and now >= self.pomo_end:
            if self.pomo == "work":
                self.pomo, self.pomo_end = "break", now + BREAK
                self.say("Break time! Rest.", 10)
            else:
                self.pomo, self.pomo_end = "work", now + WORK
                self.say("Back to work!", 10)
        self.update()

    def start_pomo(self):
        self.pomo, self.pomo_end = "work", time.time() + WORK
        self.say("Focus for 25 min!")

    def stop_pomo(self):
        self.pomo = None
        self.say("Timer stopped.", 3)

    # ---- drawing ----
    def fill_for(self, r, c):
        base, dark = QColor(self.color), self.color.darker(140)
        p = self.pattern
        if p == "tabby" and ((r in (3, 4) and c in (7, 8)) or (r == 8 and c in (1, 14))
                             or (r in (12, 13) and c in (1, 14))):
            return dark
        if p == "tuxedo" and ((8 <= r <= 10 and 5 <= c <= 10) or (r >= 12 and 5 <= c <= 10)):
            return QColor("#f5f5f5")
        if p == "spots" and (r, c) in {(11, 4), (12, 11), (4, 12), (13, 3), (4, 3)}:
            # mint spots on a dark cat (matches the icon), dark spots on a light cat
            return QColor("#7fe3c0") if base.lightness() < 90 else dark
        return base

    def paintEvent(self, _):
        now = time.time()
        p = QPainter(self)
        sleeping = now - self.last_activity > IDLE_SLEEP
        typing = now - self.last_key < 0.4
        scrolling = now - self.last_scroll < 0.6
        stretching = now < self.msg_until and "stretch" in self.msg.lower()

        ox, base_y = (W - 16 * S) // 2, H - 6
        sy = 1 + 0.02 * math.sin(self.tick / (14 if sleeping else 6))
        if stretching:
            sy = 1.2 + 0.05 * math.sin(self.tick / 3)
        p.save()
        p.translate(ox, base_y)
        p.scale(1, sy)
        p.translate(0, -16 * S)

        def cell(r, c, col):
            p.fillRect(c * S, r * S, S, S, col)

        paw_up = (self.tick // 2) % 2 if typing else None
        cells = set(CELLS)
        if paw_up == 0:
            cells -= {(15, 2), (15, 3)}
        elif paw_up == 1:
            cells -= {(15, 12), (15, 13)}

        # pale mint outline for a dark cat so it pops on dark desktops
        outline = QColor("#b8f1dd") if self.color.lightness() < 90 else QColor("#1b1b1b")
        for (r, c) in cells:
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (r + dr, c + dc)
                if n not in cells:
                    cell(n[0], n[1], outline)
        for (r, c) in cells:
            cell(r, c, self.fill_for(r, c))

        # eyes
        if sleeping:
            for c in (4, 5, 10, 11):
                cell(7, c, outline)
        else:
            cur = self.cursor().pos()
            ctr = self.mapToGlobal(self.rect().center())
            px = 1 if cur.x() > ctr.x() + 30 else 0
            py = 1 if (cur.y() > ctr.y() + 30 or typing) else 0
            for ex in (4, 10):
                for dr in (0, 1):
                    for dc in (0, 1):
                        cell(6 + dr, ex + dc, QColor("white"))
                cell(6 + py, ex + px, outline)
                if scrolling:
                    cell(6 + (self.tick // 2) % 2, ex + px, outline)
        cell(8, 7, QColor("#ff8fa3"))
        cell(8, 8, QColor("#ff8fa3"))
        p.restore()

        # sleeping zzz
        if sleeping:
            p.setPen(QColor("white"))
            p.setFont(QFont("monospace", 12, QFont.Bold))
            off = (self.tick // 6) % 3
            p.drawText(ox + 16 * S - 10, base_y - 16 * S - off * 6, "z" * (off + 1))

        # bubble text
        text = ""
        if now < self.msg_until:
            text = self.msg
        elif self.pomo:
            left = int(self.pomo_end - now)
            text = f"{'Work' if self.pomo == 'work' else 'Break'} {left // 60:02d}:{left % 60:02d}"
        if text:
            p.setFont(QFont("monospace", 9, QFont.Bold))
            r = QRect(2, 2, W - 4, 26)
            p.setPen(QColor("black"))
            p.setBrush(QColor("white"))
            p.drawRoundedRect(r, 6, 6)
            p.drawText(r, Qt.AlignCenter, text)

    # ---- mouse / menu ----
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPos() - self.drag)

    def mouseReleaseEvent(self, _):
        self.drag = None

    def contextMenuEvent(self, e):
        m = QMenu(self)
        m.addAction("Pick color…", self.pick_color)
        pm = m.addMenu("Pattern")
        for name in PATTERNS:
            a = pm.addAction(name)
            a.setCheckable(True)
            a.setChecked(name == self.pattern)
            a.triggered.connect(lambda _, n=name: self.set_pattern(n))
        m.addSeparator()
        if self.pomo:
            m.addAction("Stop Pomodoro", self.stop_pomo)
        else:
            m.addAction("Start Pomodoro (25/5)", self.start_pomo)
        m.addAction("Stretch now!", lambda: self.say("Time to stretch!", 10))
        m.addSeparator()
        m.addAction("Quit", QApplication.quit)
        m.exec_(e.globalPos())

    def pick_color(self):
        c = QColorDialog.getColor(self.color, self, "Cat color")
        if c.isValid():
            self.color = c
            self.save()

    def set_pattern(self, n):
        self.pattern = n
        self.save()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    cat = Cat()
    cat.show()
    sys.exit(app.exec_())
