"""
Тести для Undo/Redo історії (TODO1.1) та журналювання автоперспективи (TODO1.4).

Фокус:
1. _push_undo_snapshot — зберігає _base + _per_file + autofix_applied.
2. _do_undo/_do_redo — коректне перемикання між стеками, налаштований ліміт (типово 5).
3. _commit_pending_perspective — коміт лише якщо був реальний drag.
4. auto_detect_corners — журналює ім'я файлу при невдачі.
"""

import numpy as np

from processing.perspective import auto_detect_corners, LOW_SCORE_WARNING_THRESHOLD


# ---------------------------------------------------------------------------
# Допоміжне: створення MainWindow без GUI
# ---------------------------------------------------------------------------

def _make_window():
    """Створює MainWindow без QApplication (тільки для чистих методів)."""
    from gui.main_window import MainWindow
    return MainWindow.__new__(MainWindow)


def _make_state(base, per_file=None, autofix=None):
    return {
        "base": base.copy(),
        "per_file": dict(per_file or {}),
        "autofix_applied": autofix,
    }


# ---------------------------------------------------------------------------
# _push_undo_snapshot
# ---------------------------------------------------------------------------

class TestPushUndoSnapshot:
    def test_snapshot_contains_base_per_file_autofix(self):
        w = _make_window()
        w._current_path = "/tmp/a.jpg"
        w._base = np.zeros((10, 10, 3), dtype=np.uint8)
        w._processed = np.full((10, 10, 3), 9, dtype=np.uint8)
        w._per_file = {"/tmp/a.jpg": {"brightness": 0.5}}
        w._preview = type("P", (), {"get_autofix_applied": lambda self: "auto_fix"})()
        w._undo_history = {}
        w._redo_history = {}

        w._push_undo_snapshot()

        snap = w._undo_history["/tmp/a.jpg"][0]
        assert snap["base"].shape == (10, 10, 3)
        assert snap["processed"][0, 0, 0] == 9
        assert snap["per_file"] == {"brightness": 0.5}
        assert snap["autofix_applied"] == "auto_fix"

    def test_snapshot_clears_redo(self):
        w = _make_window()
        w._current_path = "/tmp/a.jpg"
        w._base = np.zeros((10, 10, 3), dtype=np.uint8)
        w._per_file = {}
        w._preview = type("P", (), {"get_autofix_applied": lambda self: None})()
        w._undo_history = {}
        w._redo_history = {"/tmp/a.jpg": [{"base": np.zeros((1,1,3), dtype=np.uint8)}]}

        w._push_undo_snapshot()

        assert "/tmp/a.jpg" not in w._redo_history

    def test_snapshot_limited_to_default_5(self):
        w = _make_window()
        w._current_path = "/tmp/a.jpg"
        w._per_file = {}
        w._preview = type("P", (), {"get_autofix_applied": lambda self: None})()
        w._undo_history = {}
        w._redo_history = {}

        for i in range(7):
            w._base = np.full((10, 10, 3), i, dtype=np.uint8)
            w._push_undo_snapshot()

        assert len(w._undo_history["/tmp/a.jpg"]) == 5
        # Останній збережений — значення 6 (останній виклик)
        assert w._undo_history["/tmp/a.jpg"][-1]["base"][0,0,0] == 6

    def test_snapshot_respects_settings_limit(self):
        w = _make_window()
        w._current_path = "/tmp/a.jpg"
        w._per_file = {}
        w._settings = {"history_max_steps": 3}
        w._preview = type("P", (), {"get_autofix_applied": lambda self: None})()
        w._undo_history = {}
        w._redo_history = {}

        for i in range(5):
            w._base = np.full((10, 10, 3), i, dtype=np.uint8)
            w._push_undo_snapshot()

        assert len(w._undo_history["/tmp/a.jpg"]) == 3


# ---------------------------------------------------------------------------
# _do_undo / _do_redo
# ---------------------------------------------------------------------------

