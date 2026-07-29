"""
TOJI — ULTIMATE HUD v3.0
All features: Particles · Lightning · Hex Grid · 3D Sphere · Live Transcript
Chat History · Push-to-Talk · System Graphs · Weather · Mission Timer
Sound Visualizer · Cursed Energy · Time-of-Day Mode · Multi-expression
"""

import sys, os, math, random, time, threading
from datetime import datetime
import requests

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLineEdit,
    QScrollArea, QVBoxLayout, QLabel, QFileDialog
)
from PyQt5.QtCore  import Qt, QTimer, QPoint, pyqtSignal, QPointF, QRect, QRectF
from PyQt5.QtGui   import (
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

# ── Time-of-day palette ────────────────────────────────────────────────────────
def get_palette():
    h = datetime.now().hour
    if 5 <= h < 9:    # Dawn  — amber
        return QColor(255,180,0), QColor(180,120,0), QColor(80,50,0), QColor(255,180,0,10)
    elif 9 <= h < 20:  # Day   — military green
        return QColor(0,255,80), QColor(0,180,55), QColor(0,80,28), QColor(0,255,80,10)
    else:              # Night — deep red
        return QColor(220,30,30), QColor(160,20,20), QColor(70,8,8), QColor(220,30,30,10)

def P():   return get_palette()[0]   # primary
def PM():  return get_palette()[1]   # mid
def PD():  return get_palette()[2]   # dim
def PG():  return get_palette()[3]   # grid

RED   = QColor(255, 40,  40)
AMBER = QColor(255, 190, 0)
BLACK = QColor(0,   4,   0,  252)

STATUS_COL = {
    "STANDBY"   : QColor(0,   200, 70),
    "LISTENING" : QColor(0,   255, 120),
    "THINKING"  : QColor(255, 200, 0),
    "ANALYZING" : QColor(80,  170, 255),
    "SPEAKING"  : QColor(255, 55,  55),
    "OFFLINE"   : QColor(40,  60,  40),
}

QUOTES = [
    "No cursed energy. Just results.",
    "Survive first. Think later.",
    "I've already won.",
    "Don't make me repeat myself.",
    "Strength isn't given. It's taken.",
    "The weak don't get explanations.",
    "Mission first. Always.",
    "Fear is a waste of time.",
    "I don't lose. Ever.",
    "You called. I answered. Now move.",
]

KANJI = ["呪", "力", "無", "限", "術", "師", "式", "神"]

W, H = 480, 700   # widget size


# ── Particle ──────────────────────────────────────────────────────────────────
class Particle:
    def __init__(self, w, h):
        self.reset(w, h)

    def reset(self, w, h):
        self.x  = random.uniform(0, w)
        self.y  = random.uniform(0, h)
        self.vx = random.uniform(-0.3, 0.3)
        self.vy = random.uniform(-0.5, -0.1)
        self.al = random.randint(30, 120)
        self.sz = random.uniform(1.0, 2.8)
        self.life = random.uniform(0.4, 1.0)

    def update(self, w, h, energy=1.0):
        self.x  += self.vx * energy
        self.y  += self.vy * energy
        self.al -= 0.8
        if self.y < -5 or self.al < 0:
            self.reset(w, h)
            self.y = h + 2


# ── Hex cell ──────────────────────────────────────────────────────────────────
class HexCell:
    def __init__(self, cx, cy, r):
        self.cx   = cx
        self.cy   = cy
        self.r    = r
        self.al   = random.randint(0, 40)
        self.tgt  = 0
        self.wave = random.uniform(0, 6.28)

    def points(self):
        pts = []
        for i in range(6):
            a = math.radians(60*i - 30)
            pts.append(QPointF(self.cx + self.r*math.cos(a),
                               self.cy + self.r*math.sin(a)))
        return pts


# ── Lightning segment ─────────────────────────────────────────────────────────
class Lightning:
    def __init__(self):
        self.segs   = []
        self.alpha  = 0
        self.active = False

    def fire(self, x1, y1, x2, y2):
        self.segs = self._gen(x1, y1, x2, y2, 4)
        self.alpha = 255
        self.active = True

    def _gen(self, x1, y1, x2, y2, depth):
        if depth == 0:
            return [(x1,y1,x2,y2)]
        mx = (x1+x2)/2 + random.uniform(-18,18)
        my = (y1+y2)/2 + random.uniform(-18,18)
        return self._gen(x1,y1,mx,my,depth-1) + self._gen(mx,my,x2,y2,depth-1)

    def tick(self):
        self.alpha = max(0, self.alpha - 18)
        if self.alpha == 0: self.active = False


# ── Sphere data ───────────────────────────────────────────────────────────────
class Sphere:
    def __init__(self, rings=10, segs=16):
        self.rings = rings
        self.segs  = segs
        self.angle = 0.0

    def get_edges(self, cx, cy, r, speed=1.0):
        self.angle += 0.012 * speed
        edges = []
        pts_grid = []
        for ri in range(self.rings+1):
            lat = math.pi * ri / self.rings - math.pi/2
            row = []
            for si in range(self.segs):
                lon = 2*math.pi*si/self.segs + self.angle
                x3  = r * math.cos(lat) * math.cos(lon)
                y3  = r * math.cos(lat) * math.sin(lon)
                z3  = r * math.sin(lat)
                # Simple perspective
                scale = 1.0 + z3/(r*3)
                sx = cx + x3 * scale
                sy = cy - y3 * scale
                row.append((sx, sy, z3))
            pts_grid.append(row)

        for ri in range(self.rings):
            for si in range(self.segs):
                a = pts_grid[ri][si]
                b = pts_grid[ri][(si+1)%self.segs]
                c = pts_grid[ri+1][si]
                edges.append((a, b))
                edges.append((a, c))
        return edges


# ── Main HUD ──────────────────────────────────────────────────────────────────
class TojiHUD(QMainWindow):
    status_signal = pyqtSignal(str)
    text_signal   = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("TOJI")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowMinimizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(W, H)

        screen = QApplication.primaryScreen().geometry()
        self.move(screen.x() + screen.width() - W - 20,
                  screen.y() + screen.height() - H - 48)

        # State
        self._status     = "STANDBY"
        self._cmd_text   = ""
        self._quote_idx  = 0
        self._drag_pos   = None
        self._blink      = True
        self._blink_t    = 0
        self._corner_p   = 0.0
        self._cpu        = 0.0
        self._ram        = 0.0
        self._net_up     = 0.0
        self._net_dn     = 0.0
        self._cpu_hist   = [0.0]*40
        self._ram_hist   = [0.0]*40
        self._energy     = 1.0   # voice energy
        self._boot_done  = False
        self._boot_lines = []
        self._boot_all   = []
        self._boot_idx   = 0
        self._session_start = time.time()
        self._cmd_count  = 0
        self._weather    = None
        self._chat_log   = []   # [(speaker, text)]
        self._transcript = ""
        self._typing_buf = ""
        self._typing_idx = 0
        self._button_pressed = None
        self._uptime_str = "00:00:00"

        # Document overlay state
        self._doc_overlay_active = False
        self._doc_overlay_title = ""
        self._doc_overlay_path = ""
        self._doc_overlay_lines = []

        self._pdf_list_active = False
        self._pdf_list_files = []
        self._pdf_list_rows = []
        self._pdf_list_button_pressed = None
        self._pdf_upload_rect = QRect(0, 0, 0, 0)

        # Sub-systems
        self._particles  = [Particle(W, H) for _ in range(90)]
        self._hex_cells  = self._build_hex()
        self._lightnings = [Lightning() for _ in range(4)]
        self._sphere     = Sphere()
        self._radar_angle = 0.0
        self._radar_blips = []
        self._wave_h      = [0.04]*56
        self._wave_tgt    = [0.04]*56
        self._wave_phase  = 0.0
        self._sphere_speed = 1.0
        self._kanji_cells  = [(random.randint(0,W), random.randint(0,H//2),
                                random.choice(KANJI), random.uniform(0,6.28))
                               for _ in range(12)]
        self._toji_pixmap  = self._load_toji()
        self._scan_y       = 0.0
        self._hex_wave_t   = 0.0
        self._cursed_level = 0.0
        self._cursed_tgt   = 0.0

        self._build_input()
        self._setup_timers()
        self._run_boot()
        self.status_signal.connect(self._on_status)
        self.text_signal.connect(self._on_text)

        self.setWindowOpacity(0)
        self._fs = 0
        self._ft = QTimer(self); self._ft.timeout.connect(self._do_fade)
        self._ft.start(16)

    # ── Image ─────────────────────────────────────────────────────────────────
    def _load_toji(self):
        assets = os.path.join(os.path.dirname(os.path.dirname(
                   os.path.abspath(__file__))), "assets")
        for fn in ["toji.png","toji.jpg","toji.jpeg","toji.webp"]:
            p = os.path.join(assets, fn)
            if os.path.exists(p):
                return QPixmap(p)
        return None

    # ── Hex grid ──────────────────────────────────────────────────────────────
    def _build_hex(self):
        cells = []
        r = 22
        row_h = r * 1.732
        col_w = r * 1.5
        cols  = int(W / col_w) + 2
        rows  = int((H*0.38) / row_h) + 2
        for row in range(rows):
            for col in range(cols):
                cx = col * col_w
                cy = row * row_h + (col%2) * row_h/2
                cells.append(HexCell(cx, cy, r-1))
        return cells

    # ── Input box ─────────────────────────────────────────────────────────────
    def _build_input(self):
        self._input = QLineEdit(self)
        self._input.setPlaceholderText("TYPE A COMMAND...")
        self._input.setGeometry(12, H-44, W-24, 30)
        self._input.setStyleSheet("""
            QLineEdit {
                background: rgba(0,20,0,180);
                border: 1px solid rgba(0,255,80,60);
                border-radius: 3px;
                color: #00ff50;
                font-family: 'Courier New';
                font-size: 11px;
                padding: 0 10px;
                letter-spacing: 1px;
            }
            QLineEdit:focus { border-color: rgba(0,255,80,160); }
        """)
        self._input.returnPressed.connect(self._on_type_input)

    def _on_type_input(self):
        txt = self._input.text().strip()
        if txt:
            self._add_chat("YOU", txt)
            self._cmd_text = txt
            self._cmd_count += 1
            self._input.clear()
            # Send to main system for processing
            if hasattr(self, '_text_command_callback') and self._text_command_callback:
                self._text_command_callback(txt)
            else:
                # Fallback: emit signal for backward compatibility
                self.text_signal.emit(txt)

    # ── Timers ────────────────────────────────────────────────────────────────
    def _setup_timers(self):
        # Fast animation timer
        self._at = QTimer(self); self._at.timeout.connect(self._anim_tick)
        self._at.start(28)
        # Stats timer
        self._st = QTimer(self); self._st.timeout.connect(self._stats_tick)
        self._st.start(1800)
        # Uptime timer
        self._ut = QTimer(self); self._ut.timeout.connect(self._uptime_tick)
        self._ut.start(1000)
        # Quote timer
        self._qt = QTimer(self); self._qt.timeout.connect(self._next_quote)
        self._qt.start(9000)
        # Weather timer
        self._wt = QTimer(self); self._wt.timeout.connect(self._fetch_weather)
        self._wt.start(600000)   # 10 min

    def _anim_tick(self):
        p = P()
        # Particles
        for pt in self._particles:
            pt.update(W, H, self._energy)

        # Hex wave
        self._hex_wave_t += 0.04
        for hx in self._hex_cells:
            hx.wave += 0.025
            wave_val = 0.5 + 0.5*math.sin(hx.wave + hx.cx*0.04)
            hx.tgt   = int(wave_val * 55) if self._status != "STANDBY" else int(wave_val*22)
            hx.al    += (hx.tgt - hx.al) * 0.12

        # Radar
        self._radar_angle = (self._radar_angle + 2.2) % 360
        if random.random() < 0.05:
            ang  = math.radians(self._radar_angle + random.uniform(-25,25))
            dist = random.uniform(0.18, 0.9) * 52
            self._radar_blips.append([52 + dist*math.cos(ang),
                                       52 + dist*math.sin(ang), 255])
        self._radar_blips = [[bx,by,max(0,al-5)]
                              for bx,by,al in self._radar_blips if al>0]

        # Waveform
        self._wave_phase += 0.13
        active = self._status in ("LISTENING","SPEAKING")
        for i in range(len(self._wave_h)):
            if active:
                base  = 0.25 + 0.6*abs(math.sin(self._wave_phase + i*0.36))
                noise = random.uniform(-0.1, 0.1)
                self._wave_tgt[i] = max(0.04, min(1.0, base+noise))
            else:
                self._wave_tgt[i] = 0.04 + 0.03*abs(math.sin(self._wave_phase*0.2 + i*0.25))
            self._wave_h[i] += (self._wave_tgt[i] - self._wave_h[i]) * 0.25

        # Lightning decay
        for lg in self._lightnings:
            lg.tick()

        # Lightning trigger on active states
        if self._status in ("LISTENING","SPEAKING") and random.random() < 0.04:
            corners = [(0,0),(W,0),(0,H),(W,H)]
            a, b = random.sample(corners, 2)
            random.choice(self._lightnings).fire(a[0],a[1],b[0],b[1])

        # Sphere speed
        speeds = {"STANDBY":0.5,"LISTENING":1.8,"THINKING":2.5,"SPEAKING":1.2}
        self._sphere_speed = speeds.get(self._status, 1.0)

        # Cursed energy
        self._cursed_tgt = min(100, self._cpu * 0.6 + self._ram * 0.4)
        self._cursed_level += (self._cursed_tgt - self._cursed_level) * 0.05

        # Blink
        self._blink_t += 1
        if self._blink_t >= 14: self._blink_t = 0; self._blink = not self._blink

        # Corner pulse
        self._corner_p = (self._corner_p + 0.06) % (2*math.pi)

        # Scan line
        self._scan_y = (self._scan_y + 1.5) % H

        # Energy decay
        self._energy = max(1.0, self._energy - 0.05)

        self.update()

    def _stats_tick(self):
        try:
            import psutil
            self._cpu = psutil.cpu_percent()
            self._ram = psutil.virtual_memory().percent
            net = psutil.net_io_counters()
            self._net_up = net.bytes_sent / 1024
            self._net_dn = net.bytes_recv / 1024
            self._cpu_hist.pop(0); self._cpu_hist.append(self._cpu)
            self._ram_hist.pop(0); self._ram_hist.append(self._ram)
        except Exception: pass

    def _uptime_tick(self):
        elapsed = int(time.time() - self._session_start)
        h = elapsed // 3600; m = (elapsed%3600)//60; s = elapsed%60
        self._uptime_str = f"{h:02d}:{m:02d}:{s:02d}"

    def _next_quote(self):
        self._quote_idx = (self._quote_idx+1) % len(QUOTES)

    def _weather_code_label(self, code):
        labels = {
            0:  'Clear', 1:  'Mainly clear', 2:  'Partly cloudy', 3:  'Overcast',
            45: 'Fog', 48: 'Depositing rime fog',
            51: 'Light drizzle', 53: 'Moderate drizzle', 55: 'Dense drizzle',
            56: 'Freezing drizzle', 57: 'Dense freezing drizzle',
            61: 'Slight rain', 63: 'Moderate rain', 65: 'Heavy rain',
            66: 'Freezing rain', 67: 'Heavy freezing rain',
            71: 'Slight snow', 73: 'Moderate snow', 75: 'Heavy snow',
            77: 'Snow grains',
            80: 'Rain showers', 81: 'Moderate showers', 82: 'Violent showers',
            85: 'Snow showers', 86: 'Heavy snow showers',
            95: 'Thunderstorm', 96: 'Thunderstorm with hail', 99: 'Thunderstorm with hail',
        }
        return labels.get(code, 'Unknown')

    def _fetch_weather(self):
        if getattr(self, '_weather_thread', None) and self._weather_thread.is_alive():
            return
        self._weather_thread = threading.Thread(target=self._fetch_weather_bg, daemon=True)
        self._weather_thread.start()

    def _fetch_weather_bg(self):
        try:
            resp = requests.get('https://ip-api.com/json', timeout=5)
            resp.raise_for_status()
            location = resp.json()
            lat = location.get('lat')
            lon = location.get('lon')
            city = location.get('city', 'LOCAL AREA') or 'LOCAL AREA'
            if lat is None or lon is None:
                raise ValueError('Unable to resolve location')

            weather_url = (
                f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}'
                '&current_weather=true&hourly=relativehumidity_2m&timezone=auto'
            )
            weather_resp = requests.get(weather_url, timeout=8)
            weather_resp.raise_for_status()
            weather_data = weather_resp.json()
            current = weather_data.get('current_weather', {})
            temp = round(current.get('temperature', 0))
            condition = self._weather_code_label(current.get('weathercode', 0))
            humidity = '--'
            if weather_data.get('hourly'):
                times = weather_data['hourly'].get('time', [])
                hums = weather_data['hourly'].get('relativehumidity_2m', [])
                current_time = current.get('time')
                if current_time in times:
                    idx = times.index(current_time)
                    if idx < len(hums):
                        humidity = str(int(hums[idx]))

            self._weather = {
                'city': city,
                'temp': temp,
                'condition': condition,
                'humidity': humidity,
            }
            self.update()
        except Exception:
            pass


    # ── Boot ──────────────────────────────────────────────────────────────────
    def _run_boot(self):
        self._boot_all = [
            "> TOJI SYSTEM v3.0 BOOT",
            "> PARTICLE ENGINE    [OK]",
            "> HEX GRID           [OK]",
            "> RADAR SYSTEM       [OK]",
            "> LIGHTNING ARC      [OK]",
            "> SPHERE RENDERER    [OK]",
            "> VOICE ENGINE       [OK]",
            "> MEMORY STORE       [OK]",
            "> GROQ LLM API       [OK]",
            "> ALL SYSTEMS     [READY]",
            "> AWAITING ORDERS, BOSS.",
        ]
        self._bt = QTimer(self); self._bt.timeout.connect(self._boot_step)
        self._bt.start(220)

    def _boot_step(self):
        if self._boot_idx < len(self._boot_all):
            self._boot_lines.append(self._boot_all[self._boot_idx])
            self._boot_idx += 1
        else:
            self._bt.stop(); self._boot_done = True

    # ── Signals ───────────────────────────────────────────────────────────────
    def _on_status(self, s):
        self._status = s
        self._energy = 3.0 if s in ("LISTENING","SPEAKING") else 1.5
        # Fire lightning on activate
        if s in ("LISTENING","SPEAKING"):
            corners = [(0,0),(W,0),(0,H),(W,H)]
            a,b = random.sample(corners, 2)
            self._lightnings[0].fire(a[0],a[1],b[0],b[1])
        self.update()

    def _on_text(self, t):
        self._cmd_text = t if len(t)<50 else t[:47]+"..."
        self._cmd_count += 1
        self._add_chat("YOU", t)
        self._start_typing(t)
        self.update()

    def _add_chat(self, speaker, text):
        self._chat_log.append((speaker, text, datetime.now().strftime("%H:%M")))
        if len(self._chat_log) > 12:
            self._chat_log.pop(0)

    def add_toji_response(self, text):
        self._add_chat("TOJI", text)

    def _start_typing(self, text):
        self._transcript = ""
        self._typing_buf = text
        self._typing_idx = 0
        if hasattr(self,'_type_timer'): self._type_timer.stop()
        self._type_timer = QTimer(self)
        self._type_timer.timeout.connect(self._type_step)
        self._type_timer.start(40)

    def _type_step(self):
        if self._typing_idx < len(self._typing_buf):
            self._transcript += self._typing_buf[self._typing_idx]
            self._typing_idx += 1
            self.update()
        else:
            self._type_timer.stop()

    # ── Fade ──────────────────────────────────────────────────────────────────
    def _do_fade(self):
        self._fs += 1
        self.setWindowOpacity(min(1.0, self._fs/22))
        if self._fs >= 22: self._ft.stop()

    # ── Master paint ──────────────────────────────────────────────────────────
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)

        self._draw_bg(p)
        self._draw_hex_grid(p)
        self._draw_particles(p)
        self._draw_kanji(p)
        self._draw_border_glow(p)
        self._draw_lightning(p)
        self._draw_corners(p)
        self._draw_header(p)
        self._draw_toji_image(p)
        self._draw_radar(p)
        self._draw_sphere(p)
        self._draw_waveform(p)
        self._draw_transcript(p)
        self._draw_clock(p)
        self._draw_status_pill(p)
        self._draw_chat_log(p)
        self._draw_stats_graphs(p)
        self._draw_cursed_meter(p)
        self._draw_weather(p)
        self._draw_mission_timer(p)
        self._draw_terminal(p)
        self._draw_document_overlay(p)
        if self._pdf_list_active:
            self._draw_pdf_list(p)
        self._draw_quote(p)
        self._draw_scanline(p)
        p.end()

    def _draw_bg(self, p):
        p.setBrush(QColor(0,4,0,252)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(0, 0, W, H, 12, 12)

    def _draw_hex_grid(self, p):
        pri = P()
        for hx in self._hex_cells:
            if hx.al < 2: continue
            pts_f = hx.points()
            poly  = QPolygonF(pts_f)
            fill  = QColor(pri); fill.setAlpha(int(hx.al * 0.35))
            edge  = QColor(pri); edge.setAlpha(int(hx.al))
            p.setBrush(fill); p.setPen(QPen(edge, 0.5))
            p.drawPolygon(poly)

    def _draw_particles(self, p):
        pri = P()
        for pt in self._particles:
            c = QColor(pri); c.setAlpha(int(pt.al))
            p.setBrush(c); p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(pt.x, pt.y), pt.sz, pt.sz)

    def _draw_kanji(self, p):
        pri = PD()
        for kx, ky, k, phase in self._kanji_cells:
            al = int(18 + 12*math.sin(phase + time.time()*0.3))
            c  = QColor(pri); c.setAlpha(al)
            p.setPen(c)
            p.setFont(QFont("Arial", 14, QFont.Bold))
            p.drawText(int(kx), int(ky), k)

    def _draw_border_glow(self, p):
        pri = P()
        for i in range(4, 0, -1):
            c = QColor(pri); c.setAlpha(6*i)
            p.setPen(QPen(c, i*2.0)); p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(i, i, W-i*2, H-i*2, 12, 12)
        p.setPen(QPen(PM(), 1.0))
        p.drawRoundedRect(1, 1, W-2, H-2, 12, 12)

    def _draw_lightning(self, p):
        for lg in self._lightnings:
            if not lg.active: continue
            for x1,y1,x2,y2 in lg.segs:
                c = QColor(P()); c.setAlpha(lg.alpha)
                p.setPen(QPen(c, 1.2))
                p.drawLine(int(x1),int(y1),int(x2),int(y2))
                c2 = QColor(255,255,255); c2.setAlpha(lg.alpha//3)
                p.setPen(QPen(c2, 0.4))
                p.drawLine(int(x1),int(y1),int(x2),int(y2))

    def _draw_corners(self, p):
        pulse = int(60 + 80*math.sin(self._corner_p))
        c = QColor(P()); c.setAlpha(pulse)
        p.setPen(QPen(c, 2.2)); L = 22
        for segs in [
            [(0,L,0,0),(0,0,L,0)], [(W,L,W,0),(W,0,W-L,0)],
            [(0,H-L,0,H),(0,H,L,H)], [(W,H-L,W,H),(W,H,W-L,H)]
        ]:
            for x1,y1,x2,y2 in segs: p.drawLine(x1,y1,x2,y2)
        rc = QColor(RED); rc.setAlpha(pulse)
        p.setBrush(rc); p.setPen(Qt.NoPen)
        for cx,cy in [(0,0),(W,0),(0,H),(W,H)]:
            p.drawEllipse(cx-3, cy-3, 6, 6)

    def _draw_header(self, p):
        grad = QLinearGradient(0,0,W,0)
        grad.setColorAt(0, QColor(P().red(),P().green(),P().blue(),0))
        grad.setColorAt(0.5, QColor(P().red(),P().green(),P().blue(),18))
        grad.setColorAt(1, QColor(P().red(),P().green(),P().blue(),0))
        p.fillRect(0, 0, W, 44, grad)

        p.setFont(QFont("Courier New", 20, QFont.Bold))
        p.setPen(P()); p.drawText(14, 0, W//2, 42, Qt.AlignVCenter, "T O J I")

        p.setFont(QFont("Courier New", 7))
        c = QColor(PD()); c.setAlpha(200); p.setPen(c)
        p.drawText(0, 0, W-14, 42, Qt.AlignVCenter|Qt.AlignRight,
                   "MILITARY AI  v3.0 //")

        if self._blink:
            p.setBrush(P()); p.setPen(Qt.NoPen)
            p.drawEllipse(W-11, 16, 7, 7)
            gl = QColor(P()); gl.setAlpha(35)
            p.setBrush(gl); p.drawEllipse(W-16, 11, 17, 17)

        self._draw_window_controls(p)

        # Divider
        dc = QColor(PM()); dc.setAlpha(55)
        p.setPen(QPen(dc, 0.6)); p.drawLine(10, 44, W-10, 44)

    def _draw_window_controls(self, p):
        close_rect, minimize_rect = self._window_control_rects()
        for rect, symbol, bg_color in [
            (minimize_rect, "–", QColor(255, 190, 0, 220)),
            (close_rect, "×", QColor(255, 40, 40, 220)),
        ]:
            p.setBrush(bg_color)
            p.setPen(Qt.NoPen)
            p.drawEllipse(rect)
            p.setFont(QFont("Courier New", 11, QFont.Bold))
            p.setPen(QColor(255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, symbol)

    def _window_control_rects(self):
        size = 16
        margin = 14
        spacing = 8
        close_rect = QRect(W - margin - size, 14, size, size)
        minimize_rect = QRect(W - margin - size - spacing - size, 14, size, size)
        return close_rect, minimize_rect

    def _draw_toji_image(self, p):
        ix, iy, iw, ih = 12, 50, 130, 170
        # Glow
        gal  = int(30 + 20*math.sin(self._corner_p))
        grad = QRadialGradient(ix+iw//2, iy+ih//2, iw//2)
        g    = QColor(P()); g.setAlpha(gal)
        grad.setColorAt(0.0, g); grad.setColorAt(1.0, Qt.transparent)
        p.fillRect(ix, iy, iw, ih, grad)

        # Left bar
        bar = QLinearGradient(0, iy, 0, iy+ih)
        bar.setColorAt(0, Qt.transparent); bar.setColorAt(0.35, P())
        bar.setColorAt(0.65, P()); bar.setColorAt(1, Qt.transparent)
        p.setPen(Qt.NoPen); p.fillRect(ix, iy, 2, ih, bar)

        if self._toji_pixmap and not self._toji_pixmap.isNull():
            scaled = self._toji_pixmap.scaled(iw-6, ih-6,
                         Qt.KeepAspectRatio, Qt.SmoothTransformation)
            sx = ix + (iw - scaled.width())//2
            sy = iy + (ih - scaled.height())//2
            path = QPainterPath()
            path.addRoundedRect(sx, sy, scaled.width(), scaled.height(), 6, 6)
            p.setClipPath(path)
            p.drawPixmap(sx, sy, scaled)
            tint = QColor(P().red(), P().green(), P().blue(), 22)
            p.fillRect(sx, sy, scaled.width(), scaled.height(), tint)
            p.setClipping(False)

            # Scan line
            sc = QColor(P()); sc.setAlpha(25)
            p.fillRect(ix, iy+int(self._scan_y % ih), iw, 2, sc)
            # Fade bottom
            fade = QLinearGradient(0, iy+ih-35, 0, iy+ih)
            fade.setColorAt(0, Qt.transparent); fade.setColorAt(1, BLACK)
            p.fillRect(ix, iy+ih-35, iw, 35, fade)
            if random.random() < 0.03:
                gc = QColor(P()); gc.setAlpha(random.randint(6,18))
                p.fillRect(ix, iy+random.randint(0,ih-3), iw, random.randint(1,3), gc)
        else:
            p.setPen(QPen(PD(), 1)); p.setBrush(QColor(0,15,0,70))
            p.drawRoundedRect(ix+4, iy+4, iw-8, ih-8, 5, 5)
            p.setPen(PD()); p.setFont(QFont("Courier New", 8))
            p.drawText(ix, iy, iw, ih, Qt.AlignCenter, "ADD\ntoji.png\nto\nassets/")

        # Label
        p.setFont(QFont("Courier New", 7))
        lc = QColor(PD()); lc.setAlpha(160); p.setPen(lc)
        p.drawText(ix, iy+ih, iw, 14, Qt.AlignHCenter, "[ SUBJECT : TOJI ]")

    def _draw_radar(self, p):
        rx, ry, r = W-140, 50, 58
        cx = rx + r; cy = ry + r

        # BG
        p.setBrush(QColor(0,10,0,200)); p.setPen(Qt.NoPen)
        p.drawEllipse(cx-r-3, cy-r-3, (r+3)*2, (r+3)*2)

        # Rings
        for i in range(1,4):
            rr = r*i/3
            c  = QColor(P()); c.setAlpha(18+(3-i)*5)
            p.setPen(QPen(c,0.6)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(int(cx-rr),int(cy-rr),int(rr*2),int(rr*2))

        # Crosshairs
        c = QColor(P()); c.setAlpha(16)
        p.setPen(QPen(c,0.5))
        p.drawLine(int(cx-r),cy,int(cx+r),cy)
        p.drawLine(cx,int(cy-r),cx,int(cy+r))
        d = int(r*0.707)
        p.drawLine(cx-d,cy-d,cx+d,cy+d)
        p.drawLine(cx-d,cy+d,cx+d,cy-d)

        # Sweep
        for deg in range(80,0,-1):
            a  = math.radians(self._radar_angle-deg)
            al = int(85*(1-deg/80))
            c  = QColor(P()); c.setAlpha(al)
            p.setPen(QPen(c,0.9))
            p.drawLine(cx,cy,int(cx+r*math.cos(a)),int(cy+r*math.sin(a)))

        # Blips
        for bx,by,al in self._radar_blips:
            c = QColor(P()); c.setAlpha(al)
            p.setBrush(c); p.setPen(Qt.NoPen)
            p.drawEllipse(int(rx+bx-3),int(ry+by-3),6,6)

        # Tip & center
        ta = math.radians(self._radar_angle)
        p.setBrush(P()); p.setPen(Qt.NoPen)
        p.drawEllipse(int(cx+r*math.cos(ta))-4,int(cy+r*math.sin(ta))-4,8,8)
        p.drawEllipse(cx-3,cy-3,6,6)

        # Border
        bc = QColor(PM()); bc.setAlpha(120)
        p.setPen(QPen(bc,1.1)); p.setBrush(Qt.NoBrush)
        p.drawEllipse(cx-r-1,cy-r-1,(r+1)*2,(r+1)*2)

        p.setFont(QFont("Courier New",7))
        lc = QColor(PD()); lc.setAlpha(155); p.setPen(lc)
        p.drawText(rx, ry+r*2+6, r*2, 14, Qt.AlignHCenter, "[ RADAR ]")

    def _draw_sphere(self, p):
        sx, sy, sr = W//2, 152, 38
        edges = self._sphere.get_edges(sx, sy, sr, self._sphere_speed)
        for (ax,ay,az),(bx,by,bz) in edges:
            depth = (az+sr)/(sr*2)
            al    = int(30 + depth*100)
            c     = QColor(P()); c.setAlpha(al)
            p.setPen(QPen(c, 0.6+depth*0.6))
            p.drawLine(int(ax),int(ay),int(bx),int(by))

        p.setFont(QFont("Courier New",7))
        lc = QColor(PD()); lc.setAlpha(150); p.setPen(lc)
        p.drawText(0, sy+sr+6, W, 14, Qt.AlignHCenter, "[ NEURAL CORE ]")

    def _draw_waveform(self, p):
        wy, wh = 228, 44
        dc = QColor(PM()); dc.setAlpha(50)
        p.setPen(QPen(dc,0.5)); p.drawLine(10,wy,W-10,wy)
        p.drawLine(10,wy+wh,W-10,wy+wh)

        col   = STATUS_COL.get(self._status, P())
        bw    = (W-24)/len(self._wave_h)
        mid   = wy + wh//2
        for i, ht in enumerate(self._wave_h):
            bh   = ht*(wh*0.85)
            x    = 12 + i*bw + bw*0.1
            bww  = bw*0.8
            grad = QLinearGradient(0,mid-bh,0,mid+bh)
            c = QColor(col); c.setAlpha(200)
            d = QColor(col); d.setAlpha(40)
            grad.setColorAt(0.0,d); grad.setColorAt(0.5,c); grad.setColorAt(1.0,d)
            p.setBrush(QBrush(grad)); p.setPen(Qt.NoPen)
            p.drawRoundedRect(int(x),int(mid-bh),int(bww),int(bh*2),1,1)

        p.setFont(QFont("Courier New",7))
        lc = QColor(PD()); lc.setAlpha(150); p.setPen(lc)
        p.drawText(0, wy-12, W, 12, Qt.AlignCenter, "── AUDIO SIGNAL ──")

    def _draw_transcript(self, p):
        if not self._transcript: return
        ty = 275
        p.setBrush(QColor(0,15,0,100)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, ty, W-24, 24, 3, 3)
        p.setFont(QFont("Courier New", 9))
        p.setPen(P())
        txt = "> " + self._transcript
        if self._blink: txt += "█"
        p.drawText(18, ty, W-28, 24, Qt.AlignVCenter, txt)

    def _draw_clock(self, p):
        now = datetime.now()
        cy  = 302
        p.setFont(QFont("Courier New", 21, QFont.Bold))
        c = QColor(P()); c.setAlpha(230); p.setPen(c)
        p.drawText(0, cy, W, 40, Qt.AlignCenter, now.strftime("%H:%M:%S"))
        p.setFont(QFont("Courier New", 8))
        dc = QColor(PD()); dc.setAlpha(180); p.setPen(dc)
        p.drawText(0, cy+38, W, 14, Qt.AlignCenter,
                   now.strftime("// %A  %d %b %Y //").upper())

    def _draw_status_pill(self, p):
        col = STATUS_COL.get(self._status, P())
        sy  = 358
        pc  = QColor(col); pc.setAlpha(14)
        p.setBrush(pc); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, sy, W-24, 24, 3, 3)
        bc  = QColor(col); bc.setAlpha(70)
        p.setPen(QPen(bc,0.7)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(12, sy, W-24, 24, 3, 3)
        p.setBrush(col); p.setPen(Qt.NoPen)
        p.drawEllipse(24, sy+8, 7, 7)
        p.setFont(QFont("Courier New",10,QFont.Bold)); p.setPen(col)
        p.drawText(38, sy, W//2, 24, Qt.AlignVCenter, f"STATUS : {self._status}")
        p.setFont(QFont("Courier New",8))
        dc = QColor(PD()); dc.setAlpha(170); p.setPen(dc)
        p.drawText(0, sy, W-14, 24, Qt.AlignVCenter|Qt.AlignRight,
                   self._cmd_text)

    def _draw_chat_log(self, p):
        cy = 386; ch = 90
        p.setBrush(QColor(0,12,0,110)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, cy, W-24, ch, 3, 3)
        bc = QColor(PD()); bc.setAlpha(50)
        p.setPen(QPen(bc,0.5)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(12, cy, W-24, ch, 3, 3)

        p.setFont(QFont("Courier New",7))
        lc = QColor(PD()); lc.setAlpha(160); p.setPen(lc)
        p.drawText(18, cy, 100, 12, Qt.AlignVCenter, "> COMMS LOG")

        p.setFont(QFont("Courier New", 8))
        log_y = cy + 14
        visible = self._chat_log[-5:]
        for speaker, text, ts in visible:
            if log_y > cy+ch-8: break
            if speaker == "YOU":
                c = QColor(P()); c.setAlpha(200)
            else:
                c = QColor(PM()); c.setAlpha(160)
            p.setPen(c)
            short = text if len(text)<42 else text[:39]+"..."
            line  = f"[{ts}] {speaker}: {short}"
            p.drawText(18, log_y, W-30, 13, Qt.AlignVCenter, line)
            log_y += 14

    def _draw_stats_graphs(self, p):
        gy = 480; gh = 50
        p.setBrush(QColor(0,10,0,100)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, gy, W-24, gh, 3, 3)

        def draw_mini_graph(hist, label, val, ox, ow, color):
            p.setFont(QFont("Courier New",7))
            lc = QColor(PD()); lc.setAlpha(160); p.setPen(lc)
            p.drawText(ox, gy+2, ow, 12, Qt.AlignLeft, label)
            vc = QColor(color); vc.setAlpha(200); p.setPen(vc)
            p.drawText(ox, gy+2, ow-2, 12, Qt.AlignRight, f"{int(val)}%")

            bh = gh-22; bw2 = ow/len(hist)
            for i,v in enumerate(hist):
                bar_h = int(v/100*bh)
                bx2   = ox + i*bw2
                c     = QColor(color); c.setAlpha(100 if v<80 else 180)
                p.setPen(Qt.NoPen); p.setBrush(c)
                p.drawRect(int(bx2),gy+gh-bar_h-4,max(1,int(bw2)-1),bar_h)

            path = QPainterPath()
            for i,v in enumerate(hist):
                bx2 = ox + i*bw2 + bw2/2
                by2 = gy + gh - 4 - int(v/100*bh)
                if i==0: path.moveTo(bx2,by2)
                else:    path.lineTo(bx2,by2)
            lc2 = QColor(color); lc2.setAlpha(200)
            p.setBrush(Qt.NoBrush); p.setPen(QPen(lc2,1.0))
            p.drawPath(path)

        hw = (W-28)//2
        draw_mini_graph(self._cpu_hist,"CPU",self._cpu,14,hw,P())
        draw_mini_graph(self._ram_hist,"RAM",self._ram,14+hw+4,hw,PM())

        dc = QColor(PD()); dc.setAlpha(40)
        p.setPen(QPen(dc,0.5)); p.drawLine(14+hw+2,gy+4,14+hw+2,gy+gh-4)

    def _draw_cursed_meter(self, p):
        my = 534
        p.setFont(QFont("Courier New",7))
        lc = QColor(PD()); lc.setAlpha(160); p.setPen(lc)
        p.drawText(14, my, 160, 12, Qt.AlignVCenter, "> CURSED ENERGY")

        # Background kanji
        p.setFont(QFont("Arial",28,QFont.Bold))
        kc = QColor(RED); kc.setAlpha(12); p.setPen(kc)
        p.drawText(W-60, my-4, 50, 30, Qt.AlignCenter, "呪")

        bx,bw2,bh2 = 14, W-28, 12
        by = my+14
        # Track
        p.setBrush(QColor(20,0,0,140)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(bx,by,bw2,bh2,3,3)
        # Fill
        fw = int(bw2 * self._cursed_level/100)
        if fw > 2:
            fc   = P() if self._cursed_level < 70 else RED
            grad = QLinearGradient(bx,0,bx+fw,0)
            gc   = QColor(fc); gc.setAlpha(140)
            grad.setColorAt(0,gc); grad.setColorAt(0.7,fc); grad.setColorAt(1,RED)
            p.setBrush(grad); p.drawRoundedRect(bx,by,fw,bh2,3,3)
            # Glow
            gl = QColor(fc); gl.setAlpha(35)
            p.setBrush(gl); p.drawRoundedRect(bx,by-1,fw,bh2+2,3,3)
        # Border
        bc = QColor(RED); bc.setAlpha(60)
        p.setPen(QPen(bc,0.7)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(bx,by,bw2,bh2,3,3)
        p.setFont(QFont("Courier New",7))
        vc = QColor(RED); vc.setAlpha(180); p.setPen(vc)
        p.drawText(0,by,W-14,bh2,Qt.AlignVCenter|Qt.AlignRight,
                   f"{int(self._cursed_level)}%")

    def _draw_weather(self, p):
        if not self._weather: return
        wy = 558
        p.setFont(QFont("Courier New",8))
        wc = QColor(PM()); wc.setAlpha(180); p.setPen(wc)
        w_str = (f"  {self._weather['city'].upper()} // "
                 f"{self._weather['temp']}°C // "
                 f"{self._weather['condition'].upper()} // "
                 f"HUM {self._weather['humidity']}%")
        p.drawText(14, wy, W-28, 14, Qt.AlignVCenter, w_str)

    def _draw_mission_timer(self, p):
        my = 574
        dc = QColor(PM()); dc.setAlpha(50)
        p.setPen(QPen(dc,0.5)); p.drawLine(10, my, W-10, my)

        p.setFont(QFont("Courier New",7))
        lc = QColor(PD()); lc.setAlpha(155); p.setPen(lc)
        p.drawText(14, my+2, W//2-10, 13, Qt.AlignVCenter,
                   f"> MISSION TIME  {self._uptime_str}")
        p.drawText(W//2, my+2, W//2-14, 13,
                   Qt.AlignVCenter|Qt.AlignRight,
                   f"CMDS : {self._cmd_count:04d}")

    def _draw_terminal(self, p):
        ty = 590; th = 50
        p.setBrush(QColor(0,14,0,110)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, ty, W-24, th, 3, 3)
        bc = QColor(PD()); bc.setAlpha(50)
        p.setPen(QPen(bc,0.5)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(12, ty, W-24, th, 3, 3)

        p.setFont(QFont("Courier New",8))
        if not self._boot_done:
            ly = ty+12
            for line in self._boot_lines[-3:]:
                c = QColor(PM())
                if "[OK]" in line:    c = P()
                if "[READY]" in line: c = AMBER
                c.setAlpha(200); p.setPen(c)
                p.drawText(18, ly, W-28, 13, Qt.AlignVCenter, line)
                ly += 13
        else:
            p.setPen(PD())
            p.drawText(18, ty+4, W-28, 12, Qt.AlignLeft, "> LAST INPUT")
            p.setPen(P()); p.setFont(QFont("Courier New",9))
            p.drawText(18, ty+18, W-28, 24, Qt.AlignVCenter,
                       f"  {self._cmd_text or 'awaiting orders...'}")
            if self._blink and self._cmd_text:
                p.setBrush(P()); p.setPen(Qt.NoPen)
                tw = min(int(len(self._cmd_text)*5.8+28), W-30)
                p.drawRect(tw, ty+28, 7, 10)

    def _draw_document_overlay(self, p):
        if not self._doc_overlay_active:
            return

        oy = 460
        oh = 210
        p.setBrush(QColor(0, 18, 0, 220)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, oy, W-24, oh, 6, 6)
        p.setPen(QPen(QColor(0, 210, 120, 170), 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(12, oy, W-24, oh, 6, 6)

        p.setFont(QFont("Courier New", 9, QFont.Bold))
        p.setPen(QColor(180, 240, 190))
        p.drawText(20, oy+14, W-40, 14, Qt.AlignLeft, "DOCUMENT DISPLAY")

        p.setFont(QFont("Courier New", 8))
        p.setPen(QColor(170, 220, 180))
        p.drawText(20, oy+34, W-40, 12, Qt.AlignLeft, self._doc_overlay_title)
        if self._doc_overlay_path:
            path_text = self._doc_overlay_path
            if len(path_text) > 72:
                path_text = path_text[:69] + "..."
            p.setPen(QColor(120, 180, 130))
            p.drawText(20, oy+48, W-40, 12, Qt.AlignLeft, path_text)

        p.setFont(QFont("Courier New", 8))
        p.setPen(QColor(170, 220, 180))
        line_y = oy + 66
        for line in self._doc_overlay_lines[:5]:
            if line_y > oy + oh - 22:
                break
            p.drawText(20, line_y, W-40, 16, Qt.TextWordWrap, line)
            line_y += 18

    def _draw_quote(self, p):
        q  = QUOTES[self._quote_idx]
        qc = QColor(PD()); qc.setAlpha(140); p.setPen(qc)
        p.setFont(QFont("Courier New",7))
        p.drawText(10, H-52, W-20, 14,
                   Qt.AlignVCenter|Qt.AlignHCenter, f'"{q}"')

    def _draw_pdf_list(self, p):
        oy, oh = 120, 470
        p.setBrush(QColor(0, 12, 0, 220)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(12, oy, W-24, oh, 10, 10)

        p.setPen(QPen(QColor(0, 210, 120, 180), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(12, oy, W-24, oh, 10, 10)

        p.setFont(QFont("Courier New", 9, QFont.Bold))
        p.setPen(QColor(255, 255, 255))
        p.drawText(22, oy+20, W-44, 18, Qt.AlignLeft | Qt.AlignVCenter, "SELECT A PDF FILE")

        upload_rect = QRect(W-128, oy+14, 100, 22)
        p.setBrush(QColor(255, 190, 0, 210)); p.setPen(Qt.NoPen)
        p.drawRoundedRect(upload_rect, 8, 8)
        p.setFont(QFont("Courier New", 8, QFont.Bold))
        p.setPen(QColor(10, 10, 10))
        p.drawText(upload_rect, Qt.AlignCenter, "UPLOAD PDF")
        self._pdf_upload_rect = upload_rect

        p.setFont(QFont("Courier New", 8))
        p.setPen(QColor(170, 220, 180))
        p.drawText(22, oy+40, W-44, 14, Qt.AlignLeft | Qt.AlignVCenter,
                   "Click a file to parse it and generate a summary.")

        self._pdf_list_rows = []
        row_y = oy + 62
        max_rows = 12
        for index, file_path in enumerate(self._pdf_list_files[:max_rows]):
            if row_y > oy + oh - 24:
                break
            row_rect = QRect(18, row_y - 2, W-42, 22)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 10))
            p.drawRoundedRect(row_rect, 6, 6)
            p.setFont(QFont("Courier New", 8))
            p.setPen(QColor(200, 240, 180))
            filename = file_path
            if len(filename) > 52:
                filename = filename[:49] + "..."
            p.drawText(row_rect.adjusted(8, 0, -8, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       f"{index + 1}. {filename}")
            self._pdf_list_rows.append((row_rect, file_path))
            row_y += 28

        if len(self._pdf_list_files) > max_rows:
            p.setFont(QFont("Courier New", 7))
            p.setPen(QColor(PD()))
            p.drawText(22, oy + oh - 20, W-44, 12,
                       Qt.AlignLeft, f"And {len(self._pdf_list_files) - max_rows} more files...")

    def _draw_scanline(self, p):
        sy = int((time.time()*18) % H)
        sc = QColor(P()); sc.setAlpha(7)
        p.fillRect(0, sy, W, 2, sc)

    def show_pdf_file_list(self, files: list):
        self._pdf_list_files = files
        self._pdf_list_active = True
        self._doc_overlay_active = False
        self.update()

    def hide_pdf_file_list(self):
        self._pdf_list_active = False
        self._pdf_list_files = []
        self._pdf_list_rows = []
        self.update()

    def show_document_overlay(self, title: str, lines: list, path: str = ""):
        self._pdf_list_active = False
        self._doc_overlay_active = True
        self._doc_overlay_title = title
        self._doc_overlay_path = path
        self._doc_overlay_lines = lines[:5]
        self.update()

    def hide_document_overlay(self):
        self._doc_overlay_active = False
        self._doc_overlay_title = ""
        self._doc_overlay_path = ""
        self._doc_overlay_lines = []
        self.update()

    def _open_pdf_upload_dialog(self):
        from pathlib import Path
        file_path, _ = QFileDialog.getOpenFileName(self, "Select PDF file", str(Path.home()), "PDF Files (*.pdf)")
        if not file_path:
            return
        self._parse_and_display_pdf(file_path)

    def _parse_and_display_pdf(self, file_path: str):
        from pathlib import Path
        from skills.pdf_query import pdf_query
        from core.voice import speak

        pdf_path = Path(file_path)
        info = pdf_query.get_pdf_summary(pdf_path)
        summary_data = pdf_query.summarize_pdf(pdf_path)

        lines = [
            f"PDF: {info['filename']} ({info['pages']} pages)",
            f"Title: {info['title']}",
            f"Author: {info['author']}",
            *summary_data.get('lines', [])
        ]
        self.show_document_overlay(info['title'] or info['filename'], lines, str(pdf_path))
        speak(summary_data.get('summary', 'PDF parsed successfully.'))

    def set_text_command_callback(self, callback):
        """Set callback for processing text commands from HUD input."""
        self._text_command_callback = callback

    # ── Drag ──────────────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            pos = e.pos()
            if self._pdf_list_active:
                if hasattr(self, '_pdf_upload_rect') and self._pdf_upload_rect.contains(pos):
                    self._pdf_list_button_pressed = 'upload'
                    return
                for rect, file_path in self._pdf_list_rows:
                    if rect.contains(pos):
                        self._pdf_list_button_pressed = ('file', file_path)
                        return
            close_rect, minimize_rect = self._window_control_rects()
            if close_rect.contains(pos):
                self._button_pressed = 'close'
                return
            if minimize_rect.contains(pos):
                self._button_pressed = 'minimize'
                return
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos and not self._button_pressed:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        if self._pdf_list_button_pressed:
            pos = e.pos()
            if self._pdf_list_button_pressed == 'upload':
                if hasattr(self, '_pdf_upload_rect') and self._pdf_upload_rect.contains(pos):
                    self._open_pdf_upload_dialog()
            elif isinstance(self._pdf_list_button_pressed, tuple) and self._pdf_list_button_pressed[0] == 'file':
                _, file_path = self._pdf_list_button_pressed
                for rect, path in self._pdf_list_rows:
                    if rect.contains(pos) and path == file_path:
                        self._parse_and_display_pdf(file_path)
                        break
            self._pdf_list_button_pressed = None
            return

        if self._button_pressed:
            pos = e.pos()
            close_rect, minimize_rect = self._window_control_rects()
            if self._button_pressed == 'close' and close_rect.contains(pos):
                self.close()
            elif self._button_pressed == 'minimize' and minimize_rect.contains(pos):
                self.showMinimized()
            self._button_pressed = None
            return

        self._drag_pos = None

    def mouseDoubleClickEvent(self, e):
        self.close()


# ── Public API ─────────────────────────────────────────────────────────────────
_hud: TojiHUD = None

def launch_hud() -> TojiHUD:
    global _hud
    if QApplication.instance() is None:
        QApplication(sys.argv)
    _hud = TojiHUD()
    _hud.show()
    return _hud

def set_status(s: str):
    if _hud: _hud.status_signal.emit(s)

def set_text(t: str):
    if _hud: _hud.text_signal.emit(t)

def add_toji_response(t: str):
    if _hud: _hud.add_toji_response(t)

def show_pdf_file_list(files: list):
    if _hud: _hud.show_pdf_file_list(files)

def open_pdf_upload_dialog():
    if _hud: _hud._open_pdf_upload_dialog()

def show_document_overlay(title: str, lines: list, path: str = ""):
    if _hud:
        _hud.show_document_overlay(title, lines, path)

def hide_document_overlay():
    if _hud:
        _hud.hide_document_overlay()


# ── Preview ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    hud = TojiHUD()
    hud.show()

    states = ["STANDBY","LISTENING","THINKING","SPEAKING"]
    cmds   = ["Awaiting orders.",
              "open vs code and play some music",
              "what are black holes and dark matter",
              "Opening VS Code. Playing music now."]
    idx = [0]

    def demo():
        i = idx[0] % len(states)
        hud.status_signal.emit(states[i])
        hud.text_signal.emit(cmds[i])
        if states[i] == "SPEAKING":
            hud.add_toji_response(cmds[i])
        idx[0] += 1

    t = QTimer(); t.timeout.connect(demo); t.start(3000)
    sys.exit(app.exec_())
