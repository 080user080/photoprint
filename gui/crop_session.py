"""
Crop-сесія: hover-рамка на панелі «До», live-прев'ю та коміт кадрування.

Винесено з головного вікна (зразок — gui/perspective_session.py): функції
отримують вікно як носія стану. Стан сесії живе на вікні (_crop_* атрибути,
створює __init__). Рамка та кружечки живуть на панелі «До»; коміт відбувається,
коли курсор виходить за межі зображення.
"""

import time
from typing import Optional

import numpy as np

from gui.edit_state import EditMode
from gui import preview_points
from processing import pipeline
from utils import image_utils


def active_source(window) -> Optional[np.ndarray]:
    """Повертає стабільне джерело координат поточної crop-сесії."""
    try:
        source = getattr(window, "_crop_source", None)
    except RuntimeError:
        source = None
    return source if source is not None else window._base


def ensure_source(window) -> Optional[np.ndarray]:
    """Створює незмінне джерело при першому вході в crop-сесію.

    Джерело — поточний `_base` (усі зроблені корекції: перспективу,
    autofix тощо), а не оригінал файлу: інакше кадрування мовчки
    скидало б накопичені корекції, і «Після» поверталось до оригіналу.

    Джерело оновлюється щоразу, коли `_base` замінений новим
    об'єктом (коміт кадрування, warp перспективи, undo): застаріле
    джерело попередньої сесії кадрувало б з минулого стану і втрачало
    свіжі корекції. `_base` ніколи не змінюється на місці, тож
    ідентичність об'єкта — надійна ознака застарілого джерела.
    """
    if window._base is None:
        return None
    try:
        origin = getattr(window, "_crop_source_origin", None)
    except RuntimeError:  # тестове вікно без __init__
        origin = None
    if window._crop_source is None or origin is not window._base:
        window._crop_source = window._base.copy()
        window._crop_source_origin = window._base
    return window._crop_source


def _display_image(window, source):
    """Зображення, яке зараз показує панель «До» — завжди оригінал файлу.

    Рамка кадрування малюється на «До», тому всі координати рамки
    прив'язані до того, що там показано, а не до джерела кадрування.
    """
    try:
        orig = getattr(window, "_orig", None)
    except RuntimeError:  # тестове вікно без __init__
        orig = None
    return orig if orig is not None else source


def _set_frame(window, source, corners_full, allow_outside: bool = False) -> None:
    """Ставить рамку на панелі «До»: кути у просторі джерела → простір «До».

    Коли розміри джерела й оригіналу збігаються (autofix змінює лише
    пікселі) — перенесення тотожне. Коли відрізняються (warp перспективи,
    попередній crop) — пропорційний перенос, зразок `show_perspective_points`.
    `allow_outside=True` — шлях авто-перспективи: кути можуть трохи виходити
    за фото в межах запасу кружечків.
    """
    display = _display_image(window, source)
    display_corners = preview_points.scale_corners_between_spaces(
        corners_full, source.shape, display.shape
    )
    window._preview._before.set_crop_rect(
        preview_points.corners_to_preview_pts(display_corners, display),
        allow_outside=allow_outside,
    )


def _points_to_source_corners(window, source, points) -> np.ndarray:
    """Зворотне перерахування: точки прев'ю «До» → простір джерела кадрування."""
    display = _display_image(window, source)
    corners = preview_points.preview_pts_to_corners(points, display)
    return preview_points.scale_corners_between_spaces(
        corners, display.shape, source.shape
    )


def cleanup_detect_thread(window) -> None:
    """TODO2 крок 3.2: безпечно завершує crop-detect потік та звільняє ресурси."""
    if window._crop_detect_thread is not None:
        if window._crop_detect_thread.isRunning():
            window._crop_detect_thread.quit()
            if not window._crop_detect_thread.wait(3000):
                window._logger.warning("CropDetectWorker thread did not finish within 3s timeout")
        window._crop_detect_thread.deleteLater()
        window._crop_detect_thread = None
    if window._crop_detect_worker is not None:
        window._crop_detect_worker.deleteLater()
        window._crop_detect_worker = None
    window._crop_detection_base_reference = None
    window._crop_detection_base_id = None
    window._crop_detection_started = 0.0


