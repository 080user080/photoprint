"""
Активація файлу в головному вікні: перемикання черги та показ у «До»/«Після».

Винесено з головного вікна. Функції отримують вікно як носія стану
і діють так само, як колишні методи вікна (зразок — gui/perspective_session.py).
"""

import numpy as np

from core import loader
from gui import six_grid_session
from utils import image_utils


def activate_file(window, path: str, img: np.ndarray, *, run_autofix_on_first: bool):
    """Робить файл поточним: оригінал — у «ДО», стан файлу — у «ПІСЛЯ».

    Раніше збережений у сеансі стан файлу відновлюється як є. Для
    нового файлу «ПІСЛЯ» одразу стає його оригіналом (або результатом
    уже збережених слайдерів), а не картинкою попереднього файлу."""
    window._orig = img
    window._crop_source = None
    window._invalidate_crop_default_cache()
    window._base_for_perspective = None
    window._perspective_corners = None
    window._perspective_cached_result = None
    window._persp_drag_applied = False
    window._pending_deskew_result = None
    window._slider_drag_snapshot = None
    try:
        timer = getattr(window, "_controls_timer", None)
    except RuntimeError:  # тестова заглушка без __init__
        timer = None
    if timer is not None:
        timer.stop()
    window._current_path = path
    had_settings = window._per_file.get(path) is not None
    window._restore_file_settings(path)
    window._preview.set_before(image_utils.make_preview(img))
    if six_grid_session.is_enabled(window):
        # Режим «шість квадратів»: сітка замість До/Після, варіанти — у фоні.
        # Авто- autofix тут не запускаємо: вибір варіанта робить людина.
        window._base = img.copy()
        window._processed = window._base.copy()
        window._preview.set_after(image_utils.make_preview(window._processed))
        window._update_buttons()
        six_grid_session.start_for_file(window, img)
        return
    saved = (getattr(window, "_per_file_state", {}) or {}).get(path) or {}
    if saved.get("base") is not None:
        window._base = saved["base"]
        processed = saved.get("processed")
        window._processed = processed if processed is not None else window._base.copy()
        window._preview.set_after(image_utils.make_preview(window._processed))
        window._preview.set_autofix_applied(saved.get("autofix_applied"))
        window._update_buttons()
        return
    window._base = img.copy()
    if had_settings:
        window._refresh_after_from_current_settings()
    else:
        window._processed = window._base.copy()
        window._preview.set_after(image_utils.make_preview(window._processed))
    if run_autofix_on_first and window._settings.get("auto_apply_autofix", True):
        window._do_autofix_classic()
    else:
        window._update_buttons()

def on_queue_selection(window, path: str):
    """Клік на файл у списку — завантажуємо для перегляду."""
    try:
        # Завдання 2.1: зупиняємо попередній фоновий потік, якщо ще виконується
        if window._single_thread is not None and window._single_thread.isRunning():
            window._logger.warning("_on_queue_selection: попередній потік ще виконується — очищуємо")
            window._cleanup_single_thread()
        # Завдання 2.2: очищуємо кеш прев'ю перед завантаженням нового файлу
        window._show_deskew_buttons(False)
        image_utils.preview_cache_clear()
        # Скидаємо режим редагування перспективи для попереднього зображення
        window._preview.disable_perspective_edit()
        window._store_current_settings()
        window._store_current_base()
        img = loader.load(path)
        window._activate_file(path, img, run_autofix_on_first=True)
    except Exception as e:
        window._logger.error(f"Помилка завантаження файлу {path}: {e}", exc_info=True)
        window._set_status(f"Помилка завантаження: {e}")

# ------------------------------------------------------------------
# Обробка зображень