class TestUndoRedo:
    def _setup(self):
        w = _make_window()
        w._current_path = "/tmp/a.jpg"
        w._base = np.full((10, 10, 3), 5, dtype=np.uint8)
        w._per_file = {}
        _panel = type("Panel", (), {
            "setMinimumSize": lambda self, *a: None,
            "setMaximumSize": lambda self, *a: None,
            "setSizePolicy": lambda self, *a: None,
            "setFixedSize": lambda self, *a: None,
        })()
        w._preview = type("P", (), {
            "_before": _panel,
            "_after": _panel,
            "get_autofix_applied": lambda self: None,
            "set_autofix_applied": lambda self, m: None,
            "set_before": lambda self, img: None,
            "set_after": lambda self, img: None,
            "disable_perspective_edit": lambda self: None,
        })()
        w._undo_history = {}
        w._redo_history = {}
        w._processed = None
        w._base_for_perspective = None
        w._perspective_corners = None
        w._perspective_cached_result = None
        w._pending_deskew_result = None
        w._orig = None
        w._has_running_threads = lambda: False
        w._restore_file_settings = lambda path: None
        w._unfreeze_preview_panels = lambda: None
        w._update_buttons = lambda: None
        w._set_status = lambda text, timeout_ms=0: None
        return w

    def test_undo_restores_previous_state(self):
        w = self._setup()
        # Стан 1
        w._base = np.full((10, 10, 3), 1, dtype=np.uint8)
        w._push_undo_snapshot()
        # Стан 2
        w._base = np.full((10, 10, 3), 2, dtype=np.uint8)
        w._push_undo_snapshot()
        # Стан 3 (поточний)
        w._base = np.full((10, 10, 3), 3, dtype=np.uint8)

        # undo → стан 2 (останній снимок)
        w._do_undo()
        assert w._base[0,0,0] == 2

        # undo → стан 1
        w._do_undo()
        assert w._base[0,0,0] == 1

        # redo → стан 2
        w._do_redo()
        assert w._base[0,0,0] == 2

    def test_undo_clears_redo_on_new_action(self):
        w = self._setup()
        w._base = np.full((10, 10, 3), 1, dtype=np.uint8)
        w._push_undo_snapshot()
        w._base = np.full((10, 10, 3), 2, dtype=np.uint8)
        w._push_undo_snapshot()

        w._do_undo()  # redo-стек заповнюється
        assert "/tmp/a.jpg" in w._redo_history

        # Нова дія
        w._base = np.full((10, 10, 3), 3, dtype=np.uint8)
        w._push_undo_snapshot()
        assert "/tmp/a.jpg" not in w._redo_history

    def test_undo_noop_when_empty(self):
        w = self._setup()
        w._do_undo()  # не падає
        assert w._base[0,0,0] == 5

    def test_redo_restores_autofix_indicator(self):
        w = self._setup()
        applied = []
        w._preview.get_autofix_applied = lambda: "auto_fix"
        w._preview.set_autofix_applied = lambda value: applied.append(value)

        w._base = np.full((10, 10, 3), 1, dtype=np.uint8)
        w._push_undo_snapshot()
        w._base = np.full((10, 10, 3), 2, dtype=np.uint8)

        w._do_undo()
        w._do_redo()

        assert applied[-1] == "auto_fix"

    def test_undo_keeps_before_panel_as_original(self):
        """
        Панель «ДО» під час undo/redo має лишатись ОРИГІНАЛОМ файлу,
        а не відкатаним проміжним станом.

        Регресія: завантаження → авто-Auto Fix (крок 1) → дія зі слайдера
        (крок 2) → один «Назад» → «ДО» показував оброблене зображення.
        """
        w = self._setup()
        w._orig = np.full((10, 10, 3), 1, dtype=np.uint8)
        before_calls = []
        w._preview.set_before = lambda img: before_calls.append(int(img[0, 0, 0]))

        # стан «2» потрапляє в undo, поточний — «3»
        w._base = np.full((10, 10, 3), 2, dtype=np.uint8)
        w._push_undo_snapshot()
        w._base = np.full((10, 10, 3), 3, dtype=np.uint8)

        w._do_undo()

        assert w._base[0, 0, 0] == 2      # стан відкатано
        assert before_calls[-1] == 1      # «ДО» = оригінал, а не відкатаний стан (2)

    def test_undo_restores_processed_after(self):
        """«ПІСЛЯ» відкату = точне історичне processed зі знімка, не _base."""
        w = self._setup()
        after_calls = []
        w._preview.set_after = lambda img: after_calls.append(int(img[0, 0, 0]))

        w._processed = np.full((10, 10, 3), 8, dtype=np.uint8)
        w._push_undo_snapshot()  # base=5, processed=8
        w._base = np.full((10, 10, 3), 3, dtype=np.uint8)
        w._processed = np.full((10, 10, 3), 4, dtype=np.uint8)

        w._do_undo()

        assert w._base[0, 0, 0] == 5
        assert w._processed[0, 0, 0] == 8
        assert after_calls[-1] == 8


