"""Song Ngữ Sub: phụ đề song ngữ nổi trên màn hình.

- Tiện ích Chrome (thư mục extension/) gửi videoId + thời gian phát về http://127.0.0.1:8765
- App này tải phụ đề gốc của video (ngôn ngữ người nói) + bản tiếng Việt,
  rồi vẽ lên một cửa sổ trong suốt, luôn nằm trên cùng.
"""
import bisect
import ctypes
import json
import os
import queue
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (QAction, QColor, QCursor, QFont, QFontMetrics, QIcon, QPainter,
                         QPainterPath, QPen, QPixmap)
from PyQt6.QtWidgets import (QApplication, QColorDialog, QHBoxLayout, QLabel, QMenu,
                             QMessageBox, QSystemTrayIcon, QToolButton, QWidget,
                             QWidgetAction)
from youtube_transcript_api import YouTubeTranscriptApi

import mac_support
import native_host

if getattr(sys, "frozen", False):
    # bản đóng gói (PyInstaller): tài nguyên nằm trong thư mục của gói, cài đặt lưu ở
    # %APPDATA%\SongNguSub (Windows) hoặc ~/Library/Application Support/SongNguSub (macOS)
    HERE = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    CONFIG_PATH = os.path.join(native_host.data_dir(), "config.json")
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
    CONFIG_PATH = os.path.join(HERE, "config.json")
PORT = 8765

DEFAULTS = {
    "x": None, "bottom": None, "width": None,
    "height": None,             # None = vừa 1 dòng mỗi ngôn ngữ; kéo mép trên/dưới để đặt
    "font_family": "Helvetica Neue" if sys.platform == "darwin" else "Segoe UI",
    "font_primary": 30,
    "font_secondary": 26,
    "color_primary": "#FFFFFF",
    "color_secondary": "#FFE14D",
    "bg_opacity": 110,          # 0..255
    "show_primary": True,
    "show_secondary": True,
    "target_lang": "vi",
    "offset": 0.0,              # giây; + = phụ đề hiện sớm hơn
    "locked": False,
}


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


# ---------------------------------------------------------------- phụ đề

class Track:
    """Danh sách (start, duration, text) đã sắp xếp, tra cứu theo thời gian."""

    def __init__(self, items):
        self.items = sorted(items, key=lambda s: s[0])
        self.starts = [s[0] for s in self.items]

    def at(self, t):
        i = bisect.bisect_right(self.starts, t) - 1
        if i < 0:
            return ""
        start, dur, text = self.items[i]
        return text if t <= start + max(dur, 0.5) else ""


def clean(text):
    return " ".join(text.replace("\n", " ").split())


def to_items(fetched):
    return [(s.start, s.duration, clean(s.text)) for s in fetched if clean(s.text)]


def base(code):
    return code.split("-")[0].lower()


def google_translate(lines, target):
    """Dịch hàng loạt qua endpoint công khai của Google Translate, giữ nguyên số dòng."""
    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target}&dt=t"

    def call(text):
        data = urllib.parse.urlencode({"q": text}).encode()
        req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.loads(r.read())
        return "".join(seg[0] for seg in res[0] if seg and seg[0])

    out, chunk, size = [], [], 0

    def flush():
        if not chunk:
            return
        got = call("\n".join(chunk)).split("\n")
        if len(got) != len(chunk):          # lệch dòng -> dịch từng dòng
            got = []
            for ln in chunk:
                got.append(call(ln))
                time.sleep(0.1)
        out.extend(g.strip() for g in got)
        time.sleep(0.2)

    for ln in lines:
        if size + len(ln) > 3500:
            flush()
            chunk, size = [], 0
        chunk.append(ln)
        size += len(ln) + 1
    flush()
    return out


def pick_primary(transcripts):
    """Ngôn ngữ gốc = ngôn ngữ của phụ đề tự động (giọng nói); ưu tiên bản người làm cùng ngôn ngữ."""
    gen = [t for t in transcripts if t.is_generated]
    manual = [t for t in transcripts if not t.is_generated]
    if gen:
        lang = base(gen[0].language_code)
        return next((t for t in manual if base(t.language_code) == lang), gen[0])
    return manual[0] if manual else None


# ---------------------------------------------------------------- trạng thái từ trình duyệt

