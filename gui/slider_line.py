"""
Товстий лінійний слайдер: смуга, що заповнюється від нуля до значення.
"""

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QEvent
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QBrush, QPaintEvent, QMouseEvent, QKeyEvent, QWheelEvent, QEnterEvent, QFocusEvent
from PyQt6.QtWidgets import QWidget

# Візуальні константи (логічні пікселі; на HiDPI QPainter сам домножує на DPR)
LINE_THICKNESS = 15.0
WIDGET_HEIGHT = 28
TRACK_MARGIN = 8.0
HANDLE_RADIUS = 8.0
OUTLINE_PADDING = 4.0
OUTLINE_WIDTH = 2.0

TRACK_COLOR = QColor("#D9DEE6")
FILL_COLOR = QColor("#4A7FC1")
ZERO_TICK_COLOR = QColor("#8A94A6")
HANDLE_FILL_COLOR = QColor("#FFFFFF")
OUTLINE_COLOR = QColor("#111111")

DEFAULT_SCALE = 100


class SliderLine(QWidget):
    """Смуга-слайдер: значення встановлюється натиском/перетягуванням у будь-якій точці.

    Уніполярні діапазони (min >= 0) заповнюються зліва, біполярні —
    від нульової точки (з (0 - min) / (max - min)) у бік значення.
    Всередині значення зберігається цілим у масштабі ×100, як у QSlider.
    """

    changed = pyqtSignal(float)
    pressed = pyqtSignal()
    released = pyqtSignal()

    def __init__(
        self,
        min_val: float,
        max_val: float,
        default: float,
        scale: int = DEFAULT_SCALE,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        if max_val <= min_val:
            raise ValueError("max_val має бути більшим за min_val")
        self._min_val = float(min_val)
        self._max_val = float(max_val)
        self._default = float(default)
        self._scale = scale
        self._min_raw = round(min_val * scale)
        self._max_raw = round(max_val * scale)
        self._raw = self._clamp_raw(round(default * scale))
        self._dragging = False
        self._hovered = False

        self.setFixedHeight(WIDGET_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # Курсор не змінюємо: лишається звичайна стрілка, редагування показує обводка

    # --- значення ---

    def value(self) -> float:
        return self._raw / self._scale

    def set_value(self, v: float, silent: bool = False) -> None:
        self._apply_raw(round(v * self._scale), emit=not silent)

    def reset(self) -> None:
        self.set_value(self._default, silent=True)

    def _clamp_raw(self, raw: int) -> int:
        return max(self._min_raw, min(self._max_raw, raw))

    def _apply_raw(self, raw: int, emit: bool = True) -> bool:
        raw = self._clamp_raw(raw)
        if raw == self._raw:
            return False
        self._raw = raw
        self.update()
        if emit:
            self.changed.emit(self.value())
        return True

    # --- геометрія ---

    def _track_rect(self) -> QRectF:
        thickness = LINE_THICKNESS
        top = (self.height() - thickness) / 2.0
        return QRectF(TRACK_MARGIN, top, max(0.0, self.width() - 2 * TRACK_MARGIN), thickness)

    def _show_outline(self) -> bool:
        # Обводка навколо слайдера, коли його редагують: тягнуть мишею, навели або сфокусували
        return self._dragging or self._hovered or self.hasFocus()

    def _outline_rect(self) -> QRectF:
        return self._track_rect().adjusted(-OUTLINE_PADDING, -OUTLINE_PADDING, OUTLINE_PADDING, OUTLINE_PADDING)

    def _zero_fraction(self) -> float:
        span = self._max_val - self._min_val
        if span <= 0:
            return 0.0
        return max(0.0, min(1.0, (0.0 - self._min_val) / span))

    def _fraction_from_raw(self, raw: int) -> float:
        span = self._max_raw - self._min_raw
        if span <= 0:
            return 0.0
        return (raw - self._min_raw) / span

    def _value_from_x(self, x: float) -> float:
        rect = self._track_rect()
        if rect.width() <= 0:
            return self.value()
        frac = max(0.0, min(1.0, (x - rect.left()) / rect.width()))
        raw = self._clamp_raw(self._min_raw + round(frac * (self._max_raw - self._min_raw)))
        return raw / self._scale

    def _set_from_x(self, x: float) -> None:
        self._apply_raw(round(self._value_from_x(x) * self._scale), emit=True)

    # --- малювання ---

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        rect = self._track_rect()
        if rect.width() <= 0:
            return
        zero_x = rect.left() + self._zero_fraction() * rect.width()
        value_x = rect.left() + self._fraction_from_raw(self._raw) * rect.width()
        center_y = rect.center().y()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        track_path = QPainterPath()
        track_path.addRoundedRect(rect, rect.height() / 2.0, rect.height() / 2.0)

        # Фонова смуга
        painter.fillPath(track_path, QBrush(TRACK_COLOR))

        # Заповнення від нуля до значення (обрізане закругленою смугою)
        painter.save()
        painter.setClipPath(track_path)
        fill_left = min(zero_x, value_x)
        fill_right = max(zero_x, value_x)
        painter.fillRect(QRectF(fill_left, rect.top(), fill_right - fill_left, rect.height()), QBrush(FILL_COLOR))
        painter.restore()

        # Позначка нуля (лише всередині смуги)
        if rect.left() + 1 < zero_x < rect.right() - 1:
            pen = QPen(ZERO_TICK_COLOR)
            pen.setWidthF(2.0)
            painter.setPen(pen)
            painter.drawLine(QPointF(zero_x, rect.top()), QPointF(zero_x, rect.bottom()))
            painter.setPen(Qt.PenStyle.NoPen)

        # Контрастна обводка навколо слайдера, коли його редагують
        if self._show_outline():
            outline = self._outline_rect()
            outline_path = QPainterPath()
            radius = outline.height() / 2.0
            outline_path.addRoundedRect(outline, radius, radius)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(OUTLINE_COLOR, OUTLINE_WIDTH))
            painter.drawPath(outline_path)

        # Ручка — маленьке коло в точці значення
        painter.setBrush(QBrush(HANDLE_FILL_COLOR))
        painter.setPen(QPen(FILL_COLOR, 2.0))
        painter.drawEllipse(QPointF(value_x, center_y), HANDLE_RADIUS, HANDLE_RADIUS)
        painter.end()

    # --- миша ---

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event: QFocusEvent) -> None:
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.update()
        super().focusOutEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        # Спочатку pressed (знімок undo бере стан ДО зміни), потім нове значення
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._dragging = True
        self.grabMouse()
        self.pressed.emit()
        self._set_from_x(event.position().x())
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self._set_from_x(event.position().x())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._dragging:
            super().mouseReleaseEvent(event)
            return
        self._set_from_x(event.position().x())
        self._dragging = False
        self.releaseMouse()
        self.released.emit()
        event.accept()

    # --- клавіатура та колесо (доступність, як у QSlider) ---

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            self._apply_raw(self._raw + 1)
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            self._apply_raw(self._raw - 1)
        elif key == Qt.Key.Key_Home:
            self._apply_raw(self._min_raw)
        elif key == Qt.Key.Key_End:
            self._apply_raw(self._max_raw)
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            super().wheelEvent(event)
            return
        steps = int(delta / 120) or (1 if delta > 0 else -1)
        self._apply_raw(self._raw + steps)
        event.accept()
