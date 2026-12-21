"""Small original, procedural Slay-the-Spire-inspired backdrop art.

No game assets are copied: all layers are drawn with QPainter (tower
silhouettes, ridges, stars and embers), so the launcher has no extra image
dependencies and scales cleanly to any window size.
"""

from __future__ import annotations

import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)


def _spire_profile() -> list[tuple[float, float]]:
    """Normalized tower outline: (x in half-widths, y from top in heights)."""

    return [
        (-1.00, 1.00), (-0.73, 0.78), (-0.63, 0.78), (-0.55, 0.59),
        (-0.43, 0.59), (-0.37, 0.40), (-0.20, 0.40), (-0.14, 0.21),
        (-0.06, 0.21), (0.00, 0.00), (0.06, 0.21), (0.14, 0.21),
        (0.20, 0.40), (0.37, 0.40), (0.43, 0.59), (0.55, 0.59),
        (0.63, 0.78), (0.73, 0.78), (1.00, 1.00),
    ]


SPIRE = _spire_profile()


def _draw_spire(painter: QPainter, cx: float, base: float, height: float,
                half_width: float, fill: QColor, windows: QColor | None = None) -> None:
    polygon = QPolygonF([
        QPointF(cx + x * half_width, base - y * height) for x, y in SPIRE
    ])
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawPolygon(polygon)

    if windows is not None and windows.alpha() > 0:
        painter.setBrush(windows)
        for wx, wy, ww, wh in (
            (-0.19, 0.44, 0.08, 0.10), (-0.07, 0.44, 0.08, 0.10),
            (0.07, 0.44, 0.08, 0.10), (0.19, 0.44, 0.08, 0.10),
            (-0.10, 0.62, 0.07, 0.09), (0.04, 0.62, 0.07, 0.09),
            (-0.03, 0.78, 0.07, 0.09), (-0.05, 0.26, 0.05, 0.08),
        ):
            rect = QRectF(
                cx + wx * half_width, base - (wy + wh) * height,
                ww * half_width, wh * height,
            )
            painter.drawRoundedRect(rect, 1.5, 1.5)


def _mountain_path(width: float, height: float, y_base: float) -> QPainterPath:
    points = [
        (0.00, y_base - height * 0.055), (0.055, y_base - height * 0.025),
        (0.11, y_base - height * 0.085), (0.18, y_base - height * 0.03),
        (0.25, y_base - height * 0.115), (0.33, y_base - height * 0.035),
        (0.42, y_base - height * 0.075), (0.52, y_base - height * 0.02),
        (0.62, y_base - height * 0.115), (0.68, y_base - height * 0.045),
        (0.75, y_base - height * 0.13), (0.84, y_base - height * 0.045),
        (0.91, y_base - height * 0.08), (1.00, y_base - height * 0.03),
    ]
    path = QPainterPath()
    path.moveTo(0, height)
    path.lineTo(points[0][0] * width, points[0][1])
    for x, y in points[1:]:
        path.lineTo(x * width, y)
    path.lineTo(width, height)
    path.closeSubpath()
    return path