class PlayerState:
    def __init__(self):
        self.lock = threading.Lock()
        self.tabs = {}
        self.last_seen = 0.0
        self.posts = 0

    def update(self, d):
        tab = d.get("tabId", 0)
        with self.lock:
            self.posts += 1
            self.last_seen = time.monotonic()
            if d.get("closed") or not d.get("videoId"):
                self.tabs.pop(tab, None)
                return
            d["recv"] = time.monotonic()
            self.tabs[tab] = d

    def current(self):
        """Tab đang phát được ưu tiên; không có thì lấy tab cập nhật gần nhất."""
        with self.lock:
            now = time.monotonic()
            for k in [k for k, v in self.tabs.items() if now - v["recv"] > 90]:
                del self.tabs[k]
            if not self.tabs:
                return None
            playing = [v for v in self.tabs.values() if not v.get("paused")]
            return dict(max(playing or self.tabs.values(), key=lambda v: v["recv"]))


# ---------------------------------------------------------------- chuột phải khi đã khoá (Windows)

class RightClickHook:
    """Khi khung bị khoá (click xuyên qua), Windows không gửi chuột phải cho nó nữa.
    Hook chuột cấp thấp này bắt riêng nút phải trong vùng khung để mở menu;
    chuột trái và mọi thao tác khác vẫn đi xuyên xuống cửa sổ bên dưới."""
    WH_MOUSE_LL, WM_RBUTTONDOWN, WM_RBUTTONUP = 14, 0x0204, 0x0205

    def __init__(self, widget, on_right_click):
        import ctypes.wintypes as wt
        self.wt = wt
        self.widget = widget
        self.on_right_click = on_right_click
        self.handle = None
        self.u32 = ctypes.WinDLL("user32", use_last_error=True)
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class MSLL(ctypes.Structure):
            _fields_ = [("pt", wt.POINT), ("mouseData", wt.DWORD), ("flags", wt.DWORD),
                        ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
        self.MSLL = MSLL
        self.PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        self.u32.SetWindowsHookExW.argtypes = [ctypes.c_int, self.PROC, wt.HINSTANCE, wt.DWORD]
        self.u32.SetWindowsHookExW.restype = wt.HHOOK
        self.u32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
        self.u32.CallNextHookEx.restype = ctypes.c_ssize_t
        self.u32.UnhookWindowsHookEx.argtypes = [wt.HHOOK]
        self.u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        self.k32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
        self.k32.GetModuleHandleW.restype = wt.HMODULE
        self.proc = self.PROC(self._callback)   # giữ tham chiếu, kẻo bị thu hồi

    def _callback(self, code, wparam, lparam):
        if code == 0 and wparam in (self.WM_RBUTTONDOWN, self.WM_RBUTTONUP) and self.widget.isVisible():
            pt = ctypes.cast(lparam, ctypes.POINTER(self.MSLL)).contents.pt
            r = self.wt.RECT()
            self.u32.GetWindowRect(int(self.widget.winId()), ctypes.byref(r))
            if r.left <= pt.x < r.right and r.top <= pt.y < r.bottom:
                if wparam == self.WM_RBUTTONDOWN:
                    QTimer.singleShot(0, self.on_right_click)   # không mở menu ngay trong hook
                return 1    # nuốt cú chuột phải để cửa sổ phía sau không mở menu của nó
        return self.u32.CallNextHookEx(None, code, wparam, lparam)

    def install(self):
        if not self.handle:
            self.handle = self.u32.SetWindowsHookExW(self.WH_MOUSE_LL, self.proc,
                                                     self.k32.GetModuleHandleW(None), 0)

    def uninstall(self):
        if self.handle:
            self.u32.UnhookWindowsHookEx(self.handle)
            self.handle = None


STATE = PlayerState()
OVERLAY = None
COMMANDS = queue.SimpleQueue()   # "show" / "hide" / "reset" từ tiện ích


class Server(ThreadingHTTPServer):
    """Giữ cổng riêng cho 1 bản app: bản thứ hai mở lên sẽ không chiếm được cổng.
    (Mặc định Python bật SO_REUSEADDR, trên Windows nghĩa là 2 tiến trình dùng chung được 1 cổng.)"""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n))
            if self.path.startswith("/cmd"):
                # lệnh từ popup của tiện ích; xử lý ở luồng giao diện (Overlay.tick)
                COMMANDS.put(data.get("action"))
            else:
                STATE.update(data)
        except (ValueError, TypeError, AttributeError):
            pass
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        """/status: xem app đang nhận gì từ trình duyệt và tình trạng tải phụ đề (để gỡ lỗi)."""
        with STATE.lock:
            now = time.monotonic()
            info = {
                "posts_received": STATE.posts,
                "seconds_since_last_post": round(now - STATE.last_seen, 1) if STATE.last_seen else None,
                "tabs": {str(k): {kk: vv for kk, vv in v.items() if kk != "recv"}
                         for k, v in STATE.tabs.items()},
            }
        if OVERLAY:
            info["tracks"] = {vid: {"status": e.get("status"), "lang": e.get("lang"),
                                    "msg": e.get("msg"),
                                    "has_vi": bool(e.get("secondary"))}
                              for vid, e in list(OVERLAY.tracks.items())}
            info["showing"] = OVERLAY.text
            info["visible"] = OVERLAY.isVisible()
        body = json.dumps(info, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


# ---------------------------------------------------------------- cửa sổ phụ đề

class Overlay(QWidget):
    PAD = 6
    GAP = 2
    EDGE = 6
    MIN_FONT = 8
    MIN_HEIGHT = 16
    STALE_AFTER = 8          # giây không nhận được gì từ tab đang phát -> báo mất kết nối

    def __init__(self, cfg):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.cfg = cfg
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if mac_support.IS_MAC:  # cửa sổ Tool trên macOS mặc định tự ẩn khi app mất focus
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setMouseTracking(True)

        scr = QApplication.primaryScreen().availableGeometry()
        if not cfg["width"]:
            cfg["width"] = int(scr.width() * 0.6)
        if cfg["x"] is None:
            cfg["x"] = scr.x() + (scr.width() - cfg["width"]) // 2
        if cfg["bottom"] is None:
            cfg["bottom"] = scr.y() + scr.height() - 60

        self.tracks = {}            # videoId -> dict(status, primary, secondary, lang, msg)
        self.text = ("", "", "")    # (gốc, việt, trạng thái)
        self.blocks = []
        self.content_h = 0
        self.in_video = False
        self.drag = None

        self.apply_lock(cfg["locked"], save=False)
        self.relayout()

        self.timer = QTimer(self, timeout=self.tick)
        self.timer.start(50)
        self.top_timer = QTimer(self, timeout=self.keep_on_top)
        self.top_timer.start(1000)

    # ----- dữ liệu
    def load(self, vid, force=False):
        if vid in self.tracks and not force:
            return
        self.tracks[vid] = {"status": "loading"}
        threading.Thread(target=self._load, args=(vid,), daemon=True).start()

    def _load(self, vid):
        target = self.cfg["target_lang"]
        try:
            transcripts = list(YouTubeTranscriptApi().list(vid))
            prim = pick_primary(transcripts)
            if prim is None:
                raise RuntimeError("Video không có phụ đề")
            items = to_items(prim.fetch())
            primary = Track(items)
            entry = {"status": "ready", "primary": primary, "secondary": None,
                     "lang": prim.language_code, "msg": ""}
            if base(prim.language_code) == target:
                self.tracks[vid] = entry           # video vốn là tiếng Việt
                return
            entry["msg"] = "Đang dịch..."
            self.tracks[vid] = dict(entry)

            sec = None
            native = next((t for t in transcripts if not t.is_generated
                           and base(t.language_code) == target), None)
            if native:
                try:
                    sec = Track(to_items(native.fetch()))
                except Exception:
                    sec = None
            if sec is None and prim.is_translatable:
                try:
                    sec = Track(to_items(prim.translate(target).fetch()))
                except Exception:
                    sec = None
            if sec is None:
                tr = google_translate([t for _, _, t in items], target)
                sec = Track([(s, d, v) for (s, d, _), v in zip(items, tr)])
            entry["secondary"], entry["msg"] = sec, ""
            self.tracks[vid] = entry
        except Exception as e:  # noqa: BLE001 - hiện lỗi cho người dùng
            name = type(e).__name__
            msg = {
                "TranscriptsDisabled": "Video này tắt phụ đề",
                "NoTranscriptFound": "Video không có phụ đề",
                "VideoUnavailable": "Không mở được video",
                "IpBlocked": "YouTube đang chặn IP, thử lại sau",
                "RequestBlocked": "YouTube đang chặn IP, thử lại sau",
            }.get(name, f"Lỗi tải phụ đề: {name}")
            if isinstance(e, RuntimeError):
                msg = str(e)
            self.tracks[vid] = {"status": "error", "msg": msg}

    def run_commands(self):
        while not COMMANDS.empty():
            action = COMMANDS.get_nowait()
            if action == "show":
                self.bring_back()
            elif action == "hide":
                self.hide()
            elif action == "reset":
                self.reset_position()
                self.bring_back()

    def bring_back(self):
        """Hiện lại khung và ép nó lên trên cùng mọi cửa sổ."""
        self.show()
        mac_support.float_everywhere(self)
        self.relayout()          # kéo khung về trong màn hình nếu đang lệch ra ngoài
        self.raise_()
        self.keep_on_top()

    def tick(self):
        self.run_commands()
        st = STATE.current()
        prim = sec = status = ""
        stale = bool(st and not st.get("paused") and time.monotonic() - st["recv"] > self.STALE_AFTER)
        if st is None:
            status = "Đang chờ YouTube… (mở video trên Chrome đã cài tiện ích)"
        elif stale:
            # video đang phát mà tab im lặng: thường do tiện ích vừa được tải lại / tab bị treo
            status = "Mất kết nối với tab YouTube, hãy tải lại trang (F5)"
            st = None
        elif st.get("ad"):
            status = "Đang quảng cáo"
        else:
            vid = st["videoId"]
            self.load(vid)
            e = self.tracks[vid]
            if e["status"] == "loading":
                status = "Đang tải phụ đề…"
            elif e["status"] == "error":
                status = e["msg"]
            else:
                t = st["time"] + self.cfg["offset"]
                if not st.get("paused"):
                    t += (time.monotonic() - st["recv"]) * float(st.get("rate") or 1)
                if self.cfg["show_primary"]:
                    prim = e["primary"].at(t)
                if self.cfg["show_secondary"] and e["secondary"]:
                    sec = e["secondary"].at(t)
                if e["msg"] and not sec:
                    status = e["msg"]
        # in_video: video đang có phụ đề -> giữ nguyên khung (nền) cả trong các khoảng lặng
        in_video = bool(st and not st.get("ad") and self.tracks.get(st["videoId"], {}).get("status") == "ready")
        new = (prim, sec, status)
        if new != self.text or in_video != self.in_video:
            self.text = new
            self.in_video = in_video
            self.relayout()

    # ----- bố cục & vẽ
    def font(self, size):
        f = QFont(self.cfg["font_family"])
        f.setPixelSize(int(size))
        f.setBold(True)
        return f

    @staticmethod
    def wrap(text, fm, width):
        lines, cur = [], ""
        for w in text.split():
            trial = f"{cur} {w}".strip()
            if not cur or fm.horizontalAdvance(trial) <= width:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def relayout(self):
        c = self.cfg
        prim, sec, status = self.text
        inner = c["width"] - 2 * self.PAD
        self.blocks = []
        for text, size, color in ((prim, c["font_primary"], c["color_primary"]),
                                  (sec, c["font_secondary"], c["color_secondary"])):
            if text:
                f = self.font(size)
                self.blocks.append((self.wrap(text, QFontMetrics(f), inner), f, QColor(color)))
        if not self.blocks and status:          # thông báo trạng thái hiện cả khi đã khoá
            f = self.font(max(self.MIN_FONT, c["font_secondary"] * 0.6))
            self.blocks.append((self.wrap(status, QFontMetrics(f), inner), f, QColor(200, 200, 200)))

        self.content_h = sum(QFontMetrics(f).lineSpacing() * len(lines) + self.GAP
                             for lines, f, _ in self.blocks)
        # chiều cao cố định: do người dùng kéo mép trên/dưới, mặc định vừa 1 dòng mỗi ngôn ngữ;
        # chỉ nới ra khi câu quá dài phải xuống dòng, để chữ không bị cắt
        h = max(self.fixed_height(), self.content_h + 2 * self.PAD)
        # giữ khung trong vùng làm việc: taskbar Windows 11 luôn nằm trên mọi cửa sổ app nên không đè lên được;
        # nếu bật tự ẩn taskbar thì vùng làm việc là cả màn hình
        scr = (QApplication.screenAt(QPoint(int(c["x"] + c["width"] / 2), int(c["bottom"]) - 1))
               or QApplication.primaryScreen()).availableGeometry()
        c["width"] = min(c["width"], scr.width())
        c["x"] = min(max(c["x"], scr.left()), scr.left() + scr.width() - c["width"])
        c["bottom"] = min(max(c["bottom"], scr.top() + h), scr.top() + scr.height())
        self.setGeometry(int(c["x"]), int(c["bottom"] - h), int(c["width"]), int(h))
        self.update()

    def fixed_height(self):
        if self.cfg.get("height"):
            return int(self.cfg["height"])
        c = self.cfg
        h = 2 * self.PAD
        if c["show_primary"]:
            h += QFontMetrics(self.font(c["font_primary"])).lineSpacing() + self.GAP
        if c["show_secondary"]:
            h += QFontMetrics(self.font(c["font_secondary"])).lineSpacing() + self.GAP
        return max(h, self.MIN_HEIGHT)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        has_text = bool(self.text[0] or self.text[1])
        locked = self.cfg["locked"]
        if (has_text or self.in_video) and self.cfg["bg_opacity"] > 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, self.cfg["bg_opacity"]))
            p.drawRoundedRect(r, 10, 10)
        elif not locked and not self.in_video:
            # chưa có video: khung mờ để còn thấy mà kéo
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 40))
            p.drawRoundedRect(r, 10, 10)
        if not locked and (self.underMouse() or self.drag):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 110), 1, Qt.PenStyle.DashLine))
            p.drawRoundedRect(r, 10, 10)

        y = (self.height() - self.content_h) / 2   # chữ nằm giữa khung theo chiều dọc
        for lines, f, color in self.blocks:
            fm = QFontMetrics(f)
            outline = QPen(QColor(0, 0, 0, 230), max(3.0, f.pixelSize() / 7))
            outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            for ln in lines:
                x = (self.width() - fm.horizontalAdvance(ln)) / 2
                path = QPainterPath()
                path.addText(QPointF(x, y + fm.ascent()), f, ln)
                p.strokePath(path, outline)
                p.fillPath(path, color)
                y += fm.lineSpacing()
            y += self.GAP

    # ----- chuột: kéo để di chuyển, kéo mép để đổi độ rộng, lăn để đổi cỡ chữ
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            mode = self.edge_at(e.position())
            self.drag = (mode, e.globalPosition().toPoint(), self.geometry(),
                         (self.cfg["font_primary"], self.cfg["font_secondary"]))
        elif e.button() == Qt.MouseButton.RightButton:
            self.build_menu().exec(e.globalPosition().toPoint())

    def edge_at(self, pos):
        x, y = pos.x(), pos.y()
        if x < self.EDGE:
            return "l"
        if x > self.width() - self.EDGE:
            return "r"
        if y < self.EDGE:
            return "t"
        if y > self.height() - self.EDGE:
            return "b"
        return "move"

    def mouseMoveEvent(self, e):
        if not self.drag:
            mode = self.edge_at(e.position())
            self.setCursor({"l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
                            "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor}
                           .get(mode, Qt.CursorShape.SizeAllCursor))
            return
        mode, start, g, (fp, fs) = self.drag
        d = e.globalPosition().toPoint() - start
        c = self.cfg
        if mode == "move":
            c["x"], c["bottom"] = g.x() + d.x(), g.y() + g.height() + d.y()
        elif mode == "r":
            c["width"] = max(200, g.width() + d.x())
        elif mode == "l":
            w = max(200, g.width() - d.x())
            c["x"], c["width"] = g.x() + g.width() - w, w
        else:
            # kéo mép trên/dưới: đặt chiều cao cố định cho khung (cỡ chữ giữ nguyên)
            new_h = g.height() - d.y() if mode == "t" else g.height() + d.y()
            c["height"] = max(self.MIN_HEIGHT, new_h)
            # thấp hơn chiều cao chữ cần -> thu nhỏ chữ cho vừa; cao hơn -> trả chữ về cỡ lúc bắt đầu kéo
            c["font_primary"], c["font_secondary"] = fp, fs
            saved, c["height"] = c["height"], None
            natural = self.fixed_height()
            c["height"] = saved
            if saved < natural:
                k = max(0.05, (saved - 2 * self.PAD) / max(1, natural - 2 * self.PAD))
                c["font_primary"] = max(self.MIN_FONT, int(fp * k))
                c["font_secondary"] = max(self.MIN_FONT, int(fs * k))
            if mode == "b":     # giữ mép trên đứng yên
                c["bottom"] = g.y() + c["height"]
        self.relayout()

    def mouseReleaseEvent(self, _):
        if self.drag:
            self.drag = None
            save_config(self.cfg)
            self.update()

    def wheelEvent(self, e):
        step = 2 if e.angleDelta().y() > 0 else -2
        mods = e.modifiers()
        c = self.cfg
        if mods & Qt.KeyboardModifier.ControlModifier:
            c["font_primary"] = max(self.MIN_FONT, c["font_primary"] + step)
        elif mods & Qt.KeyboardModifier.ShiftModifier:
            c["font_secondary"] = max(self.MIN_FONT, c["font_secondary"] + step)
        else:
            c["font_primary"] = max(self.MIN_FONT, c["font_primary"] + step)
            c["font_secondary"] = max(self.MIN_FONT, c["font_secondary"] + step)
        self.relayout()
        save_config(c)

    def enterEvent(self, _):
        self.update()

    def leaveEvent(self, _):
        self.update()

    # ----- tuỳ chọn
    def set(self, key, value):
        self.cfg[key] = value
        save_config(self.cfg)
        self.relayout()

    def apply_lock(self, locked, save=True):
        self.cfg["locked"] = locked
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, locked)
        self.show()
        mac_support.float_everywhere(self)
        if sys.platform == "win32":
            if not getattr(self, "rclick_hook", None):
                self.rclick_hook = RightClickHook(
                    self, lambda: self.build_menu().exec(QCursor.pos()))
            if locked:
                self.rclick_hook.install()
            else:
                self.rclick_hook.uninstall()
        if save:
            save_config(self.cfg)
        self.relayout()

    def pick_color(self, key):
        col = QColorDialog.getColor(QColor(self.cfg[key]), None, "Chọn màu chữ")
        if col.isValid():
            self.set(key, col.name())

    def reload_current(self):
        st = STATE.current()
        if st:
            self.load(st["videoId"], force=True)

    def build_menu(self, m=None):
        c = self.cfg
        if m is None:
            m = QMenu()
        m.clear()

        def act(menu, text, fn, checked=None):
            a = QAction(text, menu)
            if checked is not None:
                a.setCheckable(True)
                a.setChecked(checked)
                a.triggered.connect(lambda v, fn=fn: fn(v))
            else:
                a.triggered.connect(lambda *_, fn=fn: fn())
            menu.addAction(a)
            return a

        lock_label = ("Khoá vị trí (click xuyên qua; mở khoá từ icon trên thanh menu)" if mac_support.IS_MAC
                      else "Khoá vị trí (chuột trái xuyên qua, chuột phải mở menu)")
        act(m, lock_label, lambda v: self.apply_lock(v), c["locked"])
        act(m, "Hiện phụ đề gốc", lambda v: self.set("show_primary", v), c["show_primary"])
        act(m, "Hiện phụ đề tiếng Việt", lambda v: self.set("show_secondary", v), c["show_secondary"])
        m.addSeparator()

        fm = m.addMenu("Cỡ chữ")
        self.stepper(fm, "Phụ đề gốc", "font_primary", 2, str)
        self.stepper(fm, "Tiếng Việt", "font_secondary", 2, str)

        cm = m.addMenu("Màu chữ")
        act(cm, "Màu phụ đề gốc…", lambda: self.pick_color("color_primary"))
        act(cm, "Màu tiếng Việt…", lambda: self.pick_color("color_secondary"))

        bm = m.addMenu("Nền")
        for label, val in (("Trong suốt", 0), ("Mờ", 110), ("Đậm", 190)):
            act(bm, label, lambda _, v=val: self.set("bg_opacity", v), c["bg_opacity"] == val)

        om = m.addMenu("Đồng bộ")
        self.stepper(om, "Lệch (+ = sớm hơn)", "offset", 0.5, lambda v: f"{v:+.1f}s")
        act(om, "Đặt lại 0", lambda: self.set("offset", 0.0))

        m.addSeparator()
        act(m, "Tải lại phụ đề video này", self.reload_current)
        act(m, "Đặt lại vị trí && cỡ chữ", self.reset_position)
        act(m, "Ẩn / hiện", self.toggle_visible)
        act(m, "Thoát", QApplication.quit)
        return m

    def stepper(self, menu, label, key, step, fmt):
        """Một dòng  "nhãn  [−] giá trị [+]"  trong menu: bấm nút không làm đóng menu,
        giữ chuột trên nút thì tự lặp."""
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(14, 3, 10, 3)
        lay.setSpacing(6)
        value = QLabel(fmt(self.cfg[key]))
        value.setMinimumWidth(44)
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        def change(delta):
            v = round(self.cfg[key] + delta, 1)
            if key.startswith("font_"):
                v = max(self.MIN_FONT, int(v))
            self.set(key, v)
            value.setText(fmt(self.cfg[key]))

        lay.addWidget(QLabel(label))
        lay.addStretch(1)
        for text, delta in (("−", -step), (None, 0), ("+", step)):
            if text is None:
                lay.addWidget(value)
                continue
            b = QToolButton(text=text)
            b.setFixedSize(26, 24)
            b.setAutoRepeat(True)
            b.setAutoRepeatDelay(400)
            b.setAutoRepeatInterval(80)
            b.clicked.connect(lambda _=False, d=delta: change(d))
            lay.addWidget(b)
        wa = QWidgetAction(menu)
        wa.setDefaultWidget(row)
        menu.addAction(wa)

    def reset_position(self):
        scr = QApplication.primaryScreen().availableGeometry()
        self.cfg["width"] = int(scr.width() * 0.6)
        self.cfg["x"] = scr.x() + (scr.width() - self.cfg["width"]) // 2
        self.cfg["bottom"] = scr.y() + scr.height() - 60
        self.cfg["font_primary"] = DEFAULTS["font_primary"]
        self.cfg["font_secondary"] = DEFAULTS["font_secondary"]
        self.cfg["height"] = None
        save_config(self.cfg)
        self.relayout()

    def toggle_visible(self):
        self.setVisible(not self.isVisible())

    def keep_on_top(self):
        """Windows đôi khi đẩy cửa sổ khác lên trên (vd. video toàn màn hình) -> ép lại topmost."""
        if sys.platform == "win32" and self.isVisible() and not QApplication.activePopupWidget():
            SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10
            ctypes.windll.user32.SetWindowPos(int(self.winId()), -1, 0, 0, 0, 0,
                                              SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)


