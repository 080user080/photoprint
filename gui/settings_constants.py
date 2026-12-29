"""
Константи вікна налаштувань: діапазони полів, пресети стратегій, розділи.
"""

# Константи для layout
WINDOW_MIN_WIDTH = 1100
WINDOW_MIN_HEIGHT = 700
LAYOUT_SPACING = 16
GROUPBOX_STYLE = (
    "QGroupBox { font-weight:bold; border:1px solid #BBBBBB; border-radius:4px; "
    "margin-top:8px; padding-top:14px; background:#FAFAFA; }"
    "QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 4px; }"
)
SIDEBAR_WIDTH = 200
SPINBOX_MIN_WIDTH = 100

# Константи для Shadow Highlight
SHADOW_MIN = 0.0
SHADOW_MAX = 2.0
SHADOW_STEP = 0.1
SHADOW_DECIMALS = 2

# Константи для Sharpen
SHARPEN_MIN = 0.0
SHARPEN_MAX = 1.0
SHARPEN_STEP = 0.05
SHARPEN_DECIMALS = 2

# Константи для HDR
HDR_MIN = 0.0
HDR_MAX = 1.0
HDR_STEP = 0.05
HDR_DECIMALS = 2

# Константи для Shadow Remove
SHADOW_DETECT_THRESHOLD_MIN = 20.0
SHADOW_DETECT_THRESHOLD_MAX = 200.0
SHADOW_DETECT_THRESHOLD_STEP = 5.0

SHADOW_DETECT_RATIO_MIN = 0.05
SHADOW_DETECT_RATIO_MAX = 0.80
SHADOW_DETECT_RATIO_STEP = 0.05
SHADOW_DETECT_RATIO_DECIMALS = 2

SHADOW_COARSE_BLEND_MIN = 0.0
SHADOW_COARSE_BLEND_MAX = 1.0
SHADOW_COARSE_BLEND_STEP = 0.1
SHADOW_COARSE_BLEND_DECIMALS = 1

# Константи для класифікації
BW_STD_MIN = 1.0
BW_STD_MAX = 100.0
BW_STD_STEP = 1.0
BW_STD_DECIMALS = 1

EDGE_RATIO_MIN = 0.001
EDGE_RATIO_MAX = 0.5
EDGE_RATIO_STEP = 0.01
EDGE_RATIO_DECIMALS = 3

LINE_COUNT_MIN = 0
LINE_COUNT_MAX = 50

# Константи для авто-різкості
AUTOSHARP_THRESH_MIN = 1.0
AUTOSHARP_THRESH_MAX = 500.0
AUTOSHARP_THRESH_STEP = 5.0
AUTOSHARP_THRESH_DECIMALS = 1

AUTOSHARP_MAX_MIN = 0.1
AUTOSHARP_MAX_MAX = 1.0
AUTOSHARP_MAX_STEP = 0.05
AUTOSHARP_MAX_DECIMALS = 2

# Константи для процентилів
PCT_LOW_MIN = 0.0
PCT_LOW_MAX = 25.0
PCT_LOW_STEP = 1.0
PCT_LOW_DECIMALS = 1

PCT_HIGH_MIN = 75.0
PCT_HIGH_MAX = 100.0
PCT_HIGH_STEP = 1.0
PCT_HIGH_DECIMALS = 1

# Константи для Auto Fix контрасту
AUTOFIX_CONTRAST_MIN = 0.0
AUTOFIX_CONTRAST_MAX = 1.0
AUTOFIX_CONTRAST_STEP = 0.05
AUTOFIX_CONTRAST_DECIMALS = 2

# Константи для якості JPG
QUALITY_MIN = 50
QUALITY_MAX = 100

# Константи для кнопок
BROWSE_BUTTON_WIDTH = 32

# Константи для "Універсальної" кнопки
UNIVERSAL_BRIGHTNESS_MIN = -1.0
UNIVERSAL_BRIGHTNESS_MAX = 1.0
UNIVERSAL_BRIGHTNESS_STEP = 0.05
UNIVERSAL_BRIGHTNESS_DECIMALS = 2
UNIVERSAL_CONTRAST_MIN = -1.0
UNIVERSAL_CONTRAST_MAX = 1.0
UNIVERSAL_CONTRAST_STEP = 0.05
UNIVERSAL_CONTRAST_DECIMALS = 2

# === Пресети стратегій ===
PRESETS = {
    "doc_bw": {
        "label": "Документ (чб)",
        "steps": ["shadow_remove", "perspective", "brightness", "contrast", "sharpen", "grayscale", "white_background"],
    },
    "doc_color": {
        "label": "Документ (кольоровий)",
        "steps": ["shadow_remove", "perspective", "brightness", "contrast", "sharpen", "white_background"],
    },
    "photo": {
        "label": "Фото",
        "steps": ["perspective", "hdr", "sharpen"],
    },
    "geometry": {
        "label": "Тільки геометрія",
        "steps": ["perspective"],
    },
    "custom": {
        "label": "Власний",
        "steps": None,
    },
}

# Фіксований порядок кроків обробки
PIPELINE_STEPS_FIXED_ORDER = [
    ("perspective",      "Авто-перспектива"),
    ("shadow_remove",    "Видалення тіней"),
    ("color_cast",       "Нейтралізація відтінку"),
    ("brightness",       "Авто-яскравість"),
    ("contrast",         "Авто-контраст"),
    ("hdr",              "HDR"),
    ("sharpen",          "Різкість"),
    ("grayscale",        "Grayscale / бінаризація"),
    ("white_background", "Білий фон"),
]

# === Список розділів ===
SECTIONS = [
    ("autofix",      "Auto Fix"),
    ("perspective",  "Перспектива"),
    ("shadowremove", "Видалення тіней"),
    ("universal",    "Універсальна кнопка"),
    ("classify",     "Класифікація"),
    ("sharpen",      "Авто-різкість"),
    ("brightcontr",  "Яскравість/контраст"),
    ("strategy",     "Стратегія обробки"),
    ("format",       "Формат/Збереження"),
    ("printer",      "Принтер/Режим"),
    ("appearance",   "Вигляд"),
    ("sixgrid",      "Шість квадратів"),
    ("tests",        "Тести"),
]
