"""
Читання та запис settings.ini.
Не залежить від жодного іншого модуля проєкту.
"""

import configparser
import os
import shutil
import sys
import tempfile


def _default_settings_path() -> str:
    """
    Шлях до settings.ini.

    Джерельна версія: поруч із модулем (config/settings.ini).
    .exe (frozen): %APPDATA%/PhotoPrint/settings.ini — в onefile-режимі каталог
    розпакування тимчасовий, тож зміни налаштувань усередині exe втрачалися
    б після кожного перезапуску. При першому запуску .exe вбудований
    settings.ini (якщо є в розпакуванні) копіюється в нове місце.
    """
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.ini")
    if not getattr(sys, "frozen", False):
        return here
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(appdata, "PhotoPrint")
    target = os.path.join(folder, "settings.ini")
    if not os.path.exists(target) and os.path.exists(here):
        os.makedirs(folder, exist_ok=True)
        try:
            shutil.copyfile(here, target)
        except OSError:
            pass
    return target


_DEFAULT_PATH = _default_settings_path()

# Константи для default налаштувань
DEFAULT_WINDOW_WIDTH = 1100
DEFAULT_WINDOW_HEIGHT = 680
DEFAULT_QUEUE_WIDTH = 200
DEFAULT_SHARPEN_STRENGTH = 0.4
DEFAULT_HDR_STRENGTH = 0.5
DEFAULT_SHADOW_HIGHLIGHT_STRENGTH = 0.0
DEFAULT_AUTOSHARP_THRESHOLD = 80.0
DEFAULT_AUTOSHARP_MAX_STRENGTH = 0.7
DEFAULT_CLASSIFY_BW_STD_THRESH = 10.0
DEFAULT_CLASSIFY_EDGE_RATIO_MIN = 0.03
DEFAULT_CLASSIFY_LINE_COUNT_MIN = 3
DEFAULT_AUTO_PERCENTILE_LOW = 5.0
DEFAULT_AUTO_PERCENTILE_HIGH = 95.0
DEFAULT_JPG_QUALITY = 95
DEFAULT_OUTPUT_COLOR_MODE = "auto"  # auto / color / grayscale / binary
DEFAULT_PRINTER_NAME = "priPrinter"
DEFAULT_PARTIAL_PERSPECTIVE = False  # PRIO 2: часткова перспектива
DEFAULT_AUTO_DETECT_PERSPECTIVE_ENABLED = False  # авто-пошук кутів при старті кадрування
DEFAULT_PERSPECTIVE_BUTTONS_HIDDEN = False       # ховати кнопки перспективи на панелі
DEFAULT_MINIMIZE_TO_TRAY = False      # PRIO 9: трей-режим
DEFAULT_AUTOFIX_CONTRAST = 0.15
DEFAULT_CONTRAST_MODE = "linear"   # "linear", "percentile", "s_curve", "adaptive"
DEFAULT_HISTORY_MAX_STEPS = 5      # кроків «Назад» на файл у межах сеансу

# Константи для тестових зображень
DEFAULT_TEST_IMAGES_ENABLED = False
DEFAULT_TEST_IMAGES_FOLDER = ""   # порожньо = <корінь проєкту>/tests/test_images

# Константи для видалення тіней
DEFAULT_SHADOW_REMOVE_ENABLED = True
DEFAULT_SHADOW_DETECT_THRESHOLD = 80.0
DEFAULT_SHADOW_DETECT_RATIO = 0.3
DEFAULT_SHADOW_COARSE_BLEND_COLOR = 0.0
DEFAULT_SHADOW_BGR_MODE = False
DEFAULT_SHADOW_UNIFORMITY_LOW = 0.30    # нижній поріг однорідності фону
DEFAULT_SHADOW_UNIFORMITY_HIGH = 0.55   # верхній поріг однорідності фону
DEFAULT_SHADOW_UNIFORMITY_PHOTO_HIGH = 0.65  # верхній поріг для фото (суворіший)
DEFAULT_SHADOW_REMOVE_MODE = "auto"           # auto / always / never
DEFAULT_SHADOW_UNIFORM_STD_THRESHOLD = 2.0   # поріг std блоків для детекції тіні на рівномірному фоні
DEFAULT_SHADOW_UNIFORM_BLOCK_SIZE = 32        # розмір блоку для локального std

