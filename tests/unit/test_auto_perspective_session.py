"""
Тести сесійної логіки авто-перспективи (gui/auto_perspective_session.py).

Фокус:
1. maybe_start_detect — пропуски (немає бази, пошук триває, кеш) і запуск.
2. on_auto_button — ініціація сесії перед пошуком, негайний пошук.
3. on_contour_cancelled — прапорець скасування.
4. on_contour_clicked — порядок: рамка → кружечки → прев'ю → коміт → контур.
5. _on_detect_done — застарілі результати, скасування, статуси кнопкового
   та автоматичного шляхів.
6. _start_detection — підключення воркера та потоку.
"""

import os
import numpy as np
import pytest

# Встановлюємо offscreen-платформу ДО імпорту PyQt6
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint

from gui import auto_perspective_session as aps
from gui import crop_session


@pytest.fixture(scope="session")
def qapp():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


class _FakeSignal:
    def __init__(self):
        self.connected = []

    def connect(self, slot):
        self.connected.append(slot)

    def emit(self, *args):
        for slot in self.connected:
            slot(*args)


class _FakeThread:
    def __init__(self):
        self.started = _FakeSignal()
        self.finished = _FakeSignal()
        self.start_called = False
        self.quit_called = False
        self.running = True

    def start(self):
        self.start_called = True

    def isRunning(self):
        return self.running

    def quit(self):
        self.quit_called = True
        self.running = False

    def wait(self, ms):
        return True

    def deleteLater(self):
        pass


class _FakeWorker:
    def __init__(self, func):
        self.func = func
        self.finished = _FakeSignal()
        self.error = _FakeSignal()

    def moveToThread(self, thread):
        pass

    def run(self):
        return self.func()

    def deleteLater(self):
        pass


def _make_window(qapp):
    """Мінімальне вікно для сесійних функцій (зразок test_crop_default_rect).

    Динамічні атрибути модуля встановлені явно: фейкове вікно створено
    без __init__, і getattr із default на QObject без ініціалізації
    кидає RuntimeError (той самий випадок, що й у crop_session.active_source).
    """
    from gui.main_window import MainWindow
    w = MainWindow.__new__(MainWindow)
    w._base = np.zeros((50, 60, 3), dtype=np.uint8)
    w._orig = w._base.copy()
    w._current_path = None
    w._crop_detect_thread = None
    w._crop_detect_worker = None
    w._crop_detection_in_progress = False
    w._crop_detection_base_reference = None
    w._crop_detection_base_id = None
    w._crop_detection_started = 0.0
    w._crop_source = None
    w._auto_persp_generation = 0
    w._auto_persp_cancelled = False
    w._auto_persp_done_reference = None
    w._auto_persp_done_base_id = None
    w._auto_persp_contour_base = None
    w._settings = {"auto_detect_perspective_enabled": True}
    statuses = []
    w._set_status = lambda msg: statuses.append(msg)
    w._statuses = statuses
    button_updates = []
    w._update_buttons = lambda: button_updates.append(True)
    w._button_updates = button_updates
    return w


def _patch_detection(monkeypatch, w):
    """Подміняє QThread/CropDetectWorker фейками; повертає перших створених."""
    created = {}

    def fake_thread():
        created["thread"] = _FakeThread()
        return created["thread"]

    def fake_worker(func):
        created["worker"] = _FakeWorker(func)
        return created["worker"]

    monkeypatch.setattr(aps, "QThread", fake_thread)
    monkeypatch.setattr(aps, "CropDetectWorker", fake_worker)
    return created


# ---------------------------------------------------------------------------
# maybe_start_detect
# ---------------------------------------------------------------------------

class TestMaybeStartDetect:
    def test_no_base_noop(self, qapp, monkeypatch):
        w = _make_window(qapp)
        w._base = None
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.maybe_start_detect(w)
        assert started == []

    def test_skips_when_detection_in_progress(self, qapp, monkeypatch):
        w = _make_window(qapp)
        w._crop_detection_in_progress = True
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.maybe_start_detect(w)
        assert started == []

    def test_skips_cached_base(self, qapp, monkeypatch):
        w = _make_window(qapp)
        w._auto_persp_done_reference = w._base
        w._auto_persp_done_base_id = id(w._base)
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.maybe_start_detect(w)
        assert started == []

    def test_starts_for_new_base(self, qapp, monkeypatch):
        w = _make_window(qapp)
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.maybe_start_detect(w)
        assert started == [False]

    def test_skips_when_auto_detect_disabled(self, qapp, monkeypatch):
        w = _make_window(qapp)
        w._settings = {"auto_detect_perspective_enabled": False}
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.maybe_start_detect(w)
        assert started == []

    def test_skips_when_setting_absent(self, qapp, monkeypatch):
        # Старий словник налаштувань без ключа: авто-пошук вимкнено
        w = _make_window(qapp)
        w._settings = {}
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.maybe_start_detect(w)
        assert started == []


