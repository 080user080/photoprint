"""
Сітка «шість квадратів» — перегляд оригіналу та п'яти варіантів обробки.

Заміна вигляду До/Після: 6 тайлів (2 колонки × 3 рядки), без підписів.
Лівий стовпець зверху вниз: оригінал, різкість, контраст+різкість;
правий: контраст, «для мутного», автофікс. Вибір — клік по тайлу
(сигнал variant_selected); hover — лише підсвічування.
"""

from typing import Optional

import cv2
import numpy as np
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QGridLayout, QLabel, QSizePolicy, QWidget

# Порядок тайлів у сітці: (рядок, стовпець) згідно з планом
GRID_POSITIONS = {
    "original": (0, 0),
    "sharpen": (1, 0),
    "contrast_sharpen": (2, 0),
    "contrast": (0, 1),
    "blur": (1, 1),
    "autofix": (2, 1),
}

ORIGINAL_KEY = "original"

TILE_MIN_WIDTH = 180
TILE_MIN_HEIGHT = 130
GRID_SPACING = 6
PLACEHOLDER_TEXT = "…"
_STYLE_BORDER_NORMAL = "border: 2px solid #555555;"
_STYLE_BORDER_HOVER = "border: 2px solid #4FA3D1;"
_STYLE_BASE = "border-radius: 4px; background: #2E2E2E;"


def np_to_pixmap(image: np.ndarray) -> QPixmap:
    """BGR numpy → QPixmap (зменшення робить викликач — тут лише вивід)."""
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    data = rgb.data.tobytes()   # буфер тримаємо до копіювання в QPixmap
    qimg = QImage(data, w, h, ch * w, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg)


class _Tile(QLabel):
    """Один квадрат сітки: показує зображення або заглушку, підсвічується на hover."""

    clicked = pyqtSignal(str)

    def __init__(self, key: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._key = key
        self._pixmap: Optional[QPixmap] = None
        self.setMinimumSize(TILE_MIN_WIDTH, TILE_MIN_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_image()

    def sizeHint(self):
        """Однаковий для всіх тайлів.

        Типовий sizeHint QLabel слідує за pixmap — заповнений тайл ставав
        вищим за порожній, і рядки сітки залишались нерівними навіть після
        повного заповнення."""
        return QSize(self.minimumWidth(), self.minimumHeight())

    def _apply_style(self, hover: bool):
        border = _STYLE_BORDER_HOVER if hover else _STYLE_BORDER_NORMAL
        self.setStyleSheet(border + _STYLE_BASE)

    def set_image(self, image: np.ndarray):
        self._pixmap = np_to_pixmap(image)
        self.setText("")
        self._apply_style(hover=False)
        self._scale_pixmap()

    def clear_image(self):
        self._pixmap = None
        self.setText(PLACEHOLDER_TEXT)
        self.setStyleSheet(_STYLE_BORDER_NORMAL + _STYLE_BASE + " color: #888888; font-size: 20px;")

    def _scale_pixmap(self):
        if self._pixmap is None:
            return
        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._scale_pixmap()

    def enterEvent(self, event):
        self._apply_style(hover=True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._apply_style(hover=False)
        if self._pixmap is None:
            self.setStyleSheet(_STYLE_BORDER_NORMAL + _STYLE_BASE + " color: #888888; font-size: 20px;")
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._key)
        super().mousePressEvent(event)


class SixGridWidget(QWidget):
    """Сітка 2×3: оригінал і п'ять варіантів. Клік по тайлу — вибір варіанта."""

    variant_selected = pyqtSignal(str)   # ключ варіанта ("original" або один із 5)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QGridLayout(self)
        layout.setSpacing(GRID_SPACING)
        # Рівномірний поділ: кожен рядок і стовпець отримує свою частку
        # простору незалежно від того, чи вже заповнений тайл.
        for row in range(3):
            layout.setRowStretch(row, 1)
        for col in range(2):
            layout.setColumnStretch(col, 1)
        self._tiles = {}
        for key, (row, col) in GRID_POSITIONS.items():
            tile = _Tile(key)
            tile.clicked.connect(self.variant_selected)
            layout.addWidget(tile, row, col)
            self._tiles[key] = tile

    def set_original(self, image: np.ndarray):
        """Показує оригінал у верхньому лівому тайлі."""
        self._tiles[ORIGINAL_KEY].set_image(image)

    def set_variant(self, key: str, image: np.ndarray):
        """Заповнює тайл варіанта (викликається по мірі готовності кожного)."""
        tile = self._tiles.get(key)
        if tile is not None:
            tile.set_image(image)

    def reset_variants(self):
        """Повертає тайли варіантів до заглушки (новий файл або скасування)."""
        for key, tile in self._tiles.items():
            if key != ORIGINAL_KEY:
                tile.clear_image()

    def reset_all(self):
        """Повний скид: і оригінал, і варіанти."""
        for tile in self._tiles.values():
            tile.clear_image()