# Константи для однієї конфігурованої "Універсальної" кнопки
DEFAULT_UNIVERSAL_SHADOW_REMOVE_ENABLED = False
DEFAULT_UNIVERSAL_BRIGHTNESS_ENABLED = False
DEFAULT_UNIVERSAL_BRIGHTNESS_VALUE = 0.0
DEFAULT_UNIVERSAL_CONTRAST_ENABLED = False
DEFAULT_UNIVERSAL_CONTRAST_VALUE = 0.0
DEFAULT_UNIVERSAL_SHARPEN_ENABLED = False
DEFAULT_UNIVERSAL_SHARPEN_VALUE = 0.4
DEFAULT_UNIVERSAL_HDR_ENABLED = False
DEFAULT_UNIVERSAL_HDR_VALUE = 0.0
DEFAULT_UNIVERSAL_GRAYSCALE_ENABLED = False
DEFAULT_UNIVERSAL_WHITE_BACKGROUND_ENABLED = False
DEFAULT_UNIVERSAL_COLOR_CAST_ENABLED = False

# Константи для паралельної обробки
DEFAULT_WORKER_THREADS = min(os.cpu_count() or 4, 8)
# Для Ryzen 7 7700: cpu_count()=16, обмежуємо 8 щоб не вичерпати RAM
# (кожен потік тримає в пам'яті 1 повноформатне зображення ~20-50MB)
DEFAULT_MAX_WORKER_THREADS = 16
DEFAULT_MIN_WORKER_THREADS = 1

# Константи для пресетів стратегій
DEFAULT_PIPELINE_PRESET = "doc_bw"
DEFAULT_PIPELINE_STEPS_ENABLED = "perspective,shadow_remove,brightness,contrast,hdr,sharpen,grayscale,white_background"

# Константи для режиму перегляду «шість квадратів» (окрема секція [six_grid])
DEFAULT_SIX_GRID_ENABLED = False
DEFAULT_SIX_GRID_SHARPEN_STRENGTH = 0.4
DEFAULT_SIX_GRID_CONTRAST_LOW = 5.0
DEFAULT_SIX_GRID_CONTRAST_HIGH = 95.0
DEFAULT_SIX_GRID_CONTRAST_SHARPEN_STRENGTH = 0.4
DEFAULT_SIX_GRID_BLUR_HIGHLIGHT_STRENGTH = 0.5
DEFAULT_SIX_GRID_BLUR_CONTRAST_LOW = 5.0
DEFAULT_SIX_GRID_BLUR_CONTRAST_HIGH = 95.0
DEFAULT_SIX_GRID_BLUR_SHARPEN_STRENGTH = 0.7
DEFAULT_SIX_GRID_AUTOFIX_CONTRAST = 0.15
DEFAULT_SIX_GRID_CONTRAST_SHARPEN_LOW = 5.0
DEFAULT_SIX_GRID_CONTRAST_SHARPEN_HIGH = 95.0
DEFAULT_SIX_GRID_AUTOFIX_SHARPEN_STRENGTH = 0.4
# Extras тайтлів (рядок вигляду "brightness=0.3;grayscale=1"; порожньо = немає)
DEFAULT_SIX_GRID_SHARPEN_EXTRAS = ""
DEFAULT_SIX_GRID_CONTRAST_SHARPEN_EXTRAS = ""
DEFAULT_SIX_GRID_CONTRAST_EXTRAS = ""
DEFAULT_SIX_GRID_BLUR_EXTRAS = ""
DEFAULT_SIX_GRID_AUTOFIX_EXTRAS = ""

# Константи для вигляду
DEFAULT_BACKGROUND_COLOR = "#E8E8E8"
DEFAULT_PREVIEW_BG_COLOR = "#E8E8E8"
DEFAULT_PREVIEW_TEXT_COLOR = "#333333"
DEFAULT_QUEUE_BG_COLOR = "#FFFFFF"
DEFAULT_QUEUE_TEXT_COLOR = "#111111"
DEFAULT_AUTO_CONTRAST_TEXT = True


def _get_path(path=None):
    return path or _DEFAULT_PATH