# ---------------------------------------------------------------------------
# on_auto_button
# ---------------------------------------------------------------------------

class TestAutoButton:
    def test_no_base_noop(self, qapp, monkeypatch):
        w = _make_window(qapp)
        w._base = None
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.on_auto_button(w)
        assert started == []

    def test_starts_session_then_detects(self, qapp, monkeypatch):
        from gui.preview import ImageLabel
        w = _make_window(qapp)
        label = ImageLabel()
        label.set_image(np.zeros((50, 60, 3), dtype=np.uint8))
        w._preview = type("P", (), {"_before": label})()
        requested = []
        w._on_crop_session_requested = lambda: requested.append(True)
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.on_auto_button(w)
        assert requested == [True]   # сесії ще немає — ініціюємо
        assert started == [True]     # пошук негайний

    def test_button_works_when_auto_detect_disabled(self, qapp, monkeypatch):
        # Вимкнений авто-пошук не блокує ручний запуск кнопкою
        from gui.preview import ImageLabel
        w = _make_window(qapp)
        w._settings = {"auto_detect_perspective_enabled": False}
        label = ImageLabel()
        label.set_image(np.zeros((50, 60, 3), dtype=np.uint8))
        w._preview = type("P", (), {"_before": label})()
        w._on_crop_session_requested = lambda: None
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.on_auto_button(w)
        assert started == [True]

    def test_active_session_skips_request(self, qapp, monkeypatch):
        from gui.preview import ImageLabel
        w = _make_window(qapp)
        label = ImageLabel()
        label.set_image(np.zeros((50, 60, 3), dtype=np.uint8))
        label.set_crop_rect([QPoint(0, 0), QPoint(59, 0), QPoint(59, 49), QPoint(0, 49)])
        label._crop_rect_requested_for_current_image = True  # сесія активна
        w._preview = type("P", (), {"_before": label})()
        requested = []
        w._on_crop_session_requested = lambda: requested.append(True)
        started = []
        monkeypatch.setattr(aps, "_start_detection",
                            lambda window, immediate: started.append(immediate))
        aps.on_auto_button(w)
        assert requested == []      # сесія вже активна
        assert started == [True]


# ---------------------------------------------------------------------------
# Скасування контуру
# ---------------------------------------------------------------------------

class TestContourCancelled:
    def test_sets_flag(self, qapp):
        w = _make_window(qapp)
        aps.on_contour_cancelled(w)
        assert w._auto_persp_cancelled is True


# ---------------------------------------------------------------------------
# on_contour_clicked
# ---------------------------------------------------------------------------

def _make_contour_window(qapp):
    w = _make_window(qapp)
    calls = []
    before = type("B", (), {
        "set_perspective_points_detached": lambda self, pts: calls.append(("detached", pts)),
        "clear_auto_contour": lambda self: calls.append(("clear", None)),
    })()
    w._preview = type("P", (), {"_before": before})()
    w._calls = calls
    return w


