"""Малювання хендлів кадрування та кружечків перспективи на панелі прев'ю."""

from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen

LINE_WIDTH = 2
LINE_ALPHA = 200
SHADOW_ALPHA = 80
SHADOW_OFFSET = 2
CORNER_COUNT = 4

CROP_HANDLE_ARM_LENGTH = 20   # довжина "плеча" кутової дужки у widget-пікселях
CROP_HANDLE_THICKNESS = 3     # товщина лінії дужки
CROP_HANDLE_COLOR = QColor(255, 200, 0)  # насичений жовто-оранжевий

PERSP_HANDLE_RADIUS = 9           # радіус кружечка у widget-пікселях
PERSP_HANDLE_COLOR_LINKED = QColor(120, 200, 255)    # світло-блакитний — прив'язаний до рамки
PERSP_HANDLE_COLOR_DETACHED = QColor(255, 90, 200)   # яскраво-рожевий — відв'язаний
PERSP_HANDLE_FILL_ALPHA = 140     # прозорість заливки кружечка


def persp_guide_points(crop_rect, persp_points, persp_detached, to_widget) -> list[QPoint]:
    """Widget-точки перспективної направляючої.

    Прив'язані точки малюються по кутах crop-рамки, а відв'язані — по
    власних координатах. Так лінія збігається з рамкою до моменту, коли
    користувач свідомо від'єднав конкретний перспективний кружечок.
    """
    if len(crop_rect) != CORNER_COUNT:
        return [to_widget(point) for point in persp_points]
    return [
        to_widget(
            crop_rect[i] if not persp_detached[i] else persp_points[i]
        )
        for i in range(CORNER_COUNT)
    ]


def draw_crop_handles(painter: QPainter, crop_rect, to_widget) -> None:
    """Прямокутник кадрування та кутові дужки-хендли у формі букви «Г».

    Дужки виходять з кожного кута всередину прямокутника (напрямок
    обчислюється динамічно за напрямком до центру фігури).
    """
    # Пунктирна рамка по 4 сторонах
    pen = QPen(QColor(255, 255, 255, LINE_ALPHA), LINE_WIDTH, Qt.PenStyle.DashLine)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(CORNER_COUNT):
        painter.drawLine(to_widget(crop_rect[i]), to_widget(crop_rect[(i + 1) % CORNER_COUNT]))

    # Центр прямокутника (у widget-координатах) — для напрямку дужок
    pts = [to_widget(p) for p in crop_rect]
    cx = sum(p.x() for p in pts) // CORNER_COUNT
    cy = sum(p.y() for p in pts) // CORNER_COUNT

    # Кутові дужки-хендли
    for dp in pts:
        # Напрямок до центру (нормалізований до ±1 по кожній осі)
        dx = 1 if cx > dp.x() else -1
        dy = 1 if cy > dp.y() else -1
        # Тінь
        painter.setPen(QPen(QColor(0, 0, 0, SHADOW_ALPHA), CROP_HANDLE_THICKNESS))
        painter.drawLine(dp.x() + SHADOW_OFFSET, dp.y() + SHADOW_OFFSET,
                         dp.x() + dx * CROP_HANDLE_ARM_LENGTH + SHADOW_OFFSET,
                         dp.y() + SHADOW_OFFSET)
        painter.drawLine(dp.x() + SHADOW_OFFSET, dp.y() + SHADOW_OFFSET,
                         dp.x() + SHADOW_OFFSET,
                         dp.y() + dy * CROP_HANDLE_ARM_LENGTH + SHADOW_OFFSET)
        # Основний колір
        painter.setPen(QPen(CROP_HANDLE_COLOR, CROP_HANDLE_THICKNESS))
        painter.drawLine(dp.x(), dp.y(),
                         dp.x() + dx * CROP_HANDLE_ARM_LENGTH, dp.y())
        painter.drawLine(dp.x(), dp.y(),
                         dp.x(), dp.y() + dy * CROP_HANDLE_ARM_LENGTH)


def draw_persp_handles(painter: QPainter, persp_points, persp_detached, guide_points, to_widget) -> None:
    """4 кружечки-хендли перспективи.

    Колір кружечка залежить від прапорця detached: LINKED (світло-блакитний) —
    ще слідує за рамкою, DETACHED (яскраво-рожевий) — вже незалежний.
    """
    # Для прив'язаних кружечків направляюча проходить точно по лінії
    # рамки кадрування, хоча сам центр кружечка залишається трохи
    # всередині, щоб не перекриватися з кутовою дужкою crop.
    guide_pen = QPen(
        QColor(PERSP_HANDLE_COLOR_LINKED.red(),
               PERSP_HANDLE_COLOR_LINKED.green(),
               PERSP_HANDLE_COLOR_LINKED.blue(), LINE_ALPHA),
        LINE_WIDTH,
        Qt.PenStyle.DashLine,
    )
    painter.setPen(guide_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(CORNER_COUNT):
        painter.drawLine(guide_points[i], guide_points[(i + 1) % CORNER_COUNT])

    for i, pt in enumerate(persp_points):
        dp = to_widget(pt)
        color = PERSP_HANDLE_COLOR_DETACHED if persp_detached[i] else PERSP_HANDLE_COLOR_LINKED
        # Тінь
        painter.setBrush(QBrush(QColor(0, 0, 0, SHADOW_ALPHA)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(dp.x() - PERSP_HANDLE_RADIUS + SHADOW_OFFSET,
                            dp.y() - PERSP_HANDLE_RADIUS + SHADOW_OFFSET,
                            PERSP_HANDLE_RADIUS * 2, PERSP_HANDLE_RADIUS * 2)
        # Кружечок: напівпрозора заливка + білий контур
        fill = QColor(color)
        fill.setAlpha(PERSP_HANDLE_FILL_ALPHA)
        painter.setBrush(QBrush(fill))
        painter.setPen(QPen(QColor(255, 255, 255), LINE_WIDTH))
        painter.drawEllipse(dp.x() - PERSP_HANDLE_RADIUS,
                            dp.y() - PERSP_HANDLE_RADIUS,
                            PERSP_HANDLE_RADIUS * 2, PERSP_HANDLE_RADIUS * 2)
