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


# Гейт «рівний кадр»: стандартне відхилення аналізованої ч-б копії нижче
# цього — у кадрі немає жодної структури, шукати дорого й марно.
FLAT_STD_THRESHOLD = 5.0
# Мінімальний контраст (у рівнях сірого) вимірюваної сторони кандидата.
EVIDENCE_MIN_SIDE = 12.0
# Кандидат за доказом країв замінює основний результат, лише якщо його
# найслабша вимірювана сторона суттєво сильніша за найслабшу вимірювану
# сторону основного.
EVIDENCE_BETTER_RATIO = 1.4
# Документ великим планом (≥2 сторони впираються в край кадру) часто знімають
# на фоні подібного відтінку — контраст меж слабкий, але межа є. Для таких
# кадрів поріг нижчий.
CLOSEUP_MIN_SIDE = 2.5
CLOSEUP_BORDER_SIDES = 2
# Якщо основний результат — документ великим планом, а знайдений дрібний
# кандидат займає менше половини його площі, це «привид» (наприклад, печатка
# на сторінці): лишаємо великий контур.
CLOSEUP_AREA_PREFERENCE = 0.5


def find_perspective_corners(image: np.ndarray, filename: str | None = None) -> np.ndarray | None:
    """Знаходить 4 кути документа на зображенні.

    Повертає впорядковані точки `[TL, TR, BR, BL]` (float32, форма (4, 2))
    у координатах вхідного `image` або `None`, якщо документ не знайдено.

    Основний детектор (`perspective.auto_detect_corners`) віддає перевагу
    прямокутникам: його скоринг штрафує кути, що не дорівнюють 90°, тож на
    сильно перспективній зйомці він обирає «рамку» замість трапеції. Тому
    результат перевіряється за контрастом сторін і, за потреби, замінюється
    кандидатом, обраним за доказом країв (усі чотири сторони), а не за
    прямокутністю. Рівні кадри без жодної структури відсікаються до пошуку.
    """
    if image is None or getattr(image, "size", 0) == 0:
        return None
    gray, scale = _analysis_gray(image)
    if float(gray.std()) < FLAT_STD_THRESHOLD:
        return None
    primary = perspective.auto_detect_corners(image, filename=filename)
    if primary is not None:
        primary = np.asarray(primary, dtype=np.float32)
        if primary.shape != (4, 2):
            primary = None
    chosen = _choose_corners(gray, scale, primary)
    if chosen is None:
        return None
    ordered = perspective._order_points(chosen).astype(np.float32)
    return _refine_corners_full_res(image, ordered)


def _analysis_gray(image: np.ndarray) -> tuple[np.ndarray, float]:
    """Ч-б копія для оцінки країв: стиснення до ~800 px, як у детектора."""
    h, w = image.shape[:2]
    scale = min(1.0, perspective.MAX_ANALYSIS_DIM / max(h, w))
    small = image if scale == 1.0 else cv2.resize(
        image, (max(1, int(w * scale)), max(1, int(h * scale))),
        interpolation=cv2.INTER_AREA,
    )
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    return cv2.GaussianBlur(gray, (3, 3), 0), scale


def _side_contrasts(gray: np.ndarray, pts: np.ndarray, samples: int = 24) -> list[tuple[float, bool]]:
    """|всередині − зовні| вздовж кожної сторони квадрилатераля.

    Повертає список `(контраст, вимірювана)` для чотирьох сторін. Сторона
    не вимірюється, якщо хоча б одна з двох пар точок (всередині/зовні)
    виходить за межі зображення — так буває, коли межа документа впирається
    у край кадру; таку сторону не можна оскаржити як «без контрасту».

    Зсув від сторони — 1.2% її довжини (мін. 2 px), відбір точок — по
    центральних 76% сторони, щоб кути й сусідні структури не впливали.
    """
    ordered = perspective._order_points(np.asarray(pts, dtype=np.float32))
    h, w = gray.shape[:2]
    contrasts: list[tuple[float, bool]] = []
    for i in range(4):
        p1, p2 = ordered[i], ordered[(i + 1) % 4]
        direction = p2 - p1
        length = float(np.linalg.norm(direction))
        if length < 2:
            contrasts.append((0.0, False))
            continue
        normal = np.array([-direction[1], direction[0]], dtype=np.float64) / length
        if np.dot(ordered.mean(axis=0) - (p1 + p2) / 2, normal) < 0:
            normal = -normal
        offset = max(2.0, 0.012 * length)
        values = []
        measurable = True
        for t in np.linspace(0.12, 0.88, samples):
            point = p1 + t * direction
            inside = point + normal * offset
            outside = point - normal * offset
            xi, yi = int(round(inside[0])), int(round(inside[1]))
            xo, yo = int(round(outside[0])), int(round(outside[1]))
            if not (0 <= xi < w and 0 <= yi < h and 0 <= xo < w and 0 <= yo < h):
                measurable = False
                continue
            values.append(abs(float(gray[yi, xi]) - float(gray[yo, xo])))
        contrasts.append((float(np.mean(values)) if values else 0.0, measurable))
    return contrasts