# ---------------------------------------------------------------------------
# Крок історії від повзунка: лише відпускання зі зміною
# ---------------------------------------------------------------------------

class TestSliderHistoryStep:
    def _setup(self):
        w = _make_window()
        w._current_path = "/tmp/a.jpg"
        w._base = np.full((10, 10, 3), 5, dtype=np.uint8)
        w._processed = np.full((10, 10, 3), 6, dtype=np.uint8)
        w._per_file = {"/tmp/a.jpg": {"brightness": 0.1}}
        w._preview = type("P", (), {"get_autofix_applied": lambda self: "auto_fix"})()
        w._controls = type("C", (), {"values": lambda self: dict(self._vals)})()
        w._controls._vals = {"brightness": 0.1}
        w._undo_history = {}
        w._redo_history = {"/tmp/a.jpg": [{"base": np.zeros((1, 1, 3), dtype=np.uint8)}]}
        w._slider_drag_snapshot = None
        return w

    def test_release_with_change_pushes_pre_drag_state(self):
        w = self._setup()
        w._on_slider_pressed()
        w._controls._vals = {"brightness": 0.5}
        w._on_slider_released()

        assert len(w._undo_history["/tmp/a.jpg"]) == 1
        snap = w._undo_history["/tmp/a.jpg"][0]
        assert snap["per_file"] == {"brightness": 0.1}
        assert snap["processed"][0, 0, 0] == 6
        assert snap["autofix_applied"] == "auto_fix"
        assert "/tmp/a.jpg" not in w._redo_history
        assert w._slider_drag_snapshot is None

    def test_release_without_change_pushes_nothing(self):
        w = self._setup()
        w._on_slider_pressed()
        w._on_slider_released()
        assert w._undo_history == {}

    def test_grayscale_toggle_pushes_pre_toggle_state(self):
        w = self._setup()
        w._controls._vals = {"brightness": 0.5, "grayscale": True}
        w._on_grayscale_toggled(True)
        assert len(w._undo_history["/tmp/a.jpg"]) == 1
        assert w._undo_history["/tmp/a.jpg"][0]["per_file"] == {"brightness": 0.1}

    def test_release_after_file_switch_is_ignored(self):
        w = self._setup()
        w._on_slider_pressed()
        w._current_path = "/tmp/b.jpg"
        w._controls._vals = {"brightness": 0.9}
        w._on_slider_released()
        assert w._undo_history == {}
        assert w._slider_drag_snapshot is None


# ---------------------------------------------------------------------------
# Активація файлу: «ДО»/«ПІСЛЯ» належать обраному файлу
# ---------------------------------------------------------------------------

