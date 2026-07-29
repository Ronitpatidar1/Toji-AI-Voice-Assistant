"""
TOJI ANIME HUD v2.0
Standalone anime-style interface with all features
Bigger, beautiful, and fully independent
"""

import sys
import os
import math
import random
import time
from datetime import datetime
from pathlib import Path

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLineEdit,
    QScrollArea, QVBoxLayout, QLabel, QFileDialog
)
from PyQt5.QtCore import Qt, QTimer, QPoint, pyqtSignal, QPointF, QRect, QRectF
from PyQt5.QtGui import (
    QPainter, QPen, QColor, QFont, QFontMetrics,
    QLinearGradient, QRadialGradient, QBrush,
    QPixmap, QPainterPath, QPolygonF
)

# Clamp QColor alpha values to valid range to avoid invalid alpha warnings.
_qt_qcolor_setAlpha_orig = QColor.setAlpha
def _qt_clamped_setAlpha(self, a):
    try:
        a = int(a)
    except Exception:
        a = 0
    if a < 0:
        a = 0
    elif a > 255:
        a = 255
    return _qt_qcolor_setAlpha_orig(self, a)

# Monkeypatch the method globally for this process.
QColor.setAlpha = _qt_clamped_setAlpha

# ── Anime color palette ────────────────────────────────────────────────────────
ANIME_COLORS = {
    'primary':    QColor(150, 100, 255),      # Deep purple
    'secondary':  QColor(100, 200, 255),      # Sky blue
    'accent':     QColor(255, 100, 200),      # Pink
    'success':    QColor(100, 255, 150),      # Mint
    'warning':    QColor(255, 180, 80),       # Orange
    'danger':     QColor(255, 80, 100),       # Red
    'dark':       QColor(20, 15, 40),         # Dark purple
    'light':      QColor(240, 240, 250),      # Off-white
}

STATUS_COLORS = {
    "STANDBY":    QColor(100, 200, 255),
    "LISTENING":  QColor(100, 255, 150),
    "THINKING":   QColor(255, 180, 80),
    "ANALYZING":  QColor(150, 100, 255),
    "SPEAKING":   QColor(255, 100, 200),
    "OFFLINE":    QColor(100, 100, 100),
}

ANIME_QUOTES = [
    "Time to fight with everything I've got.",
    "I'll always find a way.",
    "No hesitation. No regrets.",
    "This is my real power.",
    "I won't back down.",
    "Show me what you've got.",
    "Let's get to work.",
    "I'm just getting started.",
]

# ── Particle effect ────────────────────────────────────────────────────────────
class Particle:
    def __init__(self, w, h):
        self.reset(w, h)

    def reset(self, w, h):
        self.x  = random.uniform(0, w)
        self.y  = random.uniform(0, h)
        self.vx = random.uniform(-0.4, 0.4)
        self.vy = random.uniform(-0.8, -0.2)
        self.al = random.randint(40, 150)
        self.sz = random.uniform(1.2, 3.5)
        self.life = random.uniform(0.5, 1.0)

    def update(self, w, h, energy=1.0):
        self.x  += self.vx * energy
        self.y  += self.vy * energy
        self.al -= 1.0
        if self.y < -5 or self.al < 0:
            self.reset(w, h)
            self.y = h + 2


