"""Авто-перспектива на базі crop-інструменту: пошук кутів документа.

Координати завжди в системі координат вхідного `image` (не preview);
масштабування в preview-простір — відповідальність GUI-шару.
"""

import cv2
import numpy as np

from processing import perspective

# Піврозмір вікна уточнення кутів, частка від меншої сторони зображення.
# Достатньо велике, щоб захопити межу документа, і достатньо мале, щоб не
# злипнутись із внутрішнім текстом. Виміряно: 0.04 зменшує помилку кута
# на великих фото з ~14 px (уточнення на стисненій копії) до <1.5 px.
CORNER_REFINE_WIN_RATIO = 0.04
CORNER_REFINE_MAX_ITER = 30
CORNER_REFINE_EPS = 0.01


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
    ordered = perspective._order_points(pts).astype(np.float32)
    return _refine_corners_full_res(image, ordered)


def _refine_corners_full_res(image: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Уточнює положення кутів у ПОВНІЙ роздільній здатності вхідного `image`.

    Груба детекція (`perspective.auto_detect_corners`) аналізує стиснену до
    ~800 px копію, тож точність кутів обмежена цією шкалою: на великих фото
    кути «плавають» на ~10–14 px після масштабування назад. `cornerSubPix` по
    повнорозмірній ч-б копії притягує кожен кут до реальної межі документа.

    Захист: кут, що змістився далі за вікно уточнення (зайшов на чужу
    структуру — текст, тінь), лишається грубим. Помилка OpenCV не валить
    пошук — повертаємо вхідні точки.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    h, w = gray.shape[:2]
    win = max(3, int(min(h, w) * CORNER_REFINE_WIN_RATIO))
    criteria = (
        cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER,
        CORNER_REFINE_MAX_ITER,
        CORNER_REFINE_EPS,
    )
    coarse = np.asarray(pts, dtype=np.float32).reshape(-1, 2)
    try:
        refined = cv2.cornerSubPix(
            gray, coarse.reshape(-1, 1, 2).copy(), (win, win), (-1, -1), criteria
        ).reshape(-1, 2).astype(np.float32)
    except cv2.error:
        return coarse
    # Запобіжник: надмірний зсув = кут сів на чужу структуру, тримаємо грубий.
    moved = np.linalg.norm(refined - coarse, axis=1)
    refined[moved > win] = coarse[moved > win]
    return refined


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
