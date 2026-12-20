"""Vẽ icon "Song Ngữ Sub" (2 dòng phụ đề) và lưu ra các kích thước cần dùng.

Chạy:  python tools/make_icons.py
Tạo:   extension/icons/icon{16,32,48,128}.png, icons/app.png, icons/app.ico
"""
import os
import sys

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def draw_icon(size):
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 128.0

    # nền: ô vuông bo góc, gradient tím -> xanh
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor("#7B3FF2"))
    g.setColorAt(1, QColor("#2F80ED"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    m = 4 * s
    p.drawRoundedRect(QRectF(m, m, size - 2 * m, size - 2 * m), 28 * s, 28 * s)

    # 2 dòng phụ đề: trắng (gốc) và vàng (tiếng Việt)
    bar_h = 18 * s
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(22 * s, 44 * s, 84 * s, bar_h), bar_h / 2, bar_h / 2)
    p.setBrush(QColor("#FFD84D"))
    p.drawRoundedRect(QRectF(34 * s, 72 * s, 60 * s, bar_h), bar_h / 2, bar_h / 2)
    p.end()
    return img


def main():
    app = QGuiApplication(sys.argv)  # noqa: F841 - phải giữ tham chiếu
    ext = os.path.join(ROOT, "extension", "icons")
    app = os.path.join(ROOT, "icons")
    os.makedirs(ext, exist_ok=True)
    os.makedirs(app, exist_ok=True)
    for n in (16, 32, 48, 128):
        draw_icon(n).save(os.path.join(ext, f"icon{n}.png"))
    draw_icon(256).save(os.path.join(app, "app.png"))
    draw_icon(256).save(os.path.join(app, "app.ico"))
    print("ok")


if __name__ == "__main__":
    main()