class TestActivateFile:
    def _setup(self):
        w = _make_window()
        w._per_file = {}
        w._per_file_state = {}
        w._settings = {}
        w._base = None
        w._orig = None
        w._crop_source = None
        w._base_for_perspective = None
        w._perspective_corners = None
        w._processed = None
        w._current_path = None
        calls = {"before": [], "after": [], "autofix": []}
        w._preview = type("P", (), {
            "set_before": lambda self, img: calls["before"].append(int(img[0, 0, 0])),
            "set_after": lambda self, img: calls["after"].append(int(img[0, 0, 0])),
            "set_autofix_applied": lambda self, v: calls["autofix"].append(v),
        })()
        w._invalidate_crop_default_cache = lambda: None
        w._restore_file_settings = lambda path: None
        w._update_buttons = lambda: None
        return w, calls

    def test_first_visit_after_equals_original(self):
        w, calls = self._setup()
        img = np.full((10, 10, 3), 7, dtype=np.uint8)
        w._activate_file("/tmp/a.jpg", img, run_autofix_on_first=False)
        assert w._current_path == "/tmp/a.jpg"
        assert calls["before"][-1] == 7
        assert calls["after"][-1] == 7
        assert w._processed[0, 0, 0] == 7

    def test_saved_state_restored_on_return(self):
        w, calls = self._setup()
        w._per_file_state["/tmp/a.jpg"] = {
            "base": np.full((10, 10, 3), 3, dtype=np.uint8),
            "processed": np.full((10, 10, 3), 4, dtype=np.uint8),
            "autofix_applied": "auto_fix",
        }
        img = np.full((10, 10, 3), 7, dtype=np.uint8)
        w._activate_file("/tmp/a.jpg", img, run_autofix_on_first=False)
        assert calls["before"][-1] == 7
        assert calls["after"][-1] == 4
        assert w._base[0, 0, 0] == 3
        assert w._processed[0, 0, 0] == 4
        assert calls["autofix"] == ["auto_fix"]

    def test_saved_sliders_without_base_refresh_after(self):
        w, calls = self._setup()
        w._per_file["/tmp/a.jpg"] = {"brightness": 0.3}
        refreshed = []
        def _refresh():
            refreshed.append(True)
            w._processed = np.full((10, 10, 3), 9, dtype=np.uint8)
            calls["after"].append(9)
        w._refresh_after_from_current_settings = _refresh
        img = np.full((10, 10, 3), 7, dtype=np.uint8)
        w._activate_file("/tmp/a.jpg", img, run_autofix_on_first=False)
        assert refreshed == [True]
        assert calls["after"][-1] == 9


# ---------------------------------------------------------------------------
# _commit_pending_perspective
# ---------------------------------------------------------------------------

class TestCommitPendingPerspective:
    def _setup(self, drag_applied):
        w = _make_window()
        w._base = np.zeros((10, 10, 3), dtype=np.uint8)
        w._base_for_perspective = np.zeros((10, 10, 3), dtype=np.uint8)
        w._perspective_corners = np.array([[0,0],[9,0],[9,9],[0,9]], dtype=np.float32)
        w._perspective_cached_result = None
        w._persp_drag_applied = drag_applied
        _panel = type("Panel", (), {
            "setMinimumSize": lambda self, *a: None,
            "setMaximumSize": lambda self, *a: None,
            "setSizePolicy": lambda self, *a: None,
            "setFixedSize": lambda self, *a: None,
        })()
        w._preview = type("P", (), {
            "_before": _panel,
            "_after": _panel,
            "disable_perspective_edit": lambda self: None,
        })()
        w._unfreeze_preview_panels = lambda: None
        w._push_undo_snapshot = lambda: None
        return w

    def test_commit_only_when_drag_applied(self):
        w = self._setup(drag_applied=True)
        w._commit_pending_perspective()
        # _base_for_perspective скинуто, _perspective_corners скинуто
        assert w._base_for_perspective is None
        assert w._perspective_corners is None

    def test_no_commit_without_drag(self):
        w = self._setup(drag_applied=False)
        w._commit_pending_perspective()
        # _base_for_perspective скинуто, але _base не змінювався
        assert w._base_for_perspective is None
        assert w._perspective_corners is None


# ---------------------------------------------------------------------------
# Журналювання автоперспективи (TODO1.4)
# ---------------------------------------------------------------------------

class TestAutoDetectLogging:
    def test_logs_filename_when_no_corners(self, caplog):
        import logging
        img = np.zeros((100, 100, 3), dtype=np.uint8)  # порожнє — кутів не знайде
        with caplog.at_level(logging.WARNING, logger="processing.perspective"):
            result = auto_detect_corners(img, filename="test_file.jpg")
        assert result is None
        # Перевіряємо, що в логу є ім'я файлу
        assert any("test_file.jpg" in r.message for r in caplog.records)

    def test_low_score_threshold_defined(self):
        assert LOW_SCORE_WARNING_THRESHOLD > 0.0
        assert LOW_SCORE_WARNING_THRESHOLD < 1.0
