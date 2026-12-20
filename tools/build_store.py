"""Đóng gói tiện ích để nộp Chrome Web Store.

Chạy:  python tools/build_store.py
Tạo trong store/:
  song-ngu-sub-<version>.zip         (cho GitHub Releases / Load unpacked: giữ "key" để ID cố định)
  song-ngu-sub-<version>-store.zip   (file nộp Chrome Web Store: bỏ "key", Store tự cấp ID)
  screenshot-1280x800.png     (ảnh chụp minh hoạ)
  promo-440x280.png           (ảnh quảng bá nhỏ)
"""
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from PyQt6.QtCore import QPoint, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

import overlay  # noqa: E402
from make_icons import draw_icon  # noqa: E402

OUT = os.path.join(ROOT, "store")


def build_zip(for_store):
    ext = os.path.join(ROOT, "extension")
    with open(os.path.join(ext, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    suffix = "-store" if for_store else ""
    path = os.path.join(OUT, f"song-ngu-sub-{manifest['version']}{suffix}.zip")
    if for_store:
        manifest.pop("key", None)     # Chrome Web Store không nhận trường "key"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _, files in os.walk(ext):
            for name in files:
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, ext).replace(os.sep, "/")
                if rel == "manifest.json":
                    z.writestr(rel, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
                else:
                    z.write(full, rel)
    return path


def subtitle_image(width, en, vi, font_en, font_vi):
    cfg = dict(overlay.DEFAULTS, width=width, x=0, bottom=1000,
               font_primary=font_en, font_secondary=font_vi, bg_opacity=150)
    w = overlay.Overlay(cfg)
    w.text = (en, vi, "")
    w.relayout()
    img = w.grab().toImage()
    w.close()
    return img


def background(wd, ht):
    img = QImage(wd, ht, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    g = QLinearGradient(0, 0, wd, ht)
    g.setColorAt(0, QColor("#1B1F3B"))
    g.setColorAt(1, QColor("#0E4D64"))
    p.fillRect(img.rect(), g)
    return img, p


def screenshot():
    wd, ht = 1280, 800
    img, p = background(wd, ht)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    # "màn hình video" tượng trưng
    p.setBrush(QColor(255, 255, 255, 18))
    p.setPen(QColor(255, 255, 255, 40))
    p.drawRoundedRect(QRectF(140, 90, 1000, 520), 18, 18)
    p.setBrush(QColor(255, 255, 255, 60))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPolygon([QPoint(610, 300), QPoint(610, 400), QPoint(690, 350)])
    sub = subtitle_image(900, "I think this thing could be a game changer",
                         "Tôi nghĩ thứ này có thể thay đổi cuộc chơi", 34, 30)
    p.drawImage((wd - sub.width()) // 2, 640, sub)
    f = QFont("Segoe UI")
    f.setPixelSize(30)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(QRectF(0, 22, wd, 50), Qt.AlignmentFlag.AlignCenter,
               "Phụ đề song ngữ nổi trên màn hình, luôn hiện kể cả khi thu nhỏ trình duyệt")
    p.end()
    img.save(os.path.join(OUT, "screenshot-1280x800.png"))


def promo():
    wd, ht = 440, 280
    img, p = background(wd, ht)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.drawImage(30, 60, draw_icon(110))
    f = QFont("Segoe UI")
    f.setPixelSize(36)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(QRectF(160, 70, 270, 50), Qt.AlignmentFlag.AlignLeft, "Song Ngữ Sub")
    f.setPixelSize(17)
    f.setBold(False)
    p.setFont(f)
    p.setPen(QColor("#FFD84D"))
    p.drawText(QRectF(162, 122, 270, 60), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
               "Phụ đề gốc + tiếng Việt\nnổi trên màn hình")
    p.end()
    img.save(os.path.join(OUT, "promo-440x280.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    app = QApplication(sys.argv)  # noqa: F841 - phải giữ tham chiếu
    print(build_zip(for_store=False))
    print(build_zip(for_store=True))
    screenshot()
    promo()
    print("ok")


if __name__ == "__main__":
    main()