def paint_window_backdrop(painter: QPainter, width: float, height: float, dark: bool) -> None:
    """Paints the full-window scene (behind every Fluent widget)."""

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(0, 0, width, height)

    if dark:
        sky = QLinearGradient(0, 0, 0, height)
        sky.setColorAt(0.00, QColor("#050b15"))
        sky.setColorAt(0.43, QColor("#0a1d30"))
        sky.setColorAt(0.78, QColor("#25161b"))
        sky.setColorAt(1.00, QColor("#4a211a"))
        painter.fillRect(rect, sky)

        glow = QRadialGradient(QPointF(width * 0.84, height * 0.76), height * 0.72)
        glow.setColorAt(0.0, QColor(236, 112, 47, 68))
        glow.setColorAt(0.45, QColor(190, 66, 34, 28))
        glow.setColorAt(1.0, QColor(120, 30, 20, 0))
        painter.fillRect(rect, glow)

        # Stars: a quiet upper sky, never in front of content widgets.
        rng = random.Random(1717)
        for index in range(120):
            x = rng.random() * width
            y = rng.random() * height * 0.63
            radius = 0.45 + rng.random() * 1.15
            alpha = int(24 + rng.random() * 105)
            if index % 9 == 0:
                painter.setBrush(QColor(247, 207, 139, min(165, alpha + 40)))
                radius += 0.35
            else:
                painter.setBrush(QColor(201, 223, 248, alpha))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x, y), radius, radius)

        # Floating embers from the Spire's base.
        rng = random.Random(3108)
        for _ in range(46):
            x = width * (0.56 + rng.random() * 0.48)
            y = height * (0.48 + rng.random() * 0.50)
            radius = 0.7 + rng.random() * 1.7
            painter.setBrush(QColor(246, 154, 68, int(20 + rng.random() * 78)))
            painter.drawEllipse(QPointF(x, y), radius, radius)

        # Distant jagged ridge.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(4, 10, 17, 150))
        painter.drawPath(_mountain_path(width, height, height * 0.88))

        # Three tower silhouettes.  The central one reaches into the sky.
        _draw_spire(
            painter, width * 0.775, height * 0.975, height * 0.45, width * 0.028,
            QColor(5, 12, 21, 150), QColor(232, 136, 56, 80),
        )
        _draw_spire(
            painter, width * 0.885, height * 0.995, height * 0.79, width * 0.055,
            QColor(5, 10, 17, 190), QColor(242, 151, 61, 105),
        )
        _draw_spire(
            painter, width * 0.985, height * 0.975, height * 0.39, width * 0.021,
            QColor(5, 12, 20, 160), QColor(232, 136, 56, 55),
        )

        # Thin cold rim-light along the lower sky; it catches the card edges.
        rim = QLinearGradient(0, height * 0.70, 0, height)
        rim.setColorAt(0.0, QColor(255, 174, 86, 0))
        rim.setColorAt(0.55, QColor(255, 174, 86, 14))
        rim.setColorAt(1.0, QColor(255, 174, 86, 0))
        painter.fillRect(QRectF(0, height * 0.70, width, height * 0.30), rim)
        painter.restore()
        return

    # Light theme: dawn parchment, dusty blue ridge and an inked tower.
    sky = QLinearGradient(0, 0, 0, height)
    sky.setColorAt(0.0, QColor("#f5f0e5"))
    sky.setColorAt(0.48, QColor("#e8e1d3"))
    sky.setColorAt(0.82, QColor("#d9c9b1"))
    sky.setColorAt(1.0, QColor("#cbae8e"))
    painter.fillRect(rect, sky)

    glow = QRadialGradient(QPointF(width * 0.83, height * 0.62), height * 0.70)
    glow.setColorAt(0.0, QColor(230, 151, 73, 80))
    glow.setColorAt(0.50, QColor(239, 176, 100, 31))
    glow.setColorAt(1.0, QColor(240, 190, 120, 0))
    painter.fillRect(rect, glow)

    rng = random.Random(221)
    painter.setPen(Qt.PenStyle.NoPen)
    for _ in range(210):
        x = rng.random() * width
        y = rng.random() * height
        radius = 0.35 + rng.random() * 0.9
        painter.setBrush(QColor(98, 78, 56, int(5 + rng.random() * 16)))
        painter.drawEllipse(QPointF(x, y), radius, radius)

    painter.setBrush(QColor(111, 119, 126, 54))
    painter.drawPath(_mountain_path(width, height, height * 0.90))
    _draw_spire(
        painter, width * 0.775, height * 0.975, height * 0.45, width * 0.028,
        QColor(92, 86, 77, 50), QColor(168, 110, 52, 34),
    )
    _draw_spire(
        painter, width * 0.885, height * 0.995, height * 0.79, width * 0.055,
        QColor(77, 76, 71, 70), QColor(155, 94, 41, 60),
    )
    _draw_spire(
        painter, width * 0.985, height * 0.975, height * 0.39, width * 0.021,
        QColor(92, 86, 77, 48), QColor(168, 110, 52, 32),
    )
    painter.restore()


def paint_hero_backdrop(painter: QPainter, width: float, height: float) -> None:
    """The custom-painted hero banner: twilight, mountain and a tall Spire."""

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    rect = QRectF(0, 0, width, height)
    radius = 18.0
    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    painter.setClipPath(clip)

    sky = QLinearGradient(0, 0, width, height)
    sky.setColorAt(0.00, QColor("#071725"))
    sky.setColorAt(0.38, QColor("#0c2a36"))
    sky.setColorAt(0.67, QColor("#3a1820"))
    sky.setColorAt(0.88, QColor("#7b2d1c"))
    sky.setColorAt(1.00, QColor("#a54a21"))
    painter.fillRect(rect, sky)

    glow = QRadialGradient(QPointF(width * 0.82, height * 0.66), height * 1.05)
    glow.setColorAt(0.0, QColor(255, 171, 73, 145))
    glow.setColorAt(0.28, QColor(232, 92, 39, 62))
    glow.setColorAt(1.0, QColor(232, 92, 39, 0))
    painter.fillRect(rect, glow)

    # Stars and drifting embers (very low contrast so type remains readable).
    rng = random.Random(992)
    painter.setPen(Qt.PenStyle.NoPen)
    for index in range(42):
        x = rng.random() * width * 0.82
        y = rng.random() * height * 0.65
        r = 0.4 + rng.random() * 1.35
        painter.setBrush(QColor(214, 235, 255, int(26 + rng.random() * 86)))
        painter.drawEllipse(QPointF(x, y), r, r)
    for _ in range(24):
        x = width * (0.48 + rng.random() * 0.52)
        y = height * (0.42 + rng.random() * 0.56)
        r = 0.8 + rng.random() * 1.8
        painter.setBrush(QColor(255, 181, 92, int(24 + rng.random() * 80)))
        painter.drawEllipse(QPointF(x, y), r, r)

    # Dark mountain line.
    painter.setBrush(QColor(4, 11, 18, 175))
    painter.drawPath(_mountain_path(width, height, height * 0.98))

    # The Spire: rising behind the ascension badge and the "Apotheosis" title.
    spire_x = width - 104
    _draw_spire(
        painter, width - 146, height + 12, height * 0.66, 34,
        QColor(4, 10, 16, 150), QColor(255, 160, 65, 75),
    )
    _draw_spire(
        painter, spire_x, height + 12, height * 1.09, 56,
        QColor(4, 9, 15, 235), QColor(255, 172, 77, 180),
    )
    _draw_spire(
        painter, width - 53, height + 12, height * 0.61, 26,
        QColor(4, 10, 16, 175), QColor(255, 160, 65, 95),
    )

    # Rim light and a fine carved border.
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(238, 187, 104, 95), 1))
    painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)
    painter.restore()
