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
from processing import pipeline, six_grid_recipes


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


# ---------------------------------------------------------------- ті самі повзунки програми

def _color_img():
    """Рівний колір із різними каналами — щоб було видно чорно-білість."""
    return np.full((20, 30, 3), (30, 120, 220), dtype=np.uint8)


def _is_gray(img):
    return bool(np.array_equal(img[:, :, 0], img[:, :, 1]) and np.array_equal(img[:, :, 1], img[:, :, 2]))


class _RecorderGrid:
    def __init__(self):
        self.variants = {}
        self.original = None

    def set_variant(self, key, image):
        self.variants[key] = image

    def set_original(self, image):
        self.original = image

    def reset_all(self):
        self.variants = {}
        self.original = None


class _FakeControls:
    def __init__(self, **vals):
        self._vals = {
            "shadow_highlight": 0.0, "brightness": 0.0, "contrast": 0.0,
            "sharpen_strength": 0.0, "hdr_strength": 0.0, "grayscale": False,
        }
        self._vals.update(vals)

    def values(self):
        return dict(self._vals)

    # Мовчазні сеттери панелі (як ControlsPanel.set_*): пишуть у _vals без сигналів.
    def set_shadow_highlight(self, v, silent=True):
        self._vals["shadow_highlight"] = v

    def set_brightness(self, v, silent=True):
        self._vals["brightness"] = v

    def set_contrast(self, v, silent=True):
        self._vals["contrast"] = v

    def set_sharpen(self, v, silent=True):
        self._vals["sharpen_strength"] = v

    def set_hdr(self, v, silent=True):
        self._vals["hdr_strength"] = v

    def set_grayscale(self, v, silent=True):
        self._vals["grayscale"] = v


def _real_manual_result(base, vals):
    return pipeline.run_manual_adjustments(
        base,
        brightness=vals.get("brightness", 0.0),
        contrast=vals.get("contrast", 0.0),
        sharpen_strength=vals.get("sharpen_strength", 0.0),
        hdr_strength=vals.get("hdr_strength", 0.0),
        grayscale=vals.get("grayscale", False),
        shadow_highlight_strength=vals.get("shadow_highlight", 0.0),
        contrast_mode="linear",
    )


class _DisplayWindow:
    def __init__(self, generation=1, **control_vals):
        self._six_grid_generation = generation
        self._six_grid = _RecorderGrid()
        self._logger = _FakeLogger()
        self._settings = {}
        self._controls = _FakeControls(**control_vals)
        self._six_grid_recipe_tiles = {}

    def _manual_result(self, base, vals):
        return _real_manual_result(base, vals)


def test_bridge_shows_recipe_with_current_program_settings(qapp):
    """Тайл = рецепт плюс поточні повзунки програми; сам рецепт лишається кольоровим."""
    window = _DisplayWindow(grayscale=True, brightness=10.0)
    bridge = ses._SixGridBridge(window)
    bridge.on_variant(1, "sharpen", _color_img())
    assert _is_gray(window._six_grid.variants["sharpen"])
    assert not _is_gray(window._six_grid_recipe_tiles["sharpen"])


def test_display_toggle_grayscale_and_back_without_recompute(qapp):
    """Перемикання Ч/Б і назад — лише показ із збереженого рецепта; оригінал не чіпається."""
    window = _DisplayWindow()
    bridge = ses._SixGridBridge(window)
    bridge.on_variant(1, "contrast", _color_img())
    assert not _is_gray(window._six_grid.variants["contrast"])

    window._controls._vals["grayscale"] = True
    ses._queue_display_refresh(window, window._controls.values())
    assert _is_gray(window._six_grid.variants["contrast"])

    window._controls._vals["grayscale"] = False
    ses._queue_display_refresh(window, window._controls.values())
    assert not _is_gray(window._six_grid.variants["contrast"])
    assert np.array_equal(window._six_grid_recipe_tiles["contrast"], _color_img())
    assert window._six_grid.original is None


def test_tile_extras_override_live_sliders_on_display(qapp):
    """Extras тайтла перемагають живі повзунки лише на своєму тайтлі."""
    window = _DisplayWindow()   # живий Ч/Б вимкнено
    window._settings.update({"six_grid_sharpen_extras": "grayscale=1"})
    bridge = ses._SixGridBridge(window)
    bridge.on_variant(1, "sharpen", _color_img())
    bridge.on_variant(1, "contrast", _color_img())
    assert _is_gray(window._six_grid.variants["sharpen"])
    assert not _is_gray(window._six_grid.variants["contrast"])
    # чисті рецепти лишаються кольоровими
    assert not _is_gray(window._six_grid_recipe_tiles["sharpen"])


