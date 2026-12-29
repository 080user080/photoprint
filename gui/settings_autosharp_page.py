"""
Сторінка налаштувань авто-різкості.

Винесена з вікна налаштувань (зразок — settings_classify_page.py): вікно
лишається точкою інтеграції сторінок, а не місцем накопичення їхньої побудови.
"""

from PyQt6.QtWidgets import QDoubleSpinBox, QFormLayout, QGroupBox

from gui.settings_constants import (
    AUTOSHARP_MAX_DECIMALS, AUTOSHARP_MAX_MAX, AUTOSHARP_MAX_MIN,
    AUTOSHARP_MAX_STEP, AUTOSHARP_THRESH_DECIMALS, AUTOSHARP_THRESH_MAX,
    AUTOSHARP_THRESH_MIN, AUTOSHARP_THRESH_STEP,
)


def build_autosharp_page(groupbox_style: str, spinbox_min_width: int):
    """Сторінка авто-різкості — поріг і максимальна сила.

    Повертає (box, spin_thresh, spin_max).
    """
    box = QGroupBox("Авто-різкість")
    box.setStyleSheet(groupbox_style)
    form = QFormLayout(box)

    spin_thresh = QDoubleSpinBox()
    spin_thresh.setRange(AUTOSHARP_THRESH_MIN, AUTOSHARP_THRESH_MAX)
    spin_thresh.setSingleStep(AUTOSHARP_THRESH_STEP)
    spin_thresh.setDecimals(AUTOSHARP_THRESH_DECIMALS)
    spin_thresh.setMinimumWidth(spinbox_min_width)

    spin_max = QDoubleSpinBox()
    spin_max.setRange(AUTOSHARP_MAX_MIN, AUTOSHARP_MAX_MAX)
    spin_max.setSingleStep(AUTOSHARP_MAX_STEP)
    spin_max.setDecimals(AUTOSHARP_MAX_DECIMALS)
    spin_max.setMinimumWidth(spinbox_min_width)

    form.addRow("Поріг Laplacian variance:", spin_thresh)
    form.addRow("Макс. сила різкості (0–1):", spin_max)

    return box, spin_thresh, spin_max
