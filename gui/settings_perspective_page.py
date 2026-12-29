"""
Сторінка налаштувань перспективи.

Винесена з вікна налаштувань (зразок — settings_six_grid_page.py): вікно
лишається точкою інтеграції сторінок. Віджети зберігаються на вікні
налаштувань (window._cb_auto_detect_perspective,
window._cb_perspective_buttons_hidden), застосування та збирання значень — тут.
"""

from PyQt6.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QLabel, QWidget

from config import app_settings
from gui.settings_constants import GROUPBOX_STYLE


def build_perspective_page(window) -> QWidget:
    """Сторінка «Перспектива»: авто-пошук при кадруванні та кнопки панелі.

    Повертає box для стек-сторінки.
    """
    box = QGroupBox("Перспектива")
    box.setStyleSheet(GROUPBOX_STYLE)
    form = QFormLayout(box)

    window._cb_auto_detect_perspective = QCheckBox()
    window._cb_auto_detect_perspective.setToolTip(
        "Після відкриття кадрування програма сама шукає кути документа\n"
        "і показує контур. Кнопка «Авто-перспектива» при цьому лишається\n"
        "ручним запуском того самого пошуку."
    )
    form.addRow("Авто-перспектива при старті кадрування:", window._cb_auto_detect_perspective)

    window._cb_perspective_buttons_hidden = QCheckBox()
    window._cb_perspective_buttons_hidden.setToolTip(
        "Ховає обидві кнопки перспективи на панелі інструментів.\n"
        "Застосовується одразу після збереження налаштувань."
    )
    form.addRow(
        "Приховати кнопки «Авто-перспектива» і «Ручна перспектива»:",
        window._cb_perspective_buttons_hidden,
    )

    description = QLabel(
        "Це окремо від кроку «Авто-перспектива» у стратегії обробки\n"
        "(сторінка «Auto Fix»): той крок працює в пакетній обробці."
    )
    description.setStyleSheet("color:#555; font-size:11px;")
    description.setWordWrap(True)
    form.addRow(description)

    return box


def apply_perspective(window, s: dict):
    """Встановлює значення віджетів із налаштувань (відсутні — типові)."""
    window._cb_auto_detect_perspective.setChecked(
        bool(s.get("auto_detect_perspective_enabled", app_settings.DEFAULT_AUTO_DETECT_PERSPECTIVE_ENABLED))
    )
    window._cb_perspective_buttons_hidden.setChecked(
        bool(s.get("perspective_buttons_hidden", app_settings.DEFAULT_PERSPECTIVE_BUTTONS_HIDDEN))
    )


def collect_perspective(window) -> dict:
    """Збирає значення віджетів у словник налаштувань."""
    return {
        "auto_detect_perspective_enabled": window._cb_auto_detect_perspective.isChecked(),
        "perspective_buttons_hidden": window._cb_perspective_buttons_hidden.isChecked(),
    }