class TestContourClicked:
    def test_no_source_status_hint(self, qapp, monkeypatch):
        w = _make_contour_window(qapp)
        monkeypatch.setattr(crop_session, "active_source", lambda window: None)
        aps.on_contour_clicked(w, [QPoint(1, 1)] * 4)
        assert w._statuses == ["Вийдіть курсором за межі зображення для застосування"]
        assert w._calls == []

    def test_wrong_point_count_status_hint(self, qapp, monkeypatch):
        w = _make_contour_window(qapp)
        monkeypatch.setattr(crop_session, "active_source",
                            lambda window: w._base)
        aps.on_contour_clicked(w, [QPoint(1, 1)] * 3)
        assert len(w._statuses) == 1
        assert w._calls == []

    def test_stale_base_after_contour_shown_rejected(self, qapp, monkeypatch):
        # _base змінився після показу контуру (коміт/undo) — застосування
        # застарілої геометрії заборонене
        w = _make_contour_window(qapp)
        w._auto_persp_contour_base = w._base
        w._base = np.ones((50, 60, 3), dtype=np.uint8)  # новий об'єкт
        monkeypatch.setattr(crop_session, "active_source", lambda window: window._base)
        aps.on_contour_clicked(w, [QPoint(5, 5), QPoint(30, 5), QPoint(30, 25), QPoint(5, 25)])
        assert w._statuses == ["Зображення змінилося — натисніть «Авто-перспектива»"]
        assert w._calls == [("clear", None)]

    def test_applies_frame_circles_preview_commit(self, qapp, monkeypatch):
        w = _make_contour_window(qapp)
        w._auto_persp_contour_base = w._base  # контур показаний для поточної бази
        monkeypatch.setattr(crop_session, "active_source", lambda window: window._base)
        corners = np.array([[10, 10], [50, 10], [50, 40], [10, 40]], dtype=np.float32)
        monkeypatch.setattr(crop_session, "_points_to_source_corners",
                            lambda window, source, points: corners)
        order = []
        monkeypatch.setattr(crop_session, "_set_frame",
                            lambda window, source, bbox, allow_outside=False:
                            order.append(("frame", allow_outside, bbox)))
        monkeypatch.setattr(crop_session, "on_preview_changed",
                            lambda window, points: order.append(("preview", None)))
        monkeypatch.setattr(crop_session, "on_session_committed",
                            lambda window: order.append(("commit", None)))
        monkeypatch.setattr(aps, "_corners_to_before_pts",
                            lambda window, source, c: [QPoint(0, 0)] * 4)
        pts = [QPoint(5, 5), QPoint(30, 5), QPoint(30, 25), QPoint(5, 25)]
        aps.on_contour_clicked(w, pts)

        # Порядок: рамка (першою, з allow_outside) → кружечки → прев'ю → коміт
        assert order[0][0] == "frame" and order[0][1] is True
        np.testing.assert_allclose(order[0][2], [[10, 10], [50, 10], [50, 40], [10, 40]])
        assert order[1] == ("preview", None)
        assert order[2] == ("commit", None)
        # Кружечки виставлені між рамкою і прев'ю
        detached_call = next(c for c in w._calls if c[0] == "detached")
        assert w._calls.index(detached_call) < w._calls.index(("clear", None))
        assert w._calls[-1] == ("clear", None)


# ---------------------------------------------------------------------------
# _on_detect_done
# ---------------------------------------------------------------------------

class TestDetectDone:
    def _prepare(self, qapp, monkeypatch, immediate, corners):
        w = _make_window(qapp)
        contour = []
        before = type("B", (), {
            "set_auto_contour": lambda self, pts: contour.append(pts),
        })()
        w._preview = type("P", (), {"_before": before})()
        w._contour = contour
        monkeypatch.setattr(aps, "_corners_to_before_pts",
                            lambda window, source, c: [QPoint(1, 2)] * 4)
        base_ref = w._base
        base_id = id(base_ref)
        w._auto_persp_generation = 1
        args = (w, 1, base_ref, base_id, immediate, corners)
        return w, args

    def test_stale_generation_ignored(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        w._auto_persp_generation = 2
        aps._on_detect_done(*args)
        assert w._contour == []
        assert w._statuses == []

    def test_changed_base_ignored_but_cache_set(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        w._base = np.ones((50, 60, 3), dtype=np.uint8)  # новий об'єкт
        corners = np.array([[1, 1], [2, 1], [2, 2], [1, 2]], dtype=np.float32)
        args = (w, 1, args[2], args[3], True, corners)
        aps._on_detect_done(*args)
        assert w._contour == []
        assert w._auto_persp_done_base_id == args[3]

    def test_cancelled_ignored(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        w._auto_persp_cancelled = True
        corners = np.array([[1, 1], [2, 1], [2, 2], [1, 2]], dtype=np.float32)
        args = (w, 1, args[2], args[3], True, corners)
        aps._on_detect_done(*args)
        assert w._contour == []
        assert w._statuses == []

    def test_button_not_found_sets_status(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        aps._on_detect_done(*args)
        assert w._statuses == ["Документ не знайдено — кадруйте вручну"]
        assert w._contour == []

    def test_auto_not_found_silent(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, False, None)
        aps._on_detect_done(*args)
        assert w._statuses == []
        assert w._contour == []

    def test_found_sets_contour_and_button_status(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        corners = np.array([[1, 1], [2, 1], [2, 2], [1, 2]], dtype=np.float32)
        args = (w, 1, args[2], args[3], True, corners)
        aps._on_detect_done(*args)
        assert len(w._contour) == 1
        assert w._statuses == ["Документ знайдено — клікніть усередині контуру"]

    def test_found_auto_silent(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, False, None)
        corners = np.array([[1, 1], [2, 1], [2, 2], [1, 2]], dtype=np.float32)
        args = (w, 1, args[2], args[3], False, corners)
        aps._on_detect_done(*args)
        assert len(w._contour) == 1
        assert w._statuses == []

    def test_in_progress_cleared(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        w._crop_detection_in_progress = True
        aps._on_detect_done(*args)
        assert w._crop_detection_in_progress is False

    def test_done_stops_thread_and_updates_buttons(self, qapp, monkeypatch):
        # Регресія: потік пошуку мусить зупинитись і бути прибраним —
        # інакше вікно вважає себе зайнятим і блокує кнопки
        w, args = self._prepare(qapp, monkeypatch, True, None)
        thread = _FakeThread()
        worker = _FakeWorker(lambda: None)
        w._crop_detect_thread = thread
        w._crop_detect_worker = worker
        aps._on_detect_done(*args)
        assert thread.quit_called is True
        assert w._crop_detect_thread is None
        assert w._crop_detect_worker is None
        assert w._button_updates == [True]

    def test_stale_generation_does_not_stop_new_thread(self, qapp, monkeypatch):
        w, args = self._prepare(qapp, monkeypatch, True, None)
        w._auto_persp_generation = 2
        thread = _FakeThread()
        w._crop_detect_thread = thread
        aps._on_detect_done(*args)
        assert thread.quit_called is False
        assert w._crop_detect_thread is thread
        assert w._button_updates == []


# ---------------------------------------------------------------------------
# _start_detection / _on_detect_error
# ---------------------------------------------------------------------------

class TestStartDetection:
    def test_wires_worker_and_thread(self, qapp, monkeypatch):
        w = _make_window(qapp)
        created = _patch_detection(monkeypatch, w)
        aps._start_detection(w, immediate=True)
        assert created["thread"].start_called is True
        assert w._crop_detect_thread is created["thread"]
        assert w._crop_detect_worker is created["worker"]
        assert w._crop_detection_in_progress is True
        assert w._crop_detection_base_reference is w._base
        assert w._auto_persp_generation == 1
        assert w._auto_persp_cancelled is False
        # Воркер підключено до потоку та сигналів
        assert len(created["worker"].finished.connected) == 1
        assert len(created["worker"].error.connected) == 1

    def test_worker_finds_corners_on_snapshot(self, qapp, monkeypatch):
        w = _make_window(qapp)
        created = _patch_detection(monkeypatch, w)
        calls = []

        def fake_find(image, filename=None):
            calls.append((image, filename))
            return None

        monkeypatch.setattr(aps.auto_perspective, "find_perspective_corners", fake_find)
        aps._start_detection(w, immediate=False)
        created["worker"].run()
        assert len(calls) == 1
        image, filename = calls[0]
        assert image is not w._base      # знімок, не оригінал бази
        np.testing.assert_array_equal(image, w._base)

    def test_previous_thread_cleaned_before_start(self, qapp, monkeypatch):
        w = _make_window(qapp)
        cleaned = []
        monkeypatch.setattr(crop_session, "cleanup_detect_thread",
                            lambda window: cleaned.append(True))
        created = _patch_detection(monkeypatch, w)
        aps._start_detection(w, immediate=True)
        assert cleaned == [True]

    def test_error_logs_and_clears(self, qapp):
        w = _make_window(qapp)
        warnings = []

        def _warn(msg, *args):
            warnings.append(msg % args if args else msg)

        w._logger = type("L", (), {"warning": lambda self, msg, *a: _warn(msg, *a)})()
        w._crop_detection_in_progress = True
        w._auto_persp_generation = 1
        aps._on_detect_error(w, 1, "boom")
        assert w._crop_detection_in_progress is False
        assert len(warnings) == 1
        assert "boom" in warnings[0]

    def test_error_stops_thread_and_updates_buttons(self, qapp):
        w = _make_window(qapp)
        warnings = []
        w._logger = type("L", (), {"warning": lambda self, msg, *a: warnings.append(msg)})()
        thread = _FakeThread()
        w._crop_detect_thread = thread
        w._auto_persp_generation = 1
        aps._on_detect_error(w, 1, "boom")
        assert thread.quit_called is True
        assert w._crop_detect_thread is None
        assert w._button_updates == [True]

    def test_error_stale_generation_ignored(self, qapp):
        w = _make_window(qapp)
        w._auto_persp_generation = 5
        w._crop_detection_in_progress = True
        aps._on_detect_error(w, 1, "boom")
        assert w._crop_detection_in_progress is True