def load(path=None) -> dict:
    """Повертає словник з усіма налаштуваннями."""
    cfg = configparser.ConfigParser()
    cfg.read(_get_path(path), encoding="utf-8")
    universal = cfg["universal_button"] if cfg.has_section("universal_button") else None
    six_grid = cfg["six_grid"] if cfg.has_section("six_grid") else None
    auto_apply_autofix = cfg.getboolean("processing", "auto_apply_autofix", fallback=True)
    after_crop_action = cfg.get("processing", "after_crop_action", fallback="").strip().lower()
    if after_crop_action not in {"autofix", "cropped_only"}:
        after_crop_action = "autofix" if auto_apply_autofix else "cropped_only"
    # «Шість квадратів»: нові власні ключі квадратів 5–6 падають назад
    # на старі спільні — старий ini читається без втрати значень користувача.
    if six_grid:
        _sg_contrast_low = six_grid.getfloat("contrast_low", fallback=DEFAULT_SIX_GRID_CONTRAST_LOW)
        _sg_contrast_high = six_grid.getfloat("contrast_high", fallback=DEFAULT_SIX_GRID_CONTRAST_HIGH)
        _sg_sharpen = six_grid.getfloat("sharpen_strength", fallback=DEFAULT_SIX_GRID_SHARPEN_STRENGTH)
        _sg_cs_low = six_grid.getfloat("contrast_sharpen_low", fallback=_sg_contrast_low)
        _sg_cs_high = six_grid.getfloat("contrast_sharpen_high", fallback=_sg_contrast_high)
        _sg_autofix_sharpen = six_grid.getfloat("autofix_sharpen_strength", fallback=_sg_sharpen)
    else:
        _sg_contrast_low = DEFAULT_SIX_GRID_CONTRAST_LOW
        _sg_contrast_high = DEFAULT_SIX_GRID_CONTRAST_HIGH
        _sg_sharpen = DEFAULT_SIX_GRID_SHARPEN_STRENGTH
        _sg_cs_low = DEFAULT_SIX_GRID_CONTRAST_SHARPEN_LOW
        _sg_cs_high = DEFAULT_SIX_GRID_CONTRAST_SHARPEN_HIGH
        _sg_autofix_sharpen = DEFAULT_SIX_GRID_AUTOFIX_SHARPEN_STRENGTH

    return {
        "default_mode":      cfg.get("general",    "default_mode",    fallback="auto"),
        "window_width":      cfg.getint("general",   "window_width",    fallback=DEFAULT_WINDOW_WIDTH),
        "window_height":     cfg.getint("general",   "window_height",   fallback=DEFAULT_WINDOW_HEIGHT),
        "queue_width":       cfg.getint("general",   "queue_width",     fallback=DEFAULT_QUEUE_WIDTH),
        "autofix_enabled":   cfg.getboolean("processing", "autofix_enabled",   fallback=True),
        "auto_apply_autofix": auto_apply_autofix,
        "after_crop_action": after_crop_action,
        "hdr_in_autofix":    cfg.getboolean("processing", "hdr_in_autofix",    fallback=True),
        "auto_brightness_enabled": cfg.getboolean("processing", "auto_brightness_enabled", fallback=False),
        "auto_perspective":  cfg.getboolean("processing", "auto_perspective",  fallback=False),
        "auto_detect_perspective_enabled": cfg.getboolean("processing", "auto_detect_perspective_enabled", fallback=DEFAULT_AUTO_DETECT_PERSPECTIVE_ENABLED),
        "perspective_buttons_hidden": cfg.getboolean("processing", "perspective_buttons_hidden", fallback=DEFAULT_PERSPECTIVE_BUTTONS_HIDDEN),
        "partial_perspective": cfg.getboolean("processing", "partial_perspective", fallback=DEFAULT_PARTIAL_PERSPECTIVE),
        "shadow_highlight_strength": cfg.getfloat("processing", "shadow_highlight_strength", fallback=DEFAULT_SHADOW_HIGHLIGHT_STRENGTH),
        "sharpen_strength":  cfg.getfloat("processing",  "sharpen_strength",   fallback=DEFAULT_SHARPEN_STRENGTH),
        "hdr_strength":      cfg.getfloat("processing",  "hdr_strength",       fallback=DEFAULT_HDR_STRENGTH),
        # Авто-різкість
        "autosharp_threshold":    cfg.getfloat("processing", "autosharp_threshold",    fallback=DEFAULT_AUTOSHARP_THRESHOLD),
        "autosharp_max_strength": cfg.getfloat("processing", "autosharp_max_strength", fallback=DEFAULT_AUTOSHARP_MAX_STRENGTH),
        # Класифікація документів
        "classify_bw_std_thresh":   cfg.getfloat("processing", "classify_bw_std_thresh",   fallback=DEFAULT_CLASSIFY_BW_STD_THRESH),
        "classify_edge_ratio_min":  cfg.getfloat("processing", "classify_edge_ratio_min",  fallback=DEFAULT_CLASSIFY_EDGE_RATIO_MIN),
        "classify_line_count_min":  cfg.getint("processing",   "classify_line_count_min",  fallback=DEFAULT_CLASSIFY_LINE_COUNT_MIN),
        # Процентилі авто-яскравості/контрасту
        "auto_percentile_low":  cfg.getfloat("processing", "auto_percentile_low",  fallback=DEFAULT_AUTO_PERCENTILE_LOW),
        "auto_percentile_high": cfg.getfloat("processing", "auto_percentile_high", fallback=DEFAULT_AUTO_PERCENTILE_HIGH),
        # Бінаризація чб документів
        "bw_binary":         cfg.getboolean("processing", "bw_binary",           fallback=False),
        "output_color_mode": cfg.get("output",           "output_color_mode",  fallback=DEFAULT_OUTPUT_COLOR_MODE),
        "jpg_quality":       cfg.getint("output",        "jpg_quality",         fallback=DEFAULT_JPG_QUALITY),
        "save_folder":       cfg.get("output",           "save_folder",         fallback=""),
        "printer_name":      cfg.get("printer",          "printer_name",        fallback=DEFAULT_PRINTER_NAME),
        "autofix_contrast":  cfg.getfloat("processing",  "autofix_contrast",    fallback=DEFAULT_AUTOFIX_CONTRAST),
        "minimize_to_tray":  cfg.getboolean("general",   "minimize_to_tray",    fallback=DEFAULT_MINIMIZE_TO_TRAY),
        "contrast_mode":     cfg.get("processing",       "contrast_mode",       fallback=DEFAULT_CONTRAST_MODE),
        # Видалення тіней
        "shadow_remove_enabled":     cfg.getboolean("processing", "shadow_remove_enabled",     fallback=DEFAULT_SHADOW_REMOVE_ENABLED),
        "shadow_detect_threshold":   cfg.getfloat("processing",   "shadow_detect_threshold",   fallback=DEFAULT_SHADOW_DETECT_THRESHOLD),
        "shadow_detect_ratio":       cfg.getfloat("processing",   "shadow_detect_ratio",       fallback=DEFAULT_SHADOW_DETECT_RATIO),
        "shadow_coarse_blend_color": cfg.getfloat("processing",   "shadow_coarse_blend_color", fallback=DEFAULT_SHADOW_COARSE_BLEND_COLOR),
        "shadow_bgr_mode":           cfg.getboolean("processing", "shadow_bgr_mode",           fallback=DEFAULT_SHADOW_BGR_MODE),
        "shadow_uniformity_low":     cfg.getfloat("processing",   "shadow_uniformity_low",     fallback=DEFAULT_SHADOW_UNIFORMITY_LOW),
        "shadow_uniformity_high":    cfg.getfloat("processing",   "shadow_uniformity_high",    fallback=DEFAULT_SHADOW_UNIFORMITY_HIGH),
        "shadow_uniformity_photo_high": cfg.getfloat("processing", "shadow_uniformity_photo_high", fallback=DEFAULT_SHADOW_UNIFORMITY_PHOTO_HIGH),
        "shadow_remove_mode":            cfg.get("processing",    "shadow_remove_mode",            fallback=DEFAULT_SHADOW_REMOVE_MODE),
        "shadow_uniform_std_threshold": cfg.getfloat("processing", "shadow_uniform_std_threshold", fallback=DEFAULT_SHADOW_UNIFORM_STD_THRESHOLD),
        "shadow_uniform_block_size":     cfg.getint("processing", "shadow_uniform_block_size",     fallback=DEFAULT_SHADOW_UNIFORM_BLOCK_SIZE),
        # Універсальна кнопка (окрема секція; відсутність секції сумісна зі старими INI)
        "universal_shadow_remove_enabled": universal.getboolean("shadow_remove_enabled", fallback=DEFAULT_UNIVERSAL_SHADOW_REMOVE_ENABLED) if universal else DEFAULT_UNIVERSAL_SHADOW_REMOVE_ENABLED,
        "universal_brightness_enabled":     universal.getboolean("brightness_enabled",     fallback=DEFAULT_UNIVERSAL_BRIGHTNESS_ENABLED) if universal else DEFAULT_UNIVERSAL_BRIGHTNESS_ENABLED,
        "universal_brightness_value":       universal.getfloat("brightness_value",         fallback=DEFAULT_UNIVERSAL_BRIGHTNESS_VALUE) if universal else DEFAULT_UNIVERSAL_BRIGHTNESS_VALUE,
        "universal_contrast_enabled":       universal.getboolean("contrast_enabled",       fallback=DEFAULT_UNIVERSAL_CONTRAST_ENABLED) if universal else DEFAULT_UNIVERSAL_CONTRAST_ENABLED,
        "universal_contrast_value":         universal.getfloat("contrast_value",           fallback=DEFAULT_UNIVERSAL_CONTRAST_VALUE) if universal else DEFAULT_UNIVERSAL_CONTRAST_VALUE,
        "universal_sharpen_enabled":       universal.getboolean("sharpen_enabled",       fallback=DEFAULT_UNIVERSAL_SHARPEN_ENABLED) if universal else DEFAULT_UNIVERSAL_SHARPEN_ENABLED,
        "universal_sharpen_value":         universal.getfloat("sharpen_value",             fallback=DEFAULT_UNIVERSAL_SHARPEN_VALUE) if universal else DEFAULT_UNIVERSAL_SHARPEN_VALUE,
        "universal_hdr_enabled":           universal.getboolean("hdr_enabled",             fallback=DEFAULT_UNIVERSAL_HDR_ENABLED) if universal else DEFAULT_UNIVERSAL_HDR_ENABLED,
        "universal_hdr_value":             universal.getfloat("hdr_value",                 fallback=DEFAULT_UNIVERSAL_HDR_VALUE) if universal else DEFAULT_UNIVERSAL_HDR_VALUE,
        "universal_grayscale_enabled":     universal.getboolean("grayscale_enabled",     fallback=DEFAULT_UNIVERSAL_GRAYSCALE_ENABLED) if universal else DEFAULT_UNIVERSAL_GRAYSCALE_ENABLED,
        "universal_white_background_enabled": universal.getboolean("white_background_enabled", fallback=DEFAULT_UNIVERSAL_WHITE_BACKGROUND_ENABLED) if universal else DEFAULT_UNIVERSAL_WHITE_BACKGROUND_ENABLED,
        "universal_color_cast_enabled":    universal.getboolean("color_cast_enabled",    fallback=DEFAULT_UNIVERSAL_COLOR_CAST_ENABLED) if universal else DEFAULT_UNIVERSAL_COLOR_CAST_ENABLED,
        # Режим «шість квадратів» (окрема секція; відсутність секції сумісна зі старими INI)
        "six_grid_enabled":                 six_grid.getboolean("enabled",                 fallback=DEFAULT_SIX_GRID_ENABLED) if six_grid else DEFAULT_SIX_GRID_ENABLED,
        "six_grid_sharpen_strength":        _sg_sharpen,
        "six_grid_contrast_low":            _sg_contrast_low,
        "six_grid_contrast_high":           _sg_contrast_high,
        "six_grid_contrast_sharpen_low":      _sg_cs_low,
        "six_grid_contrast_sharpen_high":     _sg_cs_high,
        "six_grid_contrast_sharpen_strength": six_grid.getfloat("contrast_sharpen_strength", fallback=DEFAULT_SIX_GRID_CONTRAST_SHARPEN_STRENGTH) if six_grid else DEFAULT_SIX_GRID_CONTRAST_SHARPEN_STRENGTH,
        "six_grid_blur_highlight_strength": six_grid.getfloat("blur_highlight_strength",   fallback=DEFAULT_SIX_GRID_BLUR_HIGHLIGHT_STRENGTH) if six_grid else DEFAULT_SIX_GRID_BLUR_HIGHLIGHT_STRENGTH,
        "six_grid_blur_contrast_low":       six_grid.getfloat("blur_contrast_low",         fallback=DEFAULT_SIX_GRID_BLUR_CONTRAST_LOW) if six_grid else DEFAULT_SIX_GRID_BLUR_CONTRAST_LOW,
        "six_grid_blur_contrast_high":      six_grid.getfloat("blur_contrast_high",        fallback=DEFAULT_SIX_GRID_BLUR_CONTRAST_HIGH) if six_grid else DEFAULT_SIX_GRID_BLUR_CONTRAST_HIGH,
        "six_grid_blur_sharpen_strength":   six_grid.getfloat("blur_sharpen_strength",     fallback=DEFAULT_SIX_GRID_BLUR_SHARPEN_STRENGTH) if six_grid else DEFAULT_SIX_GRID_BLUR_SHARPEN_STRENGTH,
        "six_grid_autofix_contrast":        six_grid.getfloat("autofix_contrast",          fallback=DEFAULT_SIX_GRID_AUTOFIX_CONTRAST) if six_grid else DEFAULT_SIX_GRID_AUTOFIX_CONTRAST,
        "six_grid_autofix_sharpen_strength": _sg_autofix_sharpen,
        "six_grid_sharpen_extras":           six_grid.get("sharpen_extras",           fallback=DEFAULT_SIX_GRID_SHARPEN_EXTRAS) if six_grid else DEFAULT_SIX_GRID_SHARPEN_EXTRAS,
        "six_grid_contrast_sharpen_extras":  six_grid.get("contrast_sharpen_extras",  fallback=DEFAULT_SIX_GRID_CONTRAST_SHARPEN_EXTRAS) if six_grid else DEFAULT_SIX_GRID_CONTRAST_SHARPEN_EXTRAS,
        "six_grid_contrast_extras":          six_grid.get("contrast_extras",          fallback=DEFAULT_SIX_GRID_CONTRAST_EXTRAS) if six_grid else DEFAULT_SIX_GRID_CONTRAST_EXTRAS,
        "six_grid_blur_extras":              six_grid.get("blur_extras",              fallback=DEFAULT_SIX_GRID_BLUR_EXTRAS) if six_grid else DEFAULT_SIX_GRID_BLUR_EXTRAS,
        "six_grid_autofix_extras":           six_grid.get("autofix_extras",           fallback=DEFAULT_SIX_GRID_AUTOFIX_EXTRAS) if six_grid else DEFAULT_SIX_GRID_AUTOFIX_EXTRAS,
        "worker_threads": cfg.getint(
            "processing", "worker_threads",
            fallback=DEFAULT_WORKER_THREADS
        ),
        "history_max_steps": cfg.getint("processing", "history_max_steps", fallback=DEFAULT_HISTORY_MAX_STEPS),
        # Пресети стратегій
        "pipeline_preset":        cfg.get("processing", "pipeline_preset",        fallback=DEFAULT_PIPELINE_PRESET),
        "pipeline_steps_enabled": cfg.get("processing", "pipeline_steps_enabled", fallback=DEFAULT_PIPELINE_STEPS_ENABLED),
        # Вигляд
        "background_color": cfg.get("appearance", "background_color", fallback=DEFAULT_BACKGROUND_COLOR),
        "preview_bg_color": cfg.get("appearance", "preview_bg_color", fallback=DEFAULT_PREVIEW_BG_COLOR),
        "preview_text_color": cfg.get("appearance", "preview_text_color", fallback=DEFAULT_PREVIEW_TEXT_COLOR),
        "queue_bg_color": cfg.get("appearance", "queue_bg_color", fallback=DEFAULT_QUEUE_BG_COLOR),
        "queue_text_color": cfg.get("appearance", "queue_text_color", fallback=DEFAULT_QUEUE_TEXT_COLOR),
        "auto_contrast_text": cfg.getboolean("appearance", "auto_contrast_text", fallback=DEFAULT_AUTO_CONTRAST_TEXT),
        # Тестові зображення
        "test_images_enabled": cfg.getboolean("tests", "test_images_enabled", fallback=DEFAULT_TEST_IMAGES_ENABLED),
        "test_images_folder": cfg.get("tests", "test_images_folder", fallback=DEFAULT_TEST_IMAGES_FOLDER),
    }


