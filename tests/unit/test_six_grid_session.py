"""
Тести сесії «шість квадратів»: воркер варіантів (скасування, часткові збої),
місток із поколіннями, вибір варіанта, реакція на зміну налаштувань.
"""

import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import sip
from PyQt6.QtWidgets import QApplication

from gui import six_grid_session as ses
from processing import six_grid_recipes


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _img(value=128):
    return np.full((40, 60, 3), value, dtype=np.uint8)


# ---------------------------------------------------------------- воркер

def test_worker_emits_all_five_variants(qapp):
    worker = ses.SixGridComputeWorker(_img(), {}, generation=7)
    ready, errors = [], []
    worker.variant_ready.connect(lambda gen, key, im: ready.append((gen, key, im.shape)))
    worker.variant_error.connect(lambda gen, key, msg: errors.append((gen, key)))
    done = []
    worker.finished.connect(lambda: done.append(True))

    worker.run()

    assert [key for _gen, key, _shape in ready] == list(six_grid_recipes.VARIANT_KEYS)
    assert all(gen == 7 for gen, _key, _shape in ready)
    assert errors == []
    assert done == [True]


def test_worker_cancel_stops_remaining(qapp):
    worker = ses.SixGridComputeWorker(_img(), {}, generation=1)
    ready = []
    worker.variant_ready.connect(lambda gen, key, im: ready.append(key))
    done = []
    worker.finished.connect(lambda: done.append(True))

    worker.cancel()
    worker.run()

    assert ready == []
    assert done == [True]   # finished емітується навіть після скасування


def test_worker_partial_error_does_not_stop_others(qapp, monkeypatch):
    original = six_grid_recipes.build_variant

    def _flaky(key, image, settings=None):
        if key == "contrast":
            raise ValueError("тестова помилка")
        return original(key, image, settings)

    monkeypatch.setattr(six_grid_recipes, "build_variant", _flaky)
    worker = ses.SixGridComputeWorker(_img(), {}, generation=2)
    ready, errors = [], []
    worker.variant_ready.connect(lambda gen, key, im: ready.append(key))
    worker.variant_error.connect(lambda gen, key, msg: errors.append((key, msg)))

    worker.run()

    assert "contrast" not in ready
    assert len(ready) == len(six_grid_recipes.VARIANT_KEYS) - 1
    assert len(errors) == 1 and errors[0][0] == "contrast"


# ---------------------------------------------------------------- місток

class _FakeGrid:
    def __init__(self):
        self.filled = []
        self.original = None

    def reset_all(self):
        self.filled = []
        self.original = None

    def set_original(self, image):
        self.original = image.shape

    def set_variant(self, key, image):
        self.filled.append(key)


class _FakeLogger:
    def __init__(self):
        self.warnings = []

    def warning(self, msg):
        self.warnings.append(msg)


class _FakeWindow:
    def __init__(self, generation=1):
        self._six_grid_generation = generation
        self._six_grid = _FakeGrid()
        self._logger = _FakeLogger()


def test_bridge_ignores_stale_generation(qapp):
    window = _FakeWindow(generation=5)
    bridge = ses._SixGridBridge(window)

    bridge.on_variant(4, "sharpen", _img())    # застаріле — інше покоління
    assert window._six_grid.filled == []

    bridge.on_variant(5, "sharpen", _img())    # поточне
    assert window._six_grid.filled == ["sharpen"]


def test_bridge_error_only_for_current_generation(qapp):
    window = _FakeWindow(generation=3)
    bridge = ses._SixGridBridge(window)

    bridge.on_error(2, "blur", "стара помилка")
    assert window._logger.warnings == []

    bridge.on_error(3, "blur", "помилка")
    assert len(window._logger.warnings) == 1


# ---------------------------------------------------------------- is_enabled

def test_is_enabled_reads_settings(qapp):
    class _W:
        _settings = {"six_grid_enabled": True}

    class _Off:
        _settings = {}

    assert ses.is_enabled(_W()) is True
    assert ses.is_enabled(_Off()) is False


# ---------------------------------------------------------------- вибір варіанта

