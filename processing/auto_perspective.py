"""Авто-перспектива на базі crop-інструменту: пошук кутів документа.

Координати завжди в системі координат вхідного `image` (не preview);
масштабування в preview-простір — відповідальність GUI-шару.
"""

import numpy as np

from processing import perspective


def find_perspective_corners(image: np.ndarray, filename: str | None = None) -> np.ndarray | None:
    """Знаходить 4 кути документа на зображенні.

    Повертає впорядковані точки `[TL, TR, BR, BL]` (float32, форма (4, 2))
    у координатах вхідного `image` або `None`, якщо документ не знайдено.
    """
    if image is None or getattr(image, "size", 0) == 0:
        return None
    corners = perspective.auto_detect_corners(image, filename=filename)
    if corners is None:
        return None
    pts = np.asarray(corners, dtype=np.float32)
    if pts.shape != (4, 2):
        return None
    return perspective._order_points(pts).astype(np.float32)


def corners_to_bounding_crop_rect(
    corners: np.ndarray, image_shape: tuple[int, int]
) -> np.ndarray:
    """Рахує щільний осьовирівняний bounding box навколо 4 кутів документа.

    Результат у той самий формат, що й рамка кадрування: `[TL, TR, BR, BL]`.
    Жорстко в межі фото не клампиться: детектований кут може бути трохи
    за фото, і це припустимий вхід для GUI (там діє запас ±20%);
    `image_shape` лишено в сигнатурі для симетрії з викликачами.
    """
    pts = np.asarray(corners, dtype=np.float32)
    if pts.shape != (4, 2):
        raise ValueError("Для bounding crop-рамки потрібно рівно 4 точки")
    x_min = float(pts[:, 0].min())
    x_max = float(pts[:, 0].max())
    y_min = float(pts[:, 1].min())
    y_max = float(pts[:, 1].max())
    return np.array([
        [x_min, y_min],
        [x_max, y_min],
        [x_max, y_max],
        [x_min, y_max],
    ], dtype=np.float32)
