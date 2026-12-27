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
from PyQt6.QtCore import QThread, QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication

from gui import six_grid as six_grid_ui
from processing import six_grid_recipes
from utils import image_utils

# Максимальна сторона зменшеної копії для тайлів сітки (швидкий рахунок)
GRID_TILE_MAX_SIDE = 480

# Сторінки QStackedWidget вигляду (0 — створює main_layout)
VIEW_GRID = 1


class SixGridComputeWorker(QObject):
    """Фоновий рахунок п'яти варіантів на зменшеному зображенні.

    Варіанти рахуються послідовно; кожен готовий надходить окремим сигналом
    (тайли заповнюються поступово). Між варіантами перевіряється скасування.
    Часткова помилка одного варіанта не зупиняє інших.
    """

    variant_ready = pyqtSignal(int, str, object)   # (покоління, ключ, BGR ndarray)
    variant_error = pyqtSignal(int, str, str)      # (покоління, ключ, повідомлення)
    finished = pyqtSignal()

    def __init__(self, image: np.ndarray, settings: dict, generation: int):
        super().__init__()
        self._image = image
        self._settings = settings
        self._generation = generation
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            for key in six_grid_recipes.VARIANT_KEYS:
                if self._cancelled:
                    return
                try:
                    result = six_grid_recipes.build_variant(key, self._image, self._settings)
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
        if self._is_current(generation):
            self._window._six_grid.set_variant(key, image)

    def on_error(self, generation: int, key: str, message: str):
        if self._is_current(generation):
            self._window._logger.warning(f"сітка: варіант {key} не зібрався: {message}")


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
    window._six_grid.reset_all()
    window._six_grid.set_original(small)
    show_grid(window)

    worker = SixGridComputeWorker(small, dict(window._settings), generation)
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


def show_preview(window):
    """Показує стандартний вигляд До/Після + кнопку повернення до сітки."""
    window._view_stack.setCurrentIndex(0)
    window._btn_back_grid.setVisible(is_enabled(window) and window._orig is not None)


def on_variant_selected(window, key: str):
    """Клік по тайлу: оригінал — одразу; варіант — повний розмір у фоні."""
    if window._orig is None:
        return
    if key == six_grid_ui.ORIGINAL_KEY:
        window._commit_base_result(window._orig.copy(), "Шість квадратів: обрано «оригінал»")
        show_preview(window)
        return

    _stop_thread(window)
    path_snapshot = window._current_path
    source = window._orig.copy()
    settings_snapshot = dict(window._settings)

    def _work():
        return six_grid_recipes.build_variant(key, source, settings_snapshot)

    def _on_done(result):
        if window._current_path != path_snapshot:
            return  # файл уже змінився — ігноруємо застарілий результат
        window._commit_base_result(result, f"Шість квадратів: обрано «{key}»")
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
