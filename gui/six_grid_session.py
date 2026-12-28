"""
Сесія режиму «шість квадратів»: фоновий рахунок варіантів і перемикання вигляду.

Винесено з головного вікна (зразок — gui/perspective_session.py): функції
отримують вікно як носія стану. Стан сесії живе на вікні (_six_grid_*
атрибути, створює setup). Головне вікно про сесію не знає — інтеграція
лише у main_layout (побудова) та file_activation (відкриття файлу).
"""

from typing import Optional

import numpy as np
from PyQt6 import sip
from PyQt6.QtCore import QThread, QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication

from gui import six_grid as six_grid_ui
from processing import six_grid_extras, six_grid_recipes
from utils import image_utils

# Максимальна сторона зменшеної копії для тайлів сітки (швидкий рахунок)
GRID_TILE_MAX_SIDE = 480

# Сторінки QStackedWidget вигляду (0 — створює main_layout)
VIEW_GRID = 1

# Нейтральні значення повзунків програми — запасний варіант, коли вікно
# не має панелі інструментів (тестові заглушки сесії).
_NEUTRAL_VALS = {
    "shadow_highlight": 0.0,
    "brightness": 0.0,
    "contrast": 0.0,
    "sharpen_strength": 0.0,
    "hdr_strength": 0.0,
    "grayscale": False,
}


def _controls_values(window) -> dict:
    """Поточні повзунки програми (ті самі, що й у звичному До/Після).

    Тайли сітки показують рецепт разом із цими значеннями, інакше превʼю
    не відповідає результату після кліку, коли повзунки ненейтральні."""
    vals = dict(_NEUTRAL_VALS)
    controls = getattr(window, "_controls", None)
    if controls is not None:
        try:
            current = controls.values()
        except Exception:
            current = None
        if isinstance(current, dict):
            for key in _NEUTRAL_VALS:
                if key in current:
                    vals[key] = current[key]
    return vals


def _variant_vals(window, key: str, base_vals: dict) -> dict:
    """Ефективні повзунки тайтла: живі повзунки, перекриті extras цього варіанта."""
    return six_grid_extras.effective_values(getattr(window, "_settings", None), key, base_vals)


# Ім'я extras-обробки → метод панелі, що ставить повзунок мовчки (без сигналу).
_PANEL_SETTERS = {"shadow_highlight": "set_shadow_highlight", "brightness": "set_brightness",
                  "contrast": "set_contrast", "sharpen_strength": "set_sharpen",
                  "hdr_strength": "set_hdr", "grayscale": "set_grayscale"}


def _apply_extras_to_controls(window, key: str):
    """Ставить панель програми у значення extras обраного тайтла.

    Без цього наступний рух повзунка перерахував би «Після» живими
    значеннями й розійшовся б із тайтлом, який щойно клікнули."""
    extras = six_grid_extras.extras_for_variant(getattr(window, "_settings", None), key)
    if not extras:
        return
    controls = getattr(window, "_controls", None)
    if controls is None:
        return
    try:
        for name, value in extras.items():
            setter = getattr(controls, _PANEL_SETTERS[name], None)
            if setter is not None:
                setter(value)
    except Exception as exc:
        logger = getattr(window, "_logger", None)
        if logger is not None:
            logger.warning(f"сітка: extras тайтла {key} не перенесено в панель: {exc}")


def _manual_display(window, image: np.ndarray, vals: dict):
    """Застосовує поточні повзунки програми до картинки тайла (копія)."""
    manual = getattr(window, "_manual_result", None)
    if manual is None:
        return image
    try:
        return manual(image.copy(), dict(vals))
    except Exception as exc:
        logger = getattr(window, "_logger", None)
        if logger is not None:
            logger.warning(f"сітка: повзунки програми не застосовано до тайла: {exc}")
        return image


class SixGridComputeWorker(QObject):
    """Фоновий рахунок п'яти варіантів на зменшеному зображенні.

    Варіанти рахуються послідовно; кожен готовий надходить окремим сигналом
    (тайли заповнюються поступово). Між варіантами перевіряється скасування.
    Часткова помилка одного варіанта не зупиняє інших.
    """

    variant_ready = pyqtSignal(int, str, object)   # (покоління, ключ, BGR ndarray)
    variant_error = pyqtSignal(int, str, str)      # (покоління, ключ, повідомлення)
    finished = pyqtSignal()

    def __init__(self, image: np.ndarray, settings: dict, generation: int, full_image=None):
        super().__init__()
        self._image = image
        self._settings = settings
        self._generation = generation
        # Повний розмір — лише для класифікації документа автофікса (гібрид:
        # тип визначається на повному розмірі, обробка тайла — на зменшеному).
        self._full_image = full_image
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            settings = self._settings or {}
            if self._full_image is not None and not self._cancelled:
                try:
                    forced = six_grid_recipes.classify_doc_type(self._full_image, settings)
                except Exception:
                    forced = None  # тоді автофікс класифікує сам, як раніше
                if forced:
                    settings = dict(settings)
                    settings["six_grid_forced_doc_type"] = forced
            for key in six_grid_recipes.VARIANT_KEYS:
                if self._cancelled:
                    return
                try:
                    result = six_grid_recipes.build_variant(key, self._image, settings)
                    self.variant_ready.emit(self._generation, key, result)
                except Exception as exc:
                    self.variant_error.emit(self._generation, key, str(exc))
        finally:
            self.finished.emit()
            # Самознищення разом із потоком: deleteLater у власному потоці
            # обробляється при його завершенні. Без цього C++-об'єкт воркера
            # витікає на кожен відкритий файл (у потоці, що вже помер,
            # відложені видалення не обробляються).
            self.deleteLater()