def save(settings: dict, path=None):
    """Зберігає словник налаштувань у файл .ini."""
    cfg = configparser.ConfigParser()
    cfg["general"] = {
        "default_mode": settings.get("default_mode", "auto"),
        "window_width": str(settings.get("window_width", DEFAULT_WINDOW_WIDTH)),
        "window_height": str(settings.get("window_height", DEFAULT_WINDOW_HEIGHT)),
        "queue_width": str(settings.get("queue_width", DEFAULT_QUEUE_WIDTH)),
    }
    cfg["processing"] = {
        "autofix_enabled":     str(settings.get("autofix_enabled",   True)).lower(),
        "auto_apply_autofix":  str(settings.get("auto_apply_autofix", True)).lower(),
        "after_crop_action":   settings.get("after_crop_action", "autofix"),
        "hdr_in_autofix":      str(settings.get("hdr_in_autofix",    True)).lower(),
        "auto_brightness_enabled": str(settings.get("auto_brightness_enabled", False)).lower(),
        "auto_perspective":    str(settings.get("auto_perspective", False)).lower(),
        "auto_detect_perspective_enabled": str(settings.get("auto_detect_perspective_enabled", DEFAULT_AUTO_DETECT_PERSPECTIVE_ENABLED)).lower(),
        "perspective_buttons_hidden": str(settings.get("perspective_buttons_hidden", DEFAULT_PERSPECTIVE_BUTTONS_HIDDEN)).lower(),
        "partial_perspective": str(settings.get("partial_perspective", DEFAULT_PARTIAL_PERSPECTIVE)).lower(),
        "shadow_highlight_strength": str(settings.get("shadow_highlight_strength", DEFAULT_SHADOW_HIGHLIGHT_STRENGTH)),
        "sharpen_strength":    str(settings.get("sharpen_strength", DEFAULT_SHARPEN_STRENGTH)),
        "hdr_strength":        str(settings.get("hdr_strength",     DEFAULT_HDR_STRENGTH)),
        # Авто-різкість
        "autosharp_threshold":    str(settings.get("autosharp_threshold",    DEFAULT_AUTOSHARP_THRESHOLD)),
        "autosharp_max_strength": str(settings.get("autosharp_max_strength", DEFAULT_AUTOSHARP_MAX_STRENGTH)),
        # Класифікація документів
        "classify_bw_std_thresh":   str(settings.get("classify_bw_std_thresh",   DEFAULT_CLASSIFY_BW_STD_THRESH)),
        "classify_edge_ratio_min":  str(settings.get("classify_edge_ratio_min",  DEFAULT_CLASSIFY_EDGE_RATIO_MIN)),
        "classify_line_count_min":  str(settings.get("classify_line_count_min",  DEFAULT_CLASSIFY_LINE_COUNT_MIN)),
        # Процентилі
        "auto_percentile_low":  str(settings.get("auto_percentile_low",  DEFAULT_AUTO_PERCENTILE_LOW)),
        "auto_percentile_high": str(settings.get("auto_percentile_high", DEFAULT_AUTO_PERCENTILE_HIGH)),
        # Бінаризація чб
        "bw_binary": str(settings.get("bw_binary", False)).lower(),
    }
    cfg["output"] = {
        "output_color_mode": settings.get("output_color_mode", DEFAULT_OUTPUT_COLOR_MODE),
        "jpg_quality":      str(settings.get("jpg_quality", DEFAULT_JPG_QUALITY)),
        "save_folder":      settings.get("save_folder", ""),
    }
    cfg["printer"] = {
        "printer_name": settings.get("printer_name", DEFAULT_PRINTER_NAME),
    }
    cfg["processing"]["autofix_contrast"] = str(settings.get("autofix_contrast", DEFAULT_AUTOFIX_CONTRAST))
    cfg["processing"]["contrast_mode"] = settings.get("contrast_mode", DEFAULT_CONTRAST_MODE)
    cfg["processing"]["shadow_remove_enabled"] = str(settings.get("shadow_remove_enabled", DEFAULT_SHADOW_REMOVE_ENABLED)).lower()
    cfg["processing"]["shadow_detect_threshold"] = str(settings.get("shadow_detect_threshold", DEFAULT_SHADOW_DETECT_THRESHOLD))
    cfg["processing"]["shadow_detect_ratio"] = str(settings.get("shadow_detect_ratio", DEFAULT_SHADOW_DETECT_RATIO))
    cfg["processing"]["shadow_coarse_blend_color"] = str(settings.get("shadow_coarse_blend_color", DEFAULT_SHADOW_COARSE_BLEND_COLOR))
    cfg["processing"]["shadow_bgr_mode"] = str(
        settings.get("shadow_bgr_mode", DEFAULT_SHADOW_BGR_MODE)
    ).lower()
    cfg["processing"]["shadow_uniformity_low"] = str(settings.get("shadow_uniformity_low", DEFAULT_SHADOW_UNIFORMITY_LOW))
    cfg["processing"]["shadow_uniformity_high"] = str(settings.get("shadow_uniformity_high", DEFAULT_SHADOW_UNIFORMITY_HIGH))
    cfg["processing"]["shadow_uniformity_photo_high"] = str(settings.get("shadow_uniformity_photo_high", DEFAULT_SHADOW_UNIFORMITY_PHOTO_HIGH))
    cfg["processing"]["shadow_remove_mode"] = settings.get("shadow_remove_mode", DEFAULT_SHADOW_REMOVE_MODE)
    cfg["processing"]["shadow_uniform_std_threshold"] = str(settings.get("shadow_uniform_std_threshold", DEFAULT_SHADOW_UNIFORM_STD_THRESHOLD))
    cfg["processing"]["shadow_uniform_block_size"] = str(settings.get("shadow_uniform_block_size", DEFAULT_SHADOW_UNIFORM_BLOCK_SIZE))
    cfg["general"]["minimize_to_tray"] = str(settings.get("minimize_to_tray", DEFAULT_MINIMIZE_TO_TRAY)).lower()
    cfg["processing"]["worker_threads"] = str(
        settings.get("worker_threads", DEFAULT_WORKER_THREADS)
    )
    cfg["processing"]["history_max_steps"] = str(
        settings.get("history_max_steps", DEFAULT_HISTORY_MAX_STEPS)
    )
    cfg["processing"]["pipeline_preset"]        = settings.get("pipeline_preset",        DEFAULT_PIPELINE_PRESET)
    cfg["processing"]["pipeline_steps_enabled"] = settings.get("pipeline_steps_enabled", DEFAULT_PIPELINE_STEPS_ENABLED)
    # Вигляд
    cfg["appearance"] = {
        "background_color": settings.get("background_color", DEFAULT_BACKGROUND_COLOR),
        "preview_bg_color": settings.get("preview_bg_color", DEFAULT_PREVIEW_BG_COLOR),
        "preview_text_color": settings.get("preview_text_color", DEFAULT_PREVIEW_TEXT_COLOR),
        "queue_bg_color": settings.get("queue_bg_color", DEFAULT_QUEUE_BG_COLOR),
        "queue_text_color": settings.get("queue_text_color", DEFAULT_QUEUE_TEXT_COLOR),
        "auto_contrast_text": str(settings.get("auto_contrast_text", DEFAULT_AUTO_CONTRAST_TEXT)).lower(),
    }
    cfg["tests"] = {
        "test_images_enabled": str(settings.get("test_images_enabled", DEFAULT_TEST_IMAGES_ENABLED)).lower(),
        "test_images_folder": settings.get("test_images_folder", DEFAULT_TEST_IMAGES_FOLDER),
    }
    cfg["universal_button"] = {
        "shadow_remove_enabled": str(settings.get("universal_shadow_remove_enabled", DEFAULT_UNIVERSAL_SHADOW_REMOVE_ENABLED)).lower(),
        "brightness_enabled": str(settings.get("universal_brightness_enabled", DEFAULT_UNIVERSAL_BRIGHTNESS_ENABLED)).lower(),
        "brightness_value": str(settings.get("universal_brightness_value", DEFAULT_UNIVERSAL_BRIGHTNESS_VALUE)),
        "contrast_enabled": str(settings.get("universal_contrast_enabled", DEFAULT_UNIVERSAL_CONTRAST_ENABLED)).lower(),
        "contrast_value": str(settings.get("universal_contrast_value", DEFAULT_UNIVERSAL_CONTRAST_VALUE)),
        "sharpen_enabled": str(settings.get("universal_sharpen_enabled", DEFAULT_UNIVERSAL_SHARPEN_ENABLED)).lower(),
        "sharpen_value": str(settings.get("universal_sharpen_value", DEFAULT_UNIVERSAL_SHARPEN_VALUE)),
        "hdr_enabled": str(settings.get("universal_hdr_enabled", DEFAULT_UNIVERSAL_HDR_ENABLED)).lower(),
        "hdr_value": str(settings.get("universal_hdr_value", DEFAULT_UNIVERSAL_HDR_VALUE)),
        "grayscale_enabled": str(settings.get("universal_grayscale_enabled", DEFAULT_UNIVERSAL_GRAYSCALE_ENABLED)).lower(),
        "white_background_enabled": str(settings.get("universal_white_background_enabled", DEFAULT_UNIVERSAL_WHITE_BACKGROUND_ENABLED)).lower(),
        "color_cast_enabled": str(settings.get("universal_color_cast_enabled", DEFAULT_UNIVERSAL_COLOR_CAST_ENABLED)).lower(),
    }
    cfg["six_grid"] = {
        "enabled": str(settings.get("six_grid_enabled", DEFAULT_SIX_GRID_ENABLED)).lower(),
        "sharpen_strength": str(settings.get("six_grid_sharpen_strength", DEFAULT_SIX_GRID_SHARPEN_STRENGTH)),
        "contrast_low": str(settings.get("six_grid_contrast_low", DEFAULT_SIX_GRID_CONTRAST_LOW)),
        "contrast_high": str(settings.get("six_grid_contrast_high", DEFAULT_SIX_GRID_CONTRAST_HIGH)),
        "contrast_sharpen_strength": str(settings.get("six_grid_contrast_sharpen_strength", DEFAULT_SIX_GRID_CONTRAST_SHARPEN_STRENGTH)),
        "blur_highlight_strength": str(settings.get("six_grid_blur_highlight_strength", DEFAULT_SIX_GRID_BLUR_HIGHLIGHT_STRENGTH)),
        "blur_contrast_low": str(settings.get("six_grid_blur_contrast_low", DEFAULT_SIX_GRID_BLUR_CONTRAST_LOW)),
        "blur_contrast_high": str(settings.get("six_grid_blur_contrast_high", DEFAULT_SIX_GRID_BLUR_CONTRAST_HIGH)),
        "blur_sharpen_strength": str(settings.get("six_grid_blur_sharpen_strength", DEFAULT_SIX_GRID_BLUR_SHARPEN_STRENGTH)),
        "autofix_contrast": str(settings.get("six_grid_autofix_contrast", DEFAULT_SIX_GRID_AUTOFIX_CONTRAST)),
        "contrast_sharpen_low": str(settings.get("six_grid_contrast_sharpen_low", DEFAULT_SIX_GRID_CONTRAST_SHARPEN_LOW)),
        "contrast_sharpen_high": str(settings.get("six_grid_contrast_sharpen_high", DEFAULT_SIX_GRID_CONTRAST_SHARPEN_HIGH)),
        "autofix_sharpen_strength": str(settings.get("six_grid_autofix_sharpen_strength", DEFAULT_SIX_GRID_AUTOFIX_SHARPEN_STRENGTH)),
        "sharpen_extras": str(settings.get("six_grid_sharpen_extras", DEFAULT_SIX_GRID_SHARPEN_EXTRAS)),
        "contrast_sharpen_extras": str(settings.get("six_grid_contrast_sharpen_extras", DEFAULT_SIX_GRID_CONTRAST_SHARPEN_EXTRAS)),
        "contrast_extras": str(settings.get("six_grid_contrast_extras", DEFAULT_SIX_GRID_CONTRAST_EXTRAS)),
        "blur_extras": str(settings.get("six_grid_blur_extras", DEFAULT_SIX_GRID_BLUR_EXTRAS)),
        "autofix_extras": str(settings.get("six_grid_autofix_extras", DEFAULT_SIX_GRID_AUTOFIX_EXTRAS)),
    }

    target = _get_path(path)
    folder = os.path.dirname(target)
    os.makedirs(folder, exist_ok=True)
    # Атомарний запис: спочатку у тимчасовий файл у тій самій папці, потім replace.
    # Якщо процес впаде посеред запису — старий settings.ini залишиться цілим.
    fd, tmp_path = tempfile.mkstemp(dir=folder, prefix=".settings_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            cfg.write(f)
        os.replace(tmp_path, target)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise
