"""
Фокус і підсвітка елементів перспективи: кружечок або кут рамки.

Чиста логіка без Qt-малювання: визначає, який елемент (кружечок перспективи
або кут рамки кадрування) знаходиться під курсором. Кружечок має пріоритет.
"""

from PyQt6.QtCore import QPoint

CORNER_COUNT = 4


def _hit_test(cursor_pos: QPoint, element_pos: QPoint, hit_radius: int) -> bool:
    """Чи потрапляє курсор в зону влучання елемента (манхеттенська відстань)."""
    return (cursor_pos - element_pos).manhattanLength() <= hit_radius


def get_focus_element(
    cursor_pos: QPoint,
    circles_widget: list[QPoint],
    corners_widget: list[QPoint],
    circle_hit_radius: int,
    corner_hit_radius: int,
) -> tuple[str | None, int]:
    """Визначає, який елемент у фокусі: кружечок або кут рамки.

    Кружечок має пріоритет: якщо курсор на кружечку — повертає ('circle', i).
    Інакше, якщо на куті рамки — ('corner', i). Інакше — (None, -1).
    """
    # Кружечок має пріоритет
    for i in range(CORNER_COUNT):
        if i < len(circles_widget) and _hit_test(cursor_pos, circles_widget[i], circle_hit_radius):
            return ('circle', i)
    # Потім кут рамки
    for i in range(CORNER_COUNT):
        if i < len(corners_widget) and _hit_test(cursor_pos, corners_widget[i], corner_hit_radius):
            return ('corner', i)
    return (None, -1)