class _SixGridBridge(QObject):
    """Місток між фоновим потоком і GUI-потоком.

    Живе в GUI-потоці (створюється в setup), тому auto-connection з
    сигналами воркера виконує слоти в GUI-потоці (queued).
    """

    def __init__(self, window):
        super().__init__()
        self._window = window

    def _is_current(self, generation: int) -> bool:
        return generation == getattr(self._window, "_six_grid_generation", -1)

    def on_variant(self, generation: int, key: str, image: np.ndarray):
        if not self._is_current(generation):
            return
        # Зберігаємо чистий рецепт: повзунки й Ч/Б накладаються лише на
        # показ, тож перемикання миттєві й без подвійного фільтра.
        tiles = getattr(self._window, "_six_grid_recipe_tiles", None)
        if tiles is None:
            tiles = {}
            self._window._six_grid_recipe_tiles = tiles
        tiles[key] = image
        display = _manual_display(
            self._window, image, _variant_vals(self._window, key, _controls_values(self._window))
        )
        self._window._six_grid.set_variant(key, display)

    def on_error(self, generation: int, key: str, message: str):
        if self._is_current(generation):
            tiles = getattr(self._window, "_six_grid_recipe_tiles", None)
            if tiles is not None:
                tiles.pop(key, None)
            self._window._logger.warning(f"сітка: варіант {key} не зібрався: {message}")


def refresh_display_tiles(window, vals=None):
    """Перемальовує тайли варіантів із збережених рецептів поточними повзунками.

    Оригінальний тайл не чіпається: він завжди чистий оригінал. Рецепти
    при цьому не перераховуються — лише легкі ручні корекції на 480px."""
    tiles = getattr(window, "_six_grid_recipe_tiles", None) or {}
    if not tiles:
        return
    if vals is None:
        vals = _controls_values(window)
    grid = getattr(window, "_six_grid", None)
    if grid is None:
        return
    for key, image in list(tiles.items()):
        grid.set_variant(key, _manual_display(window, image, _variant_vals(window, key, vals)))


def _queue_display_refresh(window, vals=None):
    """Відкладене оновлення тайлів після руху повзунків (debounce як у вікна)."""
    window._six_grid_pending_vals = dict(vals) if isinstance(vals, dict) else _controls_values(window)
    timer = getattr(window, "_six_grid_display_timer", None)
    if timer is None:
        refresh_display_tiles(window, window._six_grid_pending_vals)
    else:
        timer.start(120)


def is_enabled(window) -> bool:
    """Чи увімкнено режим «шість квадратів» поточними налаштуваннями."""
    return bool(getattr(window, "_settings", {}).get("six_grid_enabled", False))


def setup(window):
    """Створює віджет сітки, вбудовує його у стек вигляду та під'єднує сигнали.

    Викликається з main_layout.build_ui після побудови панелей. Сесія сама
    слухає збереження налаштувань і вихід додатку — головне вікно про неї
    не знає.
    """
    grid = six_grid_ui.SixGridWidget()
    window._six_grid = grid
    window._six_grid_bridge = _SixGridBridge(window)
    window._six_grid_thread: Optional[QThread] = None
    window._six_grid_worker: Optional[SixGridComputeWorker] = None
    window._six_grid_generation = 0

    window._view_stack.addWidget(grid)   # індекс 1: прев'ю додано першим у main_layout
    grid.variant_selected.connect(lambda key: on_variant_selected(window, key))
    window._btn_back_grid.clicked.connect(lambda: show_grid(window))
    window._settings_win.settings_saved.connect(lambda s: on_settings_saved(window, s))

    # Тайли оновлюються від поточних повзунків програми (зокрема Ч/Б) без
    # перерахунку рецептів; гачок для тихого відновлення повзунків (undo/redo,
    # відкриття файлу) ставить головне вікно у _restore_file_settings.
    window._six_grid_refresh = lambda: refresh_display_tiles(window)
    window._six_grid_pending_vals = None
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(lambda: refresh_display_tiles(window, getattr(window, "_six_grid_pending_vals", None)))
    window._six_grid_display_timer = timer
    controls = getattr(window, "_controls", None)
    if controls is not None and hasattr(controls, "changed"):
        controls.changed.connect(lambda vals=None: _queue_display_refresh(window, vals))

    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(lambda: shutdown(window))