def _quad_stats(gray: np.ndarray, pts: np.ndarray, scale: float) -> dict:
    """Показники кандидата в просторі аналізу: контраст сторін і площа."""
    scaled = np.asarray(pts, dtype=np.float32) * scale
    contrasts = _side_contrasts(gray, scaled)
    measured = [value for value, ok in contrasts if ok]
    h, w = gray.shape[:2]
    ordered = perspective._order_points(scaled)
    return {
        "min": min(measured) if measured else None,
        "mean": float(np.mean(measured)) if measured else None,
        "border_sides": sum(1 for _, ok in contrasts if not ok),
        "area_ratio": float(cv2.contourArea(ordered)) / float(h * w),
    }


def _is_usable(stats: dict) -> bool:
    """Чи можна довіряти контрасту сторін цього кандидата."""
    if stats["min"] is None:
        return False
    closeup = stats["border_sides"] >= CLOSEUP_BORDER_SIDES
    threshold = CLOSEUP_MIN_SIDE if closeup else EVIDENCE_MIN_SIDE
    return stats["min"] >= threshold


def _find_by_side_evidence(gray: np.ndarray, scale: float) -> np.ndarray | None:
    """Кандидат із найсильнішою найслабшою вимірюваною стороною (у `image`).

    Перебирає ті самі методи, що й основний детектор, але вибирає не за
    скорингом із штрафом за не-90° кути, а за контрастом сторін — трапеція
    документа перемагає прямокутну «рамку».
    """
    clahe_gray = perspective._apply_clahe(gray)
    methods = [
        lambda g: perspective._try_adaptive_threshold(g),
        lambda g: perspective._try_canny(g),
        lambda g: perspective._try_adaptive_threshold(clahe_gray),
        lambda g: perspective._try_canny(clahe_gray),
        lambda g: perspective._try_hough_lines(g),
        lambda g: perspective._try_external_contour(g),
    ]
    best_key: tuple[float, float] | None = None
    best_pts: np.ndarray | None = None
    for method in methods:
        try:
            candidate = method(gray)
        except Exception:
            continue
        if candidate is None:
            continue
        try:
            if perspective._score_quad(candidate, gray.shape) <= 0.0:
                continue
        except Exception:
            continue
        stats = _quad_stats(gray, candidate, 1.0)
        if stats["min"] is None:
            continue
        key = (stats["min"], stats["mean"])
        if best_key is None or key > best_key:
            best_key, best_pts = key, np.asarray(candidate, dtype=np.float32) / scale
    return best_pts


def _choose_corners(
    gray: np.ndarray, scale: float, primary: np.ndarray | None
) -> np.ndarray | None:
    """Обирає між основним результатом і кандидатом за доказом країв.

    Контраст сторін вимірюється лише там, де межа документа лежить усередині
    кадру; сторони, що впираються в край фото, не оскаржуються. Основний
    результат відкидається, коли вимірювана сторона не має контрасту.
    Для документа великим планом (≥2 сторони вперті в край кадру) поріг
    контрасту нижчий, а дрібний «привид» поруч із великим контуром
    (печатка на сторінці) не замінює його.
    """
    evidence = _find_by_side_evidence(gray, scale)
    ev = _quad_stats(gray, evidence, scale) if evidence is not None else None
    pr = _quad_stats(gray, primary, scale) if primary is not None else None
    ev_usable = ev is not None and _is_usable(ev)
    pr_usable = pr is not None and _is_usable(pr)

    if ev_usable and not pr_usable:
        return evidence
    if pr is not None and pr["border_sides"] >= CLOSEUP_BORDER_SIDES and pr_usable:
        if not ev_usable or ev["area_ratio"] < CLOSEUP_AREA_PREFERENCE * pr["area_ratio"]:
            return primary
    if ev_usable and pr_usable and pr["min"] is not None and ev["min"] is not None:
        if (ev["min"] >= EVIDENCE_BETTER_RATIO * pr["min"]
                and ev["mean"] >= pr["mean"]):
            return evidence
    return primary if pr_usable else None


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
