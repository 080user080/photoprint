"""
Сторінка налаштувань режиму перегляду «шість квадратів».

Винесена з вікна налаштувань (зразок — settings_tests_page.py): вікно лишається
точкою інтеграції сторінок. Віджети зберігаються на вікні налаштувань
(window._cb_six_grid_enabled, window._six_grid_spins), застосування та
збирання значень — тут.
"""

from PyQt6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel,
    QVBoxLayout, QWidget,
)

from config import app_settings
from gui.settings_constants import (
    AUTOFIX_CONTRAST_DECIMALS, AUTOFIX_CONTRAST_MAX, AUTOFIX_CONTRAST_MIN,
    AUTOFIX_CONTRAST_STEP, GROUPBOX_STYLE, PCT_HIGH_DECIMALS, PCT_HIGH_MAX,
    PCT_HIGH_MIN, PCT_HIGH_STEP, PCT_LOW_DECIMALS, PCT_LOW_MAX, PCT_LOW_MIN,
    PCT_LOW_STEP, SHADOW_DECIMALS, SHADOW_MAX, SHADOW_MIN, SHADOW_STEP,
    SHARPEN_DECIMALS, SHARPEN_MAX, SHARPEN_MIN, SHARPEN_STEP,
    SPINBOX_MIN_WIDTH,
)

# (ключ налаштування, підпис, підказка, min, max, крок, десяткові, дефолт)
# Кожен ключ належить рівно одному квадрату; спільних ключів між квадратами немає.
_FIELDS = (
    ("six_grid_contrast_low", "Квадрат 2 — Контраст: відсікання тіней (%)",
     "Нижній відсоток авто-контрасту лише для варіанта «Контраст».",
     PCT_LOW_MIN, PCT_LOW_MAX, PCT_LOW_STEP, PCT_LOW_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_CONTRAST_LOW),
    ("six_grid_contrast_high", "Квадрат 2 — Контраст: відсікання світла (%)",
     "Верхній відсоток авто-контрасту лише для варіанта «Контраст».",
     PCT_HIGH_MIN, PCT_HIGH_MAX, PCT_HIGH_STEP, PCT_HIGH_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_CONTRAST_HIGH),
    ("six_grid_sharpen_strength", "Квадрат 3 — Різкість: сила",
     "Сила різкості лише для варіанта «Різкість».",
     SHARPEN_MIN, SHARPEN_MAX, SHARPEN_STEP, SHARPEN_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_SHARPEN_STRENGTH),
    ("six_grid_blur_highlight_strength", "Квадрат 4 — Для мутного: висвітлення тіней",
     "Сила висвітлення тіней для експериментального варіанта «Для мутного».",
     SHADOW_MIN, SHADOW_MAX, SHADOW_STEP, SHADOW_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_BLUR_HIGHLIGHT_STRENGTH),
    ("six_grid_blur_contrast_low", "Квадрат 4 — Для мутного: відсікання тіней (%)",
     "Нижній відсоток авто-контрасту для варіанта «Для мутного».",
     PCT_LOW_MIN, PCT_LOW_MAX, PCT_LOW_STEP, PCT_LOW_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_BLUR_CONTRAST_LOW),
    ("six_grid_blur_contrast_high", "Квадрат 4 — Для мутного: відсікання світла (%)",
     "Верхній відсоток авто-контрасту для варіанта «Для мутного».",
     PCT_HIGH_MIN, PCT_HIGH_MAX, PCT_HIGH_STEP, PCT_HIGH_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_BLUR_CONTRAST_HIGH),
    ("six_grid_blur_sharpen_strength", "Квадрат 4 — Для мутного: сила різкості",
     "Сила різкості для варіанта «Для мутного» (сильніша за звичайну).",
     SHARPEN_MIN, SHARPEN_MAX, SHARPEN_STEP, SHARPEN_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_BLUR_SHARPEN_STRENGTH),
    ("six_grid_contrast_sharpen_low", "Квадрат 5 — Контраст + різкість: відсікання тіней (%)",
     "Нижній відсоток авто-контрасту лише для варіанта «Контраст + різкість».",
     PCT_LOW_MIN, PCT_LOW_MAX, PCT_LOW_STEP, PCT_LOW_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_CONTRAST_SHARPEN_LOW),
    ("six_grid_contrast_sharpen_high", "Квадрат 5 — Контраст + різкість: відсікання світла (%)",
     "Верхній відсоток авто-контрасту лише для варіанта «Контраст + різкість».",
     PCT_HIGH_MIN, PCT_HIGH_MAX, PCT_HIGH_STEP, PCT_HIGH_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_CONTRAST_SHARPEN_HIGH),
    ("six_grid_contrast_sharpen_strength", "Квадрат 5 — Контраст + різкість: сила різкості",
     "Сила різкості лише для варіанта «Контраст + різкість».",
     SHARPEN_MIN, SHARPEN_MAX, SHARPEN_STEP, SHARPEN_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_CONTRAST_SHARPEN_STRENGTH),
    ("six_grid_autofix_contrast", "Квадрат 6 — Автофікс: контраст",
     "Контраст для варіанта «Автофікс».",
     AUTOFIX_CONTRAST_MIN, AUTOFIX_CONTRAST_MAX, AUTOFIX_CONTRAST_STEP,
     AUTOFIX_CONTRAST_DECIMALS, app_settings.DEFAULT_SIX_GRID_AUTOFIX_CONTRAST),
    ("six_grid_autofix_sharpen_strength", "Квадрат 6 — Автофікс: сила різкості",
     "Сила внутрішньої різкості лише для варіанта «Автофікс».",
     SHARPEN_MIN, SHARPEN_MAX, SHARPEN_STEP, SHARPEN_DECIMALS,
     app_settings.DEFAULT_SIX_GRID_AUTOFIX_SHARPEN_STRENGTH),
)