def _stop_thread(window):
    """Скасовує фоновий рахунок і прибирає потік (патерн _cleanup_single_thread).

    Посилання очищаються одразу. Потік міг уже завершитись сам: тоді
    deleteLater видалив його C++-об'єкт, а Python-обгортка лишилась —
    sip.isdeleted страхує від звертання до мертвої обгортки
    (RuntimeError: wrapped C/C++ object ... has been deleted).
    """
    worker = window._six_grid_worker
    thread = window._six_grid_thread
    window._six_grid_worker = None
    window._six_grid_thread = None
    if worker is not None and not sip.isdeleted(worker):
        worker.cancel()
    if thread is not None and not sip.isdeleted(thread):
        if thread.isRunning():
            thread.quit()
            if not thread.wait(2000):
                window._logger.warning("сітка: потік не встиг завершитись за 2с")
        thread.deleteLater()
    if worker is not None and not sip.isdeleted(worker):
        worker.deleteLater()


def start_for_file(window, img: np.ndarray):
    """Новий файл у режимі сітки: скид тайлів, фоновий рахунок п'яти варіантів."""
    _stop_thread(window)
    window._six_grid_generation += 1
    generation = window._six_grid_generation

    small = image_utils.make_preview(img, GRID_TILE_MAX_SIDE)
    window._six_grid_recipe_tiles = {}
    window._six_grid_pending_vals = None
    _timer = getattr(window, "_six_grid_display_timer", None)
    if _timer is not None:
        _timer.stop()
    window._six_grid.reset_all()
    window._six_grid.set_original(small)
    show_grid(window)

    worker = SixGridComputeWorker(small, dict(window._settings), generation, full_image=img)
    thread = QThread()
    thread.setObjectName("SixGridComputeThread")
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.variant_ready.connect(window._six_grid_bridge.on_variant)
    worker.variant_error.connect(window._six_grid_bridge.on_error)
    worker.finished.connect(thread.quit)
    thread.finished.connect(thread.deleteLater)
    window._six_grid_worker = worker
    window._six_grid_thread = thread
    thread.start()


def show_grid(window):
    """Показує сітку замість До/Після."""
    window._view_stack.setCurrentIndex(VIEW_GRID)
    window._btn_back_grid.setVisible(False)
    refresh_display_tiles(window)


def show_preview(window):
    """Показує стандартний вигляд До/Після + кнопку повернення до сітки."""
    window._view_stack.setCurrentIndex(0)
    window._btn_back_grid.setVisible(is_enabled(window) and window._orig is not None)


def _commit_selected(window, result: np.ndarray, label: str, vals: dict):
    """Комітить рецепт у _base, а «Після» показує його з поточними повзунками.

    Так само працює звичайний режим: _base — результат операції,
    _processed — він же з ручними налаштуваннями програми. Тому тайл,
    який щойно клікнули, і «Після» однакові за налаштуваннями."""
    window._commit_base_result(result, label)
    manual = getattr(window, "_manual_result", None)
    if manual is None:
        return
    try:
        processed = manual(result.copy(), dict(vals))
    except Exception as exc:
        logger = getattr(window, "_logger", None)
        if logger is not None:
            logger.warning(f"сітка: повзунки програми не застосовано після вибору: {exc}")
        return
    window._processed = processed
    preview = getattr(window, "_preview", None)
    if preview is not None:
        preview.set_after(image_utils.make_preview(processed))


def on_variant_selected(window, key: str):
    """Клік по тайлу: оригінал — одразу; варіант — повний розмір у фоні."""
    if window._orig is None:
        return
    vals_snapshot = _controls_values(window)
    if key == six_grid_ui.ORIGINAL_KEY:
        _commit_selected(window, window._orig.copy(), "Шість квадратів: обрано «оригінал»", vals_snapshot)
        show_preview(window)
        return
    vals_snapshot = _variant_vals(window, key, vals_snapshot)

    _stop_thread(window)
    path_snapshot = window._current_path
    source = window._orig.copy()
    settings_snapshot = dict(window._settings)

    def _work():
        return six_grid_recipes.build_variant(key, source, settings_snapshot)

    def _on_done(result):
        if window._current_path != path_snapshot:
            return  # файл уже змінився — ігноруємо застарілий результат
        _apply_extras_to_controls(window, key)
        _commit_selected(window, result, f"Шість квадратів: обрано «{key}»", vals_snapshot)
        show_preview(window)

    window._run_in_background(_work, _on_done)


def on_settings_saved(window, s: dict):
    """Зміна налаштувань: режим ввімкнено/вимкнено застосовуємо одразу."""
    if not s.get("six_grid_enabled", False):
        _stop_thread(window)
        if window._view_stack.currentIndex() == VIEW_GRID:
            show_preview(window)
        return
    if window._orig is not None:
        start_for_file(window, window._orig)


def shutdown(window):
    """aboutToQuit: зупинити фоновий рахунок, щоб не обривати потік."""
    _stop_thread(window)
