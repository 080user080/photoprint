"""Авто-перспектива: фоновий пошук кутів документа, оранжевий контур, застосування по кліку.

Функції отримують вікно як носія стану (зразок — gui/crop_session.py).
Потокові атрибути пошуку перевикористовує `_crop_detect_*` main_window;
захист від застарілих результатів — за ідентичністю `_base` та лічильником
поколінь. Координати контуру перераховуються між просторами хелперами
crop_session/preview_points — як для рамки кадрування.
"""

from PyQt6.QtCore import QThread

from gui import crop_session, preview_points
from gui.background_workers import CropDetectWorker
from processing import auto_perspective


def _corners_to_before_pts(window, source, corners):
    """Кути документа в просторі джерела → координати панелі «До»."""
    display = crop_session._display_image(window, source)
    display_corners = preview_points.scale_corners_between_spaces(
        corners, source.shape, display.shape
    )
    return preview_points.corners_to_preview_pts(display_corners, display)


def maybe_start_detect(window) -> None:
    """Авто-пошук на старті crop-сесії: один раз для незміненого джерела.

    Працює лише коли увімкнено налаштування авто-перспективи; кнопка
    «Авто-перспектива» (on_auto_button) лишається ручним запуском.
    """
    settings = getattr(window, "_settings", None) or {}
    if not settings.get("auto_detect_perspective_enabled", False):
        return
    if window._base is None:
        return
    if getattr(window, "_crop_detection_in_progress", False):
        return
    done_ref = getattr(window, "_auto_persp_done_reference", None)
    done_id = getattr(window, "_auto_persp_done_base_id", None)
    if done_ref is window._base and done_id == id(window._base):
        return  # для цього джерела вже шукали (показали або скасували)
    _start_detection(window, immediate=False)


def on_auto_button(window) -> None:
    """Кнопка «Авто-перспектива»: негайний пошук, контур-пропозиція."""
    if window._base is None:
        return
    before = window._preview._before
    if not before.has_active_crop_session():
        window._on_crop_session_requested()
    _start_detection(window, immediate=True)


def on_contour_cancelled(window) -> None:
    """Користувач сам почав кадрування — запізнілий результат не показуємо."""
    window._auto_persp_cancelled = True


def on_contour_clicked(window, points) -> None:
    """Клік усередині контуру: bbox-рамка + кружечки на кутах + коміт."""
    source = crop_session.active_source(window)
    if source is None or window._base is None or len(points) != 4:
        window._set_status("Вийдіть курсором за межі зображення для застосування")
        return
    if window._base is not getattr(window, "_auto_persp_contour_base", None):
        # _base змінився після показу контуру — геометрія застаріла
        window._preview._before.clear_auto_contour()
        window._set_status("Зображення змінилося — натисніть «Авто-перспектива»")
        return
    corners_full = crop_session._points_to_source_corners(window, source, points)
    bbox = auto_perspective.corners_to_bounding_crop_rect(corners_full, source.shape[:2])
    # Порядок: спочатку рамка, потім кружечки — set_crop_rect скидає detached.
    crop_session._set_frame(window, source, bbox, allow_outside=True)
    window._preview._before.set_perspective_points_detached(
        _corners_to_before_pts(window, source, corners_full)
    )
    crop_session.on_preview_changed(window, [])
    crop_session.on_session_committed(window)
    window._preview._before.clear_auto_contour()


def _start_detection(window, immediate: bool) -> None:
    """Запускає фоновий пошук кутів документа (без блокування інтерфейсу)."""
    if window._base is None:
        return
    snapshot = window._base.copy()
    filename = window._current_path
    base_reference = window._base
    base_id = id(base_reference)
    generation = getattr(window, "_auto_persp_generation", 0) + 1
    window._auto_persp_generation = generation
    window._auto_persp_cancelled = False
    crop_session.cleanup_detect_thread(window)
    window._crop_detection_in_progress = True
    window._crop_detection_base_reference = base_reference
    window._crop_detection_base_id = base_id

    worker = CropDetectWorker(
        lambda: auto_perspective.find_perspective_corners(snapshot, filename=filename)
    )
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(
        lambda corners: _on_detect_done(
            window, generation, base_reference, base_id, immediate, corners
        )
    )
    worker.error.connect(
        lambda message: _on_detect_error(window, generation, message)
    )
    thread.finished.connect(thread.deleteLater)
    thread.start()
    window._crop_detect_thread = thread
    window._crop_detect_worker = worker


def _on_detect_done(window, generation, base_reference, base_id, immediate, corners) -> None:
    """Результат пошуку: контур-пропозиція або мовчання/статус (тільки кнопка)."""
    if getattr(window, "_auto_persp_generation", 0) != generation:
        return  # застарілий результат попереднього пошуку
    window._crop_detection_in_progress = False
    window._auto_persp_done_reference = base_reference
    window._auto_persp_done_base_id = base_id
    try:
        _apply_detect_result(window, base_reference, base_id, immediate, corners)
    finally:
        # Потік пошуку мусить зупинитись і бути прибраним: інакше вікно
        # вважає себе зайнятим (_has_running_threads) і блокує кнопки,
        # а закриття чекає «висячий» потік і мусить примусово.
        crop_session.cleanup_detect_thread(window)
        window._update_buttons()


def _apply_detect_result(window, base_reference, base_id, immediate, corners) -> None:
    if window._base is not base_reference or id(window._base) != base_id:
        return  # зображення змінилося під час пошуку
    if getattr(window, "_auto_persp_cancelled", False):
        return  # користувач уже почав кадрування вручну
    if corners is None:
        if immediate:
            window._set_status("Документ не знайдено — кадруйте вручну")
        return
    window._auto_persp_contour_base = base_reference
    window._preview._before.set_auto_contour(
        _corners_to_before_pts(window, base_reference, corners)
    )
    if immediate:
        window._set_status("Документ знайдено — клікніть усередині контуру")


def _on_detect_error(window, generation, message) -> None:
    if getattr(window, "_auto_persp_generation", 0) != generation:
        return
    window._crop_detection_in_progress = False
    window._logger.warning("Авто-перспектива: помилка пошуку: %s", message)
    crop_session.cleanup_detect_thread(window)
    window._update_buttons()
