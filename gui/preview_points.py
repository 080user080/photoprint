"""
Координати точок на панелях перегляду та фіксація розміру панелей.

Чиста допоміжна логіка, винесена з головного вікна: перерахунок кутів
між простір зображення і простір прев'ю, типові кути та заморожування
панелей під час редагування перспективи.
"""

from typing import Iterable

import numpy as np
from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QSizePolicy

from utils import image_utils
from utils.coord_transform import image_to_preview_points, preview_to_image_points


def corners_to_preview_pts(
    corners: np.ndarray,
    source: np.ndarray,
) -> list[QPoint]:
    """Масштабує кути з простору source у простір make_preview(source)."""
    prev = image_utils.make_preview(source)
    points = image_to_preview_points(
        corners, source.shape[:2], prev.shape[:2]
    )
    return [QPoint(int(point[0]), int(point[1])) for point in points]


def preview_pts_to_corners(
    points: Iterable[QPoint],
    source: np.ndarray,
) -> np.ndarray:
    """Масштабує точки з простору make_preview(source) у простір source."""
    prev = image_utils.make_preview(source)
    values = [[point.x(), point.y()] for point in points]
    return preview_to_image_points(values, source.shape[:2], prev.shape[:2])


def validate_corners_in_bounds(corners: np.ndarray, image: np.ndarray) -> bool:
    """Перевіряє чи всі кути в межах [-20%, 120%] розміру зображення."""
    h, w = image.shape[:2]
    for c in corners:
        if c[0] < -w * 0.2 or c[0] > w * 1.2 or c[1] < -h * 0.2 or c[1] > h * 1.2:
            return False
    return True


def default_perspective_corners(image: np.ndarray) -> np.ndarray:
    """Повертає кути 80% центру зображення (10% відступ з кожного краю)."""
    h, w = image.shape[:2]
    margin_x = int(w * 0.10)
    margin_y = int(h * 0.10)
    return np.array([
        [margin_x, margin_y],
        [w - margin_x, margin_y],
        [w - margin_x, h - margin_y],
        [margin_x, h - margin_y],
    ], dtype=np.float32)


def full_frame_crop_corners(image: np.ndarray) -> np.ndarray:
    """Повертає 4 кути точно по межах зображення."""
    h, w = image.shape[:2]
    return np.array([
        [0, 0],
        [w - 1, 0],
        [w - 1, h - 1],
        [0, h - 1],
    ], dtype=np.float32)


def freeze_preview_panels(preview_panel) -> None:
    """Фіксує розмір панелей прев'ю під час редагування перспективи."""
    for panel in (preview_panel._before, preview_panel._after):
        panel.setFixedSize(panel.size())


def unfreeze_preview_panels(preview_panel) -> None:
    """Відновлює автоматичний ресайз панелей прев'ю."""
    for panel in (preview_panel._before, preview_panel._after):
        panel.setMinimumSize(280, 280)
        panel.setMaximumSize(16777215, 16777215)
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