# Групи полів по квадратах у порядку 1–6 (нумерація плану — лише для налаштувань).
_GROUPS = (
    ("Квадрат 1 — Оригінал", ()),
    ("Квадрат 2 — Контраст", ("six_grid_contrast_low", "six_grid_contrast_high")),
    ("Квадрат 3 — Різкість", ("six_grid_sharpen_strength",)),
    ("Квадрат 4 — Для мутного", (
        "six_grid_blur_highlight_strength", "six_grid_blur_contrast_low",
        "six_grid_blur_contrast_high", "six_grid_blur_sharpen_strength",
    )),
    ("Квадрат 5 — Контраст + різкість", (
        "six_grid_contrast_sharpen_low", "six_grid_contrast_sharpen_high",
        "six_grid_contrast_sharpen_strength",
    )),
    ("Квадрат 6 — Автофікс", ("six_grid_autofix_contrast", "six_grid_autofix_sharpen_strength")),
)


def build_six_grid_page(window) -> QWidget:
    """Сторінка «Шість квадратів»: прапорець режиму та параметри варіантів.

    Віджети лишаються на вікні: window._cb_six_grid_enabled та
    window._six_grid_spins[key]. Повертає box для стек-сторінки.
    """
    box = QGroupBox("Шість квадратів (перегляд)")
    box.setStyleSheet(GROUPBOX_STYLE)
    layout = QVBoxLayout(box)

    description = QLabel(
        "Режим перегляду: замість «До/Після» показує сітку з оригіналом і п'ятьма\n"
        "готовими варіантами. Вибір — клік по квадраті; тайли показують варіант разом\n"
        "із поточними повзунками програми, після вибору результат поправляється тими\n"
        "самими повзунками. Оригінал (квадрат 1) лишається без змін і кольоровим.\n"
        "Параметри варіантів — нижче."
    )
    description.setStyleSheet("color:#555; font-size:11px; margin-bottom:6px;")
    description.setWordWrap(True)
    layout.addWidget(description)

    form = QFormLayout()

    window._cb_six_grid_enabled = QCheckBox("Показувати сітку замість «До/Після»")
    window._cb_six_grid_enabled.setToolTip(
        "Експериментальний режим перегляду: шість квадратів замість звичного «До/Після»."
    )
    form.addRow(window._cb_six_grid_enabled)
    layout.addLayout(form)

    window._six_grid_spins = {}
    fields_by_key = {field[0]: field for field in _FIELDS}
    for title, keys in _GROUPS:
        group = QGroupBox(title)
        group.setStyleSheet(GROUPBOX_STYLE)
        group_layout = QVBoxLayout(group)
        if not keys:
            note = QLabel("Оригінал — без параметрів.")
            note.setStyleSheet("color:#555; font-size:11px;")
            group_layout.addWidget(note)
        else:
            group_form = QFormLayout()
            for key in keys:
                _k, label, tooltip, minimum, maximum, step, decimals, _default = fields_by_key[key]
                spin = QDoubleSpinBox()
                spin.setRange(minimum, maximum)
                spin.setSingleStep(step)
                spin.setDecimals(decimals)
                spin.setMinimumWidth(SPINBOX_MIN_WIDTH)
                spin.setToolTip(tooltip)
                window._six_grid_spins[key] = spin
                group_form.addRow(label, spin)
            group_layout.addLayout(group_form)
        layout.addWidget(group)

    layout.addStretch()
    return box


def apply_six_grid(window, s: dict):
    """Встановлює значення віджетів із налаштувань (відсутні — типові)."""
    window._cb_six_grid_enabled.setChecked(
        bool(s.get("six_grid_enabled", app_settings.DEFAULT_SIX_GRID_ENABLED))
    )
    for key, _label, _tip, _mn, _mx, _step, _dec, default in _FIELDS:
        window._six_grid_spins[key].setValue(float(s.get(key, default)))


def collect_six_grid(window) -> dict:
    """Збирає значення віджетів у словник налаштувань."""
    result = {"six_grid_enabled": window._cb_six_grid_enabled.isChecked()}
    for key, _label, _tip, _mn, _mx, _step, _dec, _default in _FIELDS:
        result[key] = window._six_grid_spins[key].value()
    return result