def on_session_requested(window) -> None:
    """Показує безпечну стартову рамку по межах поточного зображення.

    Кадрування не залежить від фонової авто-детекції: користувач
    синхронно отримує активну рамку точно по межах зображення.
    """
    if window._base is None:
        return
    window._set_edit_mode(EditMode.CROP)
    source = ensure_source(window)
    if source is None:
        return
    # Панель «До» не замінюється: вона завжди показує оригінал файлу.
    # Джерелом кадрування є `_base` (з корекціями), тому координати
    # рамки перераховуються між простором джерела і простором «До».
    base_id = id(source)
    if (window._crop_default_corners_full is not None
            and window._crop_default_corners_base_id == base_id):
        _set_frame(window, source, window._crop_default_corners_full)
        window._preview._before.set_crop_ready(True)
        return

    # TODO: авто-детекція контуру документа тимчасово вимкнена — рамка
    # стартує на весь кадр (рішення Блоку 3, 2026-08).
    corners_full = preview_points.full_frame_crop_corners(source)
    window._crop_default_corners_full = corners_full.copy()
    window._crop_default_corners_base_id = base_id
    _set_frame(window, source, corners_full)
    window._preview._before.set_crop_ready(True)


def on_detection_finished(window, corners_full) -> None:
    base_reference = window._crop_detection_base_reference
    base_id = window._crop_detection_base_id
    started = window._crop_detection_started
    if base_reference is None or base_id is None:
        window._crop_detection_in_progress = False
        return
    window._logger.debug("crop detection: %.2f ms, input=%s", (time.perf_counter() - started) * 1000, base_reference.shape)
    if window._base is not base_reference or id(window._base) != base_id:
        window._crop_detection_in_progress = False
        return
    if corners_full is None:
        corners_full = preview_points.full_frame_crop_corners(base_reference)
    window._crop_default_corners_full = np.asarray(corners_full, dtype=np.float32).copy()
    window._crop_default_corners_base_id = base_id
    window._preview._before.set_crop_rect(
        preview_points.corners_to_preview_pts(window._crop_default_corners_full, base_reference)
    )
    window._crop_detection_in_progress = False


def on_detection_error(window, message) -> None:
    base_reference = window._crop_detection_base_reference
    base_id = window._crop_detection_base_id
    window._logger.warning("crop detection failed: %s", message)
    if base_reference is not None and window._base is base_reference and id(window._base) == base_id:
        window._crop_default_corners_full = preview_points.full_frame_crop_corners(base_reference)
        window._crop_default_corners_base_id = base_id
        window._preview._before.set_crop_rect(
            preview_points.corners_to_preview_pts(window._crop_default_corners_full, base_reference)
        )
    window._crop_detection_in_progress = False


def on_preview_changed(window, _points: list) -> None:
    """Оновлює AFTER під час hover-редагування, не змінюючи `_base`.

    Це дає користувачу негайне візуальне підтвердження crop/перспективи,
    тоді як остаточний коміт відбувається лише після виходу з hover-сесії.
    """
    source = active_source(window)
    if source is None:
        return
    crop_pts_preview, persp_pts_preview, persp_detached = window._preview.get_crop_state()
    if len(crop_pts_preview) != 4 or len(persp_pts_preview) != 4:
        return
    try:
        crop_corners_full = _points_to_source_corners(
            window, source, crop_pts_preview
        )
        cropped = pipeline.run_crop_rect(source, crop_corners_full)
        if all(not detached for detached in persp_detached):
            result = cropped
        else:
            persp_corners_full = _points_to_source_corners(
                window, source, persp_pts_preview
            )
            x_min = float(crop_corners_full[:, 0].min())
            y_min = float(crop_corners_full[:, 1].min())
            persp_corners_full[:, 0] -= x_min
            persp_corners_full[:, 1] -= y_min
            result = pipeline.run_crop_pin_perspective(cropped, persp_corners_full)
        window._processed = result.copy()
        window._preview.set_after(image_utils.make_preview(result))
    except Exception as exc:
        window._logger.error("Помилка live-прев'ю кадрування: %s", exc, exc_info=True)