# ── Main Anime HUD ────────────────────────────────────────────────────────────
class AnimeHUD(QMainWindow):
    status_signal = pyqtSignal(str)
    text_signal = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("TOJI — ANIME HUD")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        W, H = 900, 1000
        self.W = W
        self.H = H
        self.setFixedSize(W, H)

        screen = QApplication.primaryScreen().geometry()
        self.move(screen.x() + screen.width() - W - 30,
                  screen.y() + 30)

        # State
        self._status = "STANDBY"
        self._cmd_text = ""
        self._response_text = ""
        self._quote_idx = 0
        self._drag_pos = None
        self._button_pressed = None
        self._corner_p = 0.0
        self._session_start = time.time()
        self._uptime_str = "00:00:00"

        # Anime style
        self._particles = [Particle(W, H) for _ in range(120)]
        self._glow_pulse = 0.0
        self._energy = 1.0

        # PDF features
        self._pdf_list_active = False
        self._pdf_list_files = []
        self._pdf_list_rows = []
        self._pdf_upload_rect = QRect(0, 0, 0, 0)
        self._pdf_list_button_pressed = None

        # Chat/response
        self._chat_log = []
        self._typing_buf = ""
        self._typing_idx = 0
        self._transcript = ""

        self._build_input()
        self._setup_timers()
        self._run_boot()

        self.status_signal.connect(self._on_status)
        self.text_signal.connect(self._on_text)

        self.setWindowOpacity(0)
        self._fs = 0
        self._ft = QTimer(self)
        self._ft.timeout.connect(self._do_fade)
        self._ft.start(16)

    # ── Input box ─────────────────────────────────────────────────────────
    def _build_input(self):
        self._input = QLineEdit(self)
        self._input.setPlaceholderText("TYPE YOUR COMMAND...")
        self._input.setGeometry(20, self.H - 60, self.W - 40, 40)
        self._input.setStyleSheet("""
            QLineEdit {
                background: rgba(20, 15, 40, 200);
                border: 2px solid rgba(150, 100, 255, 120);
                border-radius: 8px;
                color: #9564ff;
                font-family: 'Segoe UI', 'Arial';
                font-size: 13px;
                padding: 8px 12px;
                letter-spacing: 0.5px;
            }
            QLineEdit:focus {
                border: 2px solid rgba(150, 100, 255, 200);
                background: rgba(20, 15, 40, 220);
            }
        """)
        self._input.returnPressed.connect(self._on_type_input)

    def _on_type_input(self):
        txt = self._input.text().strip()
        if txt:
            self._add_chat("YOU", txt)
            self._cmd_text = txt
            self._input.clear()
            self.text_signal.emit(txt)

    # ── Timers ────────────────────────────────────────────────────────────
    def _setup_timers(self):
        self._at = QTimer(self)
        self._at.timeout.connect(self._anim_tick)
        self._at.start(28)

        self._ut = QTimer(self)
        self._ut.timeout.connect(self._uptime_tick)
        self._ut.start(1000)

        self._qt = QTimer(self)
        self._qt.timeout.connect(self._next_quote)
        self._qt.start(11000)

    def _anim_tick(self):
        for pt in self._particles:
            pt.update(self.W, self.H, self._energy)

        self._glow_pulse = (self._glow_pulse + 0.04) % (2 * math.pi)
        self._energy = max(1.0, self._energy - 0.03)
        self.update()

    def _uptime_tick(self):
        elapsed = int(time.time() - self._session_start)
        h = elapsed // 3600
        m = (elapsed % 3600) // 60
        s = elapsed % 60
        self._uptime_str = f"{h:02d}:{m:02d}:{s:02d}"

    def _next_quote(self):
        self._quote_idx = (self._quote_idx + 1) % len(ANIME_QUOTES)

    def _do_fade(self):
        self._fs += 1
        self.setWindowOpacity(min(1.0, self._fs / 25))
        if self._fs >= 25:
            self._ft.stop()

    # ── Boot sequence ─────────────────────────────────────────────────────
    def _run_boot(self):
        self._boot_lines = [
            "▶ ANIME HUD v2.0 BOOT",
            "▶ PARTICLE ENGINE     [OK]",
            "▶ ANIME RENDERER      [OK]",
            "▶ PDF SYSTEM          [OK]",
            "▶ CHAT ENGINE         [OK]",
            "▶ ALL SYSTEMS      [READY]",
            "▶ AWAITING COMMAND",
        ]
        self._boot_idx = 0
        self._bt = QTimer(self)
        self._bt.timeout.connect(self._boot_step)
        self._bt.start(200)

    def _boot_step(self):
        if self._boot_idx < len(self._boot_lines):
            self._boot_idx += 1
        else:
            self._bt.stop()

    # ── Signals ───────────────────────────────────────────────────────────
    def _on_status(self, s):
        self._status = s
        self._energy = 3.0 if s in ("LISTENING", "SPEAKING") else 1.5
        self.update()

    def _on_text(self, t):
        self._cmd_text = t if len(t) < 60 else t[:57] + "..."
        self._add_chat("YOU", t)
        self._start_typing(t)
        self.update()

    def _add_chat(self, speaker, text):
        self._chat_log.append((speaker, text, datetime.now().strftime("%H:%M")))
        if len(self._chat_log) > 8:
            self._chat_log.pop(0)

    def _start_typing(self, text):
        self._transcript = ""
        self._typing_buf = text
        self._typing_idx = 0
        if hasattr(self, '_type_timer'):
            self._type_timer.stop()
        self._type_timer = QTimer(self)
        self._type_timer.timeout.connect(self._type_step)
        self._type_timer.start(50)

    def _type_step(self):
        if self._typing_idx < len(self._typing_buf):
            self._transcript += self._typing_buf[self._typing_idx]
            self._typing_idx += 1
            self.update()
        else:
            self._type_timer.stop()

    # ── Paint ─────────────────────────────────────────────────────────────
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        self._draw_bg(p)
        self._draw_particles(p)
        self._draw_header(p)
        self._draw_status_panel(p)
        self._draw_response_panel(p)
        if self._pdf_list_active:
            self._draw_pdf_browser(p)
        self._draw_chat_panel(p)
        self._draw_footer(p)

        p.end()

    def _draw_bg(self, p):
        grad = QLinearGradient(0, 0, self.W, self.H)
        grad.setColorAt(0, ANIME_COLORS['dark'])
        grad.setColorAt(0.5, QColor(30, 20, 50))
        grad.setColorAt(1, ANIME_COLORS['dark'])
        p.fillRect(0, 0, self.W, self.H, grad)

        p.setBrush(QColor(0, 0, 0, 0))
        p.setPen(QPen(ANIME_COLORS['primary'], 2.0))
        p.drawRoundedRect(8, 8, self.W - 16, self.H - 16, 20, 20)

    def _draw_particles(self, p):
        for pt in self._particles:
            c = ANIME_COLORS['secondary']
            c.setAlpha(int(pt.al * 0.8))
            p.setBrush(c)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(pt.x, pt.y), pt.sz, pt.sz)

    def _draw_header(self, p):
        header_h = 80
        grad = QLinearGradient(0, 0, self.W, header_h)
        grad.setColorAt(0, ANIME_COLORS['primary'])
        grad.setColorAt(1, ANIME_COLORS['secondary'])
        grad_color = QColor(grad.colorAt(0.5))
        grad_color.setAlpha(20)
        p.fillRect(0, 0, self.W, header_h, grad_color)

        p.setFont(QFont("Arial", 32, QFont.Bold))
        p.setPen(ANIME_COLORS['primary'])
        p.drawText(20, 10, self.W - 40, 35, Qt.AlignVCenter, "TOJI")

        p.setFont(QFont("Segoe UI", 10))
        p.setPen(ANIME_COLORS['accent'])
        p.drawText(20, 45, self.W - 40, 20, Qt.AlignVCenter,
                   "Anime Personal AI Assistant")

        glow = int(30 + 20 * math.sin(self._glow_pulse))
        c = ANIME_COLORS['accent']
        c.setAlpha(glow)
        p.setBrush(c)
        p.setPen(Qt.NoPen)
        p.drawEllipse(self.W - 40, 20, 12, 12)

        p.setPen(QPen(ANIME_COLORS['secondary'], 1.0))
        p.drawLine(10, header_h, self.W - 10, header_h)

    def _draw_status_panel(self, p):
        sy = 100
        col = STATUS_COLORS.get(self._status, ANIME_COLORS['primary'])

        p.setBrush(QColor(col.red(), col.green(), col.blue(), 15))
        p.setPen(QPen(col, 1.5))
        p.drawRoundedRect(20, sy, self.W - 40, 50, 12, 12)

        p.setBrush(col)
        p.setPen(Qt.NoPen)
        p.drawEllipse(35, sy + 18, 14, 14)

        p.setFont(QFont("Arial", 14, QFont.Bold))
        p.setPen(col)
        p.drawText(60, sy, self.W - 120, 24, Qt.AlignVCenter,
                   f"STATUS: {self._status}")

        p.setFont(QFont("Segoe UI", 9))
        p.setPen(ANIME_COLORS['light'])
        p.drawText(60, sy + 24, self.W - 120, 20, Qt.AlignVCenter,
                   f"Session: {self._uptime_str}")

    def _draw_response_panel(self, p):
        ry = 170
        rh = 220

        p.setBrush(QColor(20, 15, 40, 180))
        p.setPen(QPen(ANIME_COLORS['secondary'], 2.0))
        p.drawRoundedRect(20, ry, self.W - 40, rh, 12, 12)

        p.setFont(QFont("Arial", 11, QFont.Bold))
        p.setPen(ANIME_COLORS['secondary'])
        p.drawText(30, ry + 12, self.W - 60, 18, Qt.AlignVCenter,
                   "◆ RESPONSE")

        p.setFont(QFont("Segoe UI", 10))
        p.setPen(ANIME_COLORS['light'])
        text_y = ry + 40
        if self._response_text:
            words = self._response_text.split()
            line = ""
            for word in words:
                test_line = line + (" " if line else "") + word
                fm = QFontMetrics(p.font())
                if fm.width(test_line) > self.W - 80:
                    p.drawText(30, text_y, self.W - 60, 16, Qt.AlignLeft, line)
                    text_y += 18
                    line = word
                else:
                    line = test_line
            if line:
                p.drawText(30, text_y, self.W - 60, 16, Qt.AlignLeft, line)
        else:
            p.setPen(ANIME_COLORS['accent'])
            p.drawText(30, ry + 100, self.W - 60, 20, Qt.AlignCenter,
                       "Waiting for input...")

    def _draw_pdf_browser(self, p):
        by = 410
        bh = 380

        p.setBrush(QColor(20, 15, 40, 220))
        p.setPen(QPen(ANIME_COLORS['accent'], 2.0))
        p.drawRoundedRect(20, by, self.W - 40, bh, 12, 12)

        p.setFont(QFont("Arial", 11, QFont.Bold))
        p.setPen(ANIME_COLORS['accent'])
        p.drawText(30, by + 12, self.W - 60, 18, Qt.AlignVCenter,
                   "◇ PDF FILE BROWSER")

        upload_rect = QRect(self.W - 150, by + 8, 120, 28)
        p.setBrush(ANIME_COLORS['success'])
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(upload_rect, 6, 6)
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        p.setPen(QColor(20, 15, 40))
        p.drawText(upload_rect, Qt.AlignCenter, "UPLOAD FILE")
        self._pdf_upload_rect = upload_rect

        p.setFont(QFont("Segoe UI", 8))
        p.setPen(ANIME_COLORS['light'])
        p.drawText(30, by + 45, self.W - 60, 14, Qt.AlignVCenter,
                   "Click a file to parse it or upload a new one")

        self._pdf_list_rows = []
        row_y = by + 65
        max_rows = 10
        for index, file_path in enumerate(self._pdf_list_files[:max_rows]):
            if row_y > by + bh - 30:
                break
            row_rect = QRect(28, row_y, self.W - 56, 28)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(150, 100, 255, 12))
            p.drawRoundedRect(row_rect, 6, 6)

            p.setFont(QFont("Segoe UI", 9))
            p.setPen(ANIME_COLORS['primary'])
            filename = Path(file_path).name
            if len(filename) > 60:
                filename = filename[:57] + "..."
            p.drawText(row_rect.adjusted(12, 0, -12, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       f"{index + 1}. {filename}")
            self._pdf_list_rows.append((row_rect, file_path))
            row_y += 32

        if len(self._pdf_list_files) > max_rows:
            p.setFont(QFont("Segoe UI", 8))
            p.setPen(ANIME_COLORS['warning'])
            p.drawText(30, by + bh - 20, self.W - 60, 12, Qt.AlignLeft,
                       f"And {len(self._pdf_list_files) - max_rows} more files...")

    def _draw_chat_panel(self, p):
        cy = 410
        ch = 300

        if not self._pdf_list_active:
            p.setBrush(QColor(20, 15, 40, 180))
            p.setPen(QPen(ANIME_COLORS['success'], 2.0))
            p.drawRoundedRect(20, cy, self.W - 40, ch, 12, 12)

            p.setFont(QFont("Arial", 11, QFont.Bold))
            p.setPen(ANIME_COLORS['success'])
            p.drawText(30, cy + 12, self.W - 60, 18, Qt.AlignVCenter,
                       "◈ CHAT HISTORY")

            p.setFont(QFont("Segoe UI", 9))
            log_y = cy + 35
            visible = self._chat_log[-6:]
            for speaker, text, ts in visible:
                if log_y > cy + ch - 20:
                    break
                if speaker == "YOU":
                    c = ANIME_COLORS['secondary']
                else:
                    c = ANIME_COLORS['accent']
                p.setPen(c)
                short = text if len(text) < 60 else text[:57] + "..."
                line = f"[{ts}] {speaker}: {short}"
                p.drawText(30, log_y, self.W - 60, 13, Qt.AlignVCenter, line)
                log_y += 18

    def _draw_footer(self, p):
        q = ANIME_QUOTES[self._quote_idx]
        qc = ANIME_COLORS['accent']
        qc.setAlpha(160)
        p.setPen(qc)
        p.setFont(QFont("Arial", 9))
        p.drawText(20, self.H - 75, self.W - 40, 14,
                   Qt.AlignCenter, f'"{q}"')

        p.setPen(QPen(ANIME_COLORS['primary'], 1.0))
        p.drawLine(20, self.H - 65, self.W - 20, self.H - 65)

    # ── PDF Features ──────────────────────────────────────────────────────
    def show_pdf_list(self, files):
        self._pdf_list_files = [str(f) for f in files]
        self._pdf_list_active = True
        self.update()

    def hide_pdf_list(self):
        self._pdf_list_active = False
        self._pdf_list_files = []
        self._pdf_list_rows = []
        self.update()

    def set_response(self, text):
        self._response_text = text
        self.update()

    def add_toji_response(self, text):
        self._add_chat("TOJI", text)
        self.set_response(text)
        self.update()

    def _open_pdf_upload(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select PDF file", str(Path.home()),
            "PDF Files (*.pdf)"
        )
        if file_path:
            self.add_toji_response(f"Loaded: {Path(file_path).name}\nPDF parsed and ready for queries.")

    # ── Mouse Events ──────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            pos = e.pos()
            
            if self._pdf_list_active:
                if self._pdf_upload_rect.contains(pos):
                    self._pdf_list_button_pressed = 'upload'
                    return
                for rect, file_path in self._pdf_list_rows:
                    if rect.contains(pos):
                        self._pdf_list_button_pressed = ('file', file_path)
                        return

            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        if self._pdf_list_button_pressed:
            pos = e.pos()
            if self._pdf_list_button_pressed == 'upload':
                if self._pdf_upload_rect.contains(pos):
                    self._open_pdf_upload()
            elif isinstance(self._pdf_list_button_pressed, tuple):
                _, file_path = self._pdf_list_button_pressed
                for rect, path in self._pdf_list_rows:
                    if rect.contains(pos) and path == file_path:
                        self.add_toji_response(f"Parsing: {Path(file_path).name}")
                        break
            self._pdf_list_button_pressed = None
            return

        self._drag_pos = None


# ── Standalone Preview ────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    hud = AnimeHUD()
    hud.show()

    def demo_status():
        states = ["STANDBY", "LISTENING", "THINKING", "SPEAKING"]
        idx = [0]

        def cycle():
            hud.status_signal.emit(states[idx[0] % len(states)])
            if idx[0] % 4 == 2:
                hud.set_response("Processing your request...\nAnalyzing the query and searching for relevant information...")
            elif idx[0] % 4 == 3:
                hud.add_toji_response("I found the answer you were looking for. Here's what I discovered about your topic.")
            idx[0] += 1

        timer = QTimer()
        timer.timeout.connect(cycle)
        timer.start(3500)

    def demo_pdf():
        files = [
            str(Path.home() / "Documents" / "sample1.pdf"),
            str(Path.home() / "Documents" / "sample2.pdf"),
            str(Path.home() / "Downloads" / "research.pdf"),
        ]
        hud.show_pdf_list(files)

    demo_status()

    print("""
╔════════════════════════════════════════════════╗
║     TOJI ANIME HUD v2.0 — STANDALONE MODE      ║
║                                                ║
║  Features:                                     ║
║  • Type commands in the input box              ║
║  • Status changes automatically                ║
║  • Say 'pdf' or 'browse files' to see PDFs     ║
║  • Drag the window to move it                  ║
║  • Click PDF files to select them              ║
║  • Use UPLOAD FILE button for custom PDFs      ║
║                                                ║
║  Anime-style design, bigger UI, all features   ║
║  Fully independent — safe to test!             ║
╚════════════════════════════════════════════════╝
""")

    sys.exit(app.exec_())