APP_NAME = "Song Ngữ Sub"


def app_icon():
    """Icon nằm ở icons/app.png (tạo bằng tools/make_icons.py)."""
    return QIcon(os.path.join(HERE, "icons", "app.png"))


def show_running_instance():
    """App đã chạy rồi (cổng bận): bảo bản đang chạy hiện khung lên. Trả về False nếu cổng bị app khác chiếm."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/cmd", data=b'{"action": "show"}',
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).close()
        return True
    except OSError:
        return False


def main():
    script = os.path.abspath(__file__)
    if native_host.is_host_invocation(sys.argv):
        # trình duyệt gọi qua Native Messaging: chỉ bật app (nếu chưa chạy) rồi thoát
        native_host.run_host(script)
        return

    if sys.platform == "win32":   # để Windows hiện đúng icon/tên thay vì icon Python
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SongNguSub.Overlay")

    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        if show_running_instance():
            return               # bấm mở app lần nữa -> chỉ đưa khung phụ đề lên
        server = None

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)
    if server is None:
        QMessageBox.warning(None, APP_NAME, f"Cổng {PORT} đang bị một chương trình khác dùng.")
        return
    threading.Thread(target=server.serve_forever, daemon=True).start()
    native_host.register(script)     # để tiện ích tự bật app ở những lần sau
    mac_support.hide_dock_icon()

    global OVERLAY
    overlay = OVERLAY = Overlay(load_config())

    tray = QSystemTrayIcon(app_icon(), app)
    tray.setToolTip(APP_NAME)
    tray_menu = QMenu()
    tray_menu.aboutToShow.connect(lambda: overlay.build_menu(tray_menu))  # dựng lại để checkbox đúng
    overlay.build_menu(tray_menu)
    tray.setContextMenu(tray_menu)
    tray.activated.connect(lambda r: overlay.toggle_visible()
                           if r == QSystemTrayIcon.ActivationReason.DoubleClick else None)
    tray.show()

    code = app.exec()
    server.shutdown()
    sys.exit(code)


if __name__ == "__main__":
    main()
