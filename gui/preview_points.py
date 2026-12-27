"""
Координати точок на панелях перегляду та фіксація розміру панелей.

Чиста допоміжна логіка, винесена з головного вікна: перерахунок кутів
між простір зображення і простір прев'ю, типові кути та заморожування
панелей під час редагування перспективи.
"""

from collections.abc import Iterable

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


def scale_corners_between_spaces(
    corners: np.ndarray,
    from_shape,
    to_shape,
) -> np.ndarray:
    """Пропорційно переносить кути між просторами двох зображень."""
    scaled = np.array(corners, dtype=np.float32, copy=True)
    if scaled.size == 0 or tuple(from_shape[:2]) == tuple(to_shape[:2]):
        return scaled
    scaled[:, 0] *= to_shape[1] / from_shape[1]
    scaled[:, 1] *= to_shape[0] / from_shape[0]
    return scaled


def show_perspective_points(preview_panel, corners, base_for_perspective,
                            orig, status_msg, set_status) -> None:
    """Показує точки перспективи на панелі «ДО».

    Панель «ДО» завжди містить оригінал файлу; кути, задані у просторі
    _base_for_perspective, пропорційно переносяться в простір оригіналу."""
    if base_for_perspective is None:
        return
    display = orig if orig is not None else base_for_perspective
    preview_panel.set_before(image_utils.make_preview(display))
    display_corners = scale_corners_between_spaces(
        corners, base_for_perspective.shape, display.shape
    )
    pts = corners_to_preview_pts(display_corners, display)
    preview_panel.enable_perspective_edit(pts)
    set_status(status_msg)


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