def on_session_committed(window) -> None:
    """Комітить crop, перспективу і, за потреби, Auto Fix одним Undo."""
    source = active_source(window)
    if window._base is None or source is None:
        return
    window._set_edit_mode(EditMode.CROP)

    path_snapshot = window._current_path
    base_reference = window._base
    source_snapshot = source.copy()
    crop_pts_preview, persp_pts_preview, persp_detached = window._preview.get_crop_state()
    if len(crop_pts_preview) != 4 or len(persp_pts_preview) != 4:
        return

    try:
        crop_corners_full = _points_to_source_corners(
            window, source_snapshot, crop_pts_preview
        )
        cropped = pipeline.run_crop_rect(source_snapshot, crop_corners_full)
        if all(not detached for detached in persp_detached):
            final = cropped
        else:
            persp_corners_full = _points_to_source_corners(
                window, source_snapshot, persp_pts_preview
            )
            x_min = float(crop_corners_full[:, 0].min())
            y_min = float(crop_corners_full[:, 1].min())
            persp_corners_cropped = persp_corners_full.copy()
            persp_corners_cropped[:, 0] -= x_min
            persp_corners_cropped[:, 1] -= y_min
            final = pipeline.run_crop_pin_perspective(
                cropped, persp_corners_cropped
            )
    except Exception as exc:
        window._logger.error("Помилка коміту кадрування: %s", exc, exc_info=True)
        window._set_status(f"Помилка кадрування: {exc}")
        return

    if window._current_path != path_snapshot or window._base is not base_reference:
        window._logger.warning("Застарілий коміт кадрування відкинуто")
        return

    def _commit_result(result: np.ndarray, status_msg: str, autofix_applied: str | None = None):
        if window._current_path != path_snapshot or window._base is not base_reference:
            window._logger.warning("Застарілий коміт кадрування відкинуто")
            return
        window._commit_base_result(
            result,
            status_msg,
            autofix_applied,
            update_before=False,
            update_autofix=True,
        )
        window._base_for_perspective = None
        window._perspective_corners = None
        window._perspective_cached_result = None
        # «До» не змінюється: лишається оригінал файлу. Наступна
        # crop-сесія возьме свіже джерело з нового `_base` (захист
        # застарілого джерела в ensure_source).
        window._clear_edit_mode()

    after_crop_action = window._settings.get("after_crop_action")
    if after_crop_action is None:
        after_crop_action = (
            "autofix" if window._settings.get("auto_apply_autofix", True)
            else "cropped_only"
        )
    if after_crop_action != "autofix":
        _commit_result(final, "Кадрування застосовано")
        return

    vals = window._controls.values()

    def _work():
        return window._compute_full_autofix(final.copy(), vals)

    def _on_done(payload):
        result, status_msg, log_entries = payload
        if window._current_path != path_snapshot or window._base is not base_reference:
            window._logger.debug("Кадрування: файл змінився, ігноруємо застарілий результат")
            return
        if log_entries:
            applied = [entry for entry in log_entries if entry.get("applied")]
            type_parts = [entry["detail"] for entry in applied
                          if entry["step"] in ("doc_type", "color_mode")]
            other_parts = [entry["detail"] for entry in applied
                           if entry["step"] not in ("doc_type", "color_mode")]
            detailed_status = "Auto Fix: " + " | ".join(type_parts + other_parts)
        else:
            detailed_status = status_msg
        _commit_result(result, detailed_status, "auto_fix")

    window._run_in_background(_work, _on_done, button_to_lock=window._btn_autofix)