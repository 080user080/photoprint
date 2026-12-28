"""Правило кута crop-рамки: підтяжка до задіяних (detached) кружечків.

Чиста логика без Qt-малювання: при русі задіяного кружечка рамка
кадрування стає щільною навколо задіяних кружечків — кожну сторону
визначає крайня координата задіяних кружечків цієї сторони; сторони
без задіяних кружечків лишаються без змін. Якщо щільна рамка менша
за мінімум — розширюється до протилежного краю (наявний спосіб
`_apply_crop_drag`), не виштовхуючи кружечки назовні.
"""

from PyQt6.QtCore import QPoint

CORNER_COUNT = 4


def snap_crop_rect_to_detached(
    crop_rect: list[QPoint],
    persp_points: list[QPoint],
    persp_detached: list[bool],
    min_size: int,
) -> list[QPoint]:
    """Повертає нову рамку, щільну до задіяних кружечків (порядок [TL, TR, BR, BL])."""
    if len(crop_rect) != CORNER_COUNT or len(persp_points) != CORNER_COUNT:
        return list(crop_rect)
    det = persp_detached
    pts = persp_points
    xs = [p.x() for p in crop_rect]
    ys = [p.y() for p in crop_rect]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    # Сторони з задіяними кружечками стають на крайню координату задіяних
    # кружечків цієї сторони; сторони без задіяних лишаються без змін.
    if det[0] or det[3]:
        x_min = min(pts[i].x() for i in (0, 3) if det[i])
    if det[1] or det[2]:
        x_max = max(pts[i].x() for i in (1, 2) if det[i])
    if det[0] or det[1]:
        y_min = min(pts[i].y() for i in (0, 1) if det[i])
    if det[2] or det[3]:
        y_max = max(pts[i].y() for i in (2, 3) if det[i])
    if x_max - x_min < min_size:
        # Розширюємо вільну сторону (без задіяних кружечків); якщо задіяні
        # обидві — розширюємо симетрично навколо центру, кружечки лишаються
        # усередині.
        if (det[0] or det[3]) and not (det[1] or det[2]):
            x_max = x_min + min_size
        elif (det[1] or det[2]) and not (det[0] or det[3]):
            x_min = x_max - min_size
        else:
            center = (x_min + x_max) // 2
            x_min = center - min_size // 2
            x_max = center + min_size // 2
    if y_max - y_min < min_size:
        if (det[0] or det[1]) and not (det[2] or det[3]):
            y_max = y_min + min_size
        elif (det[2] or det[3]) and not (det[0] or det[1]):
            y_min = y_max - min_size
        else:
            center = (y_min + y_max) // 2
            y_min = center - min_size // 2
            y_max = center + min_size // 2
    return [
        QPoint(x_min, y_min), QPoint(x_max, y_min),
        QPoint(x_max, y_max), QPoint(x_min, y_max),
    ]
