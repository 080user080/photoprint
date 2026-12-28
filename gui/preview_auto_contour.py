"""Помаранчевий контур знайденого документа на панелі «До»."""

from PyQt6.QtCore import QPoint, QPointF
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF

AUTO_CONTOUR_COLOR = QColor(255, 128, 0)
AUTO_CONTOUR_FILL_ALPHA = 45
AUTO_CONTOUR_LINE_WIDTH = 3

CORNER_COUNT = 4


def _point_on_segment(point: QPoint, start: QPoint, end: QPoint) -> bool:
    cross = (point.x() - start.x()) * (end.y() - start.y()) \
        - (point.y() - start.y()) * (end.x() - start.x())
    if cross != 0:
        return False
    return (
        min(start.x(), end.x()) <= point.x() <= max(start.x(), end.x())
        and min(start.y(), end.y()) <= point.y() <= max(start.y(), end.y())
    )


class AutoContourOverlay:
    """Стан і малювання контуру-пропозиції авто-перспективи.

    Точки зберігаються в координатах зображення (як `_crop_rect` в
    `ImageLabel`); перетворення у widget-координати робить викликач
    через переданий `to_widget`.
    """

    def __init__(self):
        self._points: list[QPoint] = []

    def set(self, points) -> None:
        copied = [QPoint(point) for point in points] if points else []
        self._points = copied if len(copied) == CORNER_COUNT else []

    def clear(self) -> None:
        self._points = []

    def get(self) -> list[QPoint]:
        return [QPoint(point) for point in self._points]

    def is_visible(self) -> bool:
        return len(self._points) == CORNER_COUNT

    def draw(self, painter: QPainter, to_widget) -> None:
        if not self.is_visible():
            return
        polygon = QPolygonF([QPointF(to_widget(point)) for point in self._points])
        fill = QColor(AUTO_CONTOUR_COLOR)
        fill.setAlpha(AUTO_CONTOUR_FILL_ALPHA)
        painter.setBrush(QBrush(fill))
        painter.setPen(QPen(AUTO_CONTOUR_COLOR, AUTO_CONTOUR_LINE_WIDTH))
        painter.drawPolygon(polygon)

    def contains(self, pos: QPoint, to_widget) -> bool:
        """True, якщо widget-точка всередині контуру або на його межі."""
        if not self.is_visible():
            return False
        polygon = [to_widget(point) for point in self._points]
        for i in range(CORNER_COUNT):
            if _point_on_segment(pos, polygon[i], polygon[(i + 1) % CORNER_COUNT]):
                return True
        inside = False
        for i in range(CORNER_COUNT):
            start = polygon[i]
            end = polygon[(i + 1) % CORNER_COUNT]
            if (start.y() > pos.y()) != (end.y() > pos.y()):
                x_at_y = start.x() + (pos.y() - start.y()) * (end.x() - start.x()) / (end.y() - start.y())
                if pos.x() < x_at_y:
                    inside = not inside
        return inside