def test_click_tile_applies_extras_and_moves_panel(qapp):
    """Клік по тайтлу з extras: «Після» — рецепт саме з extras; панель стає набором тайтла."""
    window = _ManualWindow()
    window._settings.update({"six_grid_sharpen_extras": "grayscale=1;brightness=0.5"})
    window._orig = _color_img()
    ses.on_variant_selected(window, "sharpen")

    assert not _is_gray(window.base_committed)
    expected = _real_manual_result(window.base_committed, {"brightness": 0.5, "grayscale": True})
    assert np.array_equal(window._processed, expected)
    assert _is_gray(window._processed)
    assert window._controls._vals["grayscale"] is True
    assert window._controls._vals["brightness"] == pytest.approx(0.5)


def test_click_other_tile_ignores_foreign_extras(qapp):
    """Extras іншого варіанта на клік не впливають (живі повзунки — як раніше)."""
    window = _ManualWindow()
    window._settings.update({"six_grid_sharpen_extras": "grayscale=1"})
    window._orig = _color_img()
    ses.on_variant_selected(window, "contrast")

    assert not _is_gray(window._processed)
    assert window._controls._vals["grayscale"] is False


def test_each_tile_click_commits_matching_variant(qapp):
    """Мапінг тайл → варіант: клік по кожному квадрату комітить саме його результат."""
    orig = _img()
    expected = {ses.six_grid_ui.ORIGINAL_KEY: orig.copy()}
    for key in six_grid_recipes.VARIANT_KEYS:
        expected[key] = six_grid_recipes.build_variant(key, orig.copy(), {})

    for key, want in expected.items():
        window = _FakeWindowFull()
        ses.on_variant_selected(window, key)
        assert len(window.committed) == 1, key
        committed, status = window.committed[0]
        assert np.array_equal(committed, want), key
        label = "оригінал" if key == ses.six_grid_ui.ORIGINAL_KEY else key
        assert f"«{label}»" in status, key
        assert window._view_stack.index == 0, key


class _FakePreview:
    def __init__(self):
        self.after = None

    def set_after(self, image):
        self.after = image


class _ManualWindow(_FakeWindowFull):
    def __init__(self, **control_vals):
        super().__init__()
        self._controls = _FakeControls(**control_vals)
        self._preview = _FakePreview()
        self._processed = None
        self.base_committed = None

    def _manual_result(self, base, vals):
        return _real_manual_result(base, vals)

    def _commit_base_result(self, result, status=None, **kwargs):
        self.committed.append((result, status))
        self.base_committed = result


def test_click_variant_after_uses_same_program_settings(qapp):
    """Після кліку: _base — чистий рецепт, «Після» — рецепт із поточними повзунками (Ч/Б увімкнено)."""
    window = _ManualWindow(grayscale=True, brightness=15.0)
    window._orig = _color_img()
    ses.on_variant_selected(window, "sharpen")

    expected_base = six_grid_recipes.build_variant("sharpen", _color_img(), {})
    assert np.array_equal(window.base_committed, expected_base)
    assert not _is_gray(window.base_committed)
    expected_processed = _real_manual_result(
        expected_base, {"brightness": 15.0, "grayscale": True}
    )
    assert np.array_equal(window._processed, expected_processed)
    assert _is_gray(window._processed)
    assert np.array_equal(window._preview.after, ses.image_utils.make_preview(expected_processed))


def test_worker_classifies_on_full_image(qapp, monkeypatch):
    """Гібрид: тип документа для тайла визначається на повному розмірі, не на 480px."""
    seen = {}

    def _fake_classify(image, settings=None):
        seen["shape"] = image.shape
        return "photo"

    monkeypatch.setattr(six_grid_recipes, "classify_doc_type", _fake_classify)
    original = six_grid_recipes.build_variant
    settings_by_key = {}

    def _recording_build(key, image, settings=None):
        settings_by_key[key] = dict(settings or {})
        return original(key, image, settings)

    monkeypatch.setattr(six_grid_recipes, "build_variant", _recording_build)
    worker = ses.SixGridComputeWorker(
        _img(), {}, generation=3, full_image=np.zeros((400, 600, 3), dtype=np.uint8)
    )
    ready = []
    worker.variant_ready.connect(lambda gen, key, im: ready.append(key))
    worker.run()
    assert seen["shape"] == (400, 600, 3)
    assert settings_by_key["autofix"]["six_grid_forced_doc_type"] == "photo"
    assert ready == list(six_grid_recipes.VARIANT_KEYS)


def test_worker_classify_failure_falls_back(qapp, monkeypatch):
    """Падіння класифікації на повному розмірі не зупиняє рахунок тайлів."""
    def _broken(image, settings=None):
        raise RuntimeError("класифікація впала")

    monkeypatch.setattr(six_grid_recipes, "classify_doc_type", _broken)
    worker = ses.SixGridComputeWorker(
        _img(), {}, generation=1, full_image=np.zeros((400, 600, 3), dtype=np.uint8)
    )
    ready, errors = [], []
    worker.variant_ready.connect(lambda gen, key, im: ready.append(key))
    worker.variant_error.connect(lambda gen, key, msg: errors.append(key))
    worker.run()
    assert ready == list(six_grid_recipes.VARIANT_KEYS)
    assert errors == []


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
