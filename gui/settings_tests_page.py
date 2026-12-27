"""
Сторінка налаштувань тестових зображень.

Винесена з вікна налаштувань, щоб вікно лишалося точкою інтеграції
сторінок, а не місцем накопичення їхньої побудови.
"""

from collections.abc import Callable

from PyQt6.QtWidgets import (
    QCheckBox, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QWidget,
)


def build_tests_page(on_browse: Callable, groupbox_style: str,
                     browse_button_width: int) -> tuple[QWidget, QCheckBox, QLineEdit]:
    """Сторінка тестових зображень — автозавантаження при старті."""
    box = QGroupBox("Тестові зображення")
    box.setStyleSheet(groupbox_style)
    form = QFormLayout(box)

    cb_test_images = QCheckBox()
    cb_test_images.setToolTip(
        "При старті програми автоматично завантажувати в чергу\n"
        "зображення з тестової папки."
    )
    form.addRow("Завантажувати тестові зображення при старті:", cb_test_images)

    edit_test_folder = QLineEdit()
    edit_test_folder.setPlaceholderText("(порожньо = <корінь проєкту>/tests/test_images)")
    edit_test_folder.setToolTip(
        "Шлях до папки з тестовими зображеннями.\n"
        "Порожнє поле = використовується стандартна папка tests/test_images."
    )
    btn_browse = QPushButton("…")
    btn_browse.setFixedWidth(browse_button_width)
    btn_browse.clicked.connect(on_browse)

    folder_row = QHBoxLayout()
    folder_row.addWidget(edit_test_folder)
    folder_row.addWidget(btn_browse)
    form.addRow("Папка тестових зображень:", folder_row)

    desc = QLabel(
        "При увімкненні програма автоматично додає зображення з вказаної папки\n"
        "у чергу при кожному старті. Зміни застосовуються при наступному запуску."
    )
    desc.setStyleSheet("color:#555; font-size:11px;")
    desc.setWordWrap(True)
    form.addRow(desc)

    return box, cb_test_images, edit_test_folder
