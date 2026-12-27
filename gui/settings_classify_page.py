"""
Сторінка налаштувань класифікації документів.

Винесена з вікна налаштувань (зразок — settings_tests_page.py): вікно лишається
точкою інтеграції сторінок, а не місцем накопичення їхньої побудови.
"""

from PyQt6.QtWidgets import (
    QDoubleSpinBox, QFormLayout, QGroupBox, QSpinBox, QWidget,
)

from gui.settings_constants import (
    BW_STD_DECIMALS, BW_STD_MAX, BW_STD_MIN, BW_STD_STEP,
    EDGE_RATIO_DECIMALS, EDGE_RATIO_MAX, EDGE_RATIO_MIN, EDGE_RATIO_STEP,
    LINE_COUNT_MAX, LINE_COUNT_MIN,
)


def build_classify_page(groupbox_style: str, spinbox_min_width: int):
    """Сторінка класифікації — пороги визначення типу документа.

    Повертає (box, spin_bw_std, spin_edge_ratio, spin_line_count).
    """
    box = QGroupBox("Класифікація документів")
    box.setStyleSheet(groupbox_style)
    form = QFormLayout(box)

    spin_bw_std = QDoubleSpinBox()
    spin_bw_std.setRange(BW_STD_MIN, BW_STD_MAX)
    spin_bw_std.setSingleStep(BW_STD_STEP)
    spin_bw_std.setDecimals(BW_STD_DECIMALS)
    spin_bw_std.setMinimumWidth(spinbox_min_width)

    spin_edge_ratio = QDoubleSpinBox()
    spin_edge_ratio.setRange(EDGE_RATIO_MIN, EDGE_RATIO_MAX)
    spin_edge_ratio.setSingleStep(EDGE_RATIO_STEP)
    spin_edge_ratio.setDecimals(EDGE_RATIO_DECIMALS)
    spin_edge_ratio.setMinimumWidth(spinbox_min_width)

    spin_line_count = QSpinBox()
    spin_line_count.setRange(LINE_COUNT_MIN, LINE_COUNT_MAX)
    spin_line_count.setMinimumWidth(spinbox_min_width)

    form.addRow("Поріг std(a,b) для ЧБ:",    spin_bw_std)
    form.addRow("Мін. частка країв (0–1):",   spin_edge_ratio)
    form.addRow("Мін. кількість ліній:",      spin_line_count)

    return box, spin_bw_std, spin_edge_ratio, spin_line_count