class _FakeStack:
    def __init__(self):
        self.index = 0

    def setCurrentIndex(self, i):
        self.index = i

    def currentIndex(self):
        return self.index


class _FakeButton:
    def __init__(self):
        self.visible = True

    def setVisible(self, v):
        self.visible = v


class _FakeWindowFull:
    """Мінімум стану вікна для on_variant_selected/show_preview."""

    def __init__(self, path="/a.jpg"):
        self._settings = {"six_grid_enabled": True}
        self._orig = _img()
        self._base = _img()
        self._current_path = path
        self._view_stack = _FakeStack()
        self._btn_back_grid = _FakeButton()
        self._six_grid_thread = None
        self._six_grid_worker = None
        self.committed = []
        self.background_ran = []

    def _commit_base_result(self, result, status=None, **kwargs):
        self.committed.append((result, status))

    def _run_in_background(self, func, on_finished, button_to_lock=None):
        self.background_ran.append(True)
        on_finished(func())

    def _stop_thread(self):
        pass


def test_select_original_commits_immediately(qapp):
    window = _FakeWindowFull()
    ses.on_variant_selected(window, ses.six_grid_ui.ORIGINAL_KEY)
    assert len(window.committed) == 1
    assert window.background_ran == []          # без фонового рахунку
    assert window._view_stack.index == 0        # До/Після
    assert window._btn_back_grid.visible is True


def test_select_variant_runs_background_and_commits(qapp):
    window = _FakeWindowFull()
    ses.on_variant_selected(window, "sharpen")
    assert window.background_ran == [True]
    assert len(window.committed) == 1
    assert window._view_stack.index == 0
    assert window._btn_back_grid.visible is True


def test_select_variant_stale_path_not_committed(qapp):
    window = _FakeWindowFull()
    real_run = window._run_in_background

    def _deferred(func, on_finished, button_to_lock=None):
        window.background_ran.append(True)
        window._current_path = "/b.jpg"         # файл змінився під час рахунку
        on_finished(func())

    window._run_in_background = _deferred
    ses.on_variant_selected(window, "contrast")
    assert window.committed == []               # застарілий результат відкинуто


def test_select_without_orig_does_nothing(qapp):
    window = _FakeWindowFull()
    window._orig = None
    ses.on_variant_selected(window, "sharpen")
    assert window.committed == []
    assert window.background_ran == []


# ---------------------------------------------------------------- життєвий цикл потоку

def _pump_until(qapp, predicate, timeout=5.0):
    """Крутить обробку подій, доки predicate нестане істиною (або тайм-аут)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.005)
        if predicate():
            return True
    return False


class _FakeWindowThread:
    """Мінімум стану вікна для start_for_file з реальним QThread."""

    def __init__(self):
        self._settings = {}
        self._six_grid_generation = 0
        self._six_grid = _FakeGrid()
        self._logger = _FakeLogger()
        self._six_grid_bridge = ses._SixGridBridge(self)
        self._view_stack = _FakeStack()
        self._btn_back_grid = _FakeButton()
        self._six_grid_thread = None
        self._six_grid_worker = None


def test_next_file_after_thread_finished_no_crash(qapp):
    """Регресія (скарга користувача): потік завершився сам, deleteLater видалив
    його C++-об'єкт — відкриття наступного файлу не повинно падати з
    RuntimeError: wrapped C/C++ object of type QThread has been deleted."""
    window = _FakeWindowThread()
    ses.start_for_file(window, _img())
    thread = window._six_grid_thread
    assert _pump_until(qapp, lambda: sip.isdeleted(thread))

    # Імітуємо відкриття наступного файлу — всередині _stop_thread раніше падало
    ses.start_for_file(window, _img())
    assert window._six_grid_thread is not None
    assert not sip.isdeleted(window._six_grid_thread)
    ses._stop_thread(window)
    assert window._six_grid_thread is None


def test_worker_deleted_with_thread(qapp):
    """Воркер сам зникає разом із потоком — без витоку C++-об'єкта на кожен файл."""
    window = _FakeWindowThread()
    ses.start_for_file(window, _img())
    worker = window._six_grid_worker
    assert _pump_until(qapp, lambda: sip.isdeleted(worker))
    ses._stop_thread(window)
