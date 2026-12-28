"""
Дублі файлів у панелі черги та сигнали повзунків/ЧБ панелі інструментів.

Файл, який уже відкрито, не додається повторно: черга повідомляє про спробу,
щоб головне вікно показало повідомлення користувачу.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def test_add_files_duplicate_signals_and_does_not_add(qapp, tmp_path):
    from gui.queue_view import QueueView

    queue = QueueView()
    seen = []
    queue.duplicate_file_attempted.connect(seen.append)
    path = str(tmp_path / "a.jpg")

    assert queue.add_files([path]) == []
    assert queue.add_files([path]) == [path]

    assert queue.count() == 1
    assert seen == [path]


def test_add_files_duplicate_normalized_variant(qapp, tmp_path):
    from gui.queue_view import QueueView

    queue = QueueView()
    seen = []
    queue.duplicate_file_attempted.connect(seen.append)
    path = str(tmp_path / "a.jpg")
    variant = str(tmp_path / "." / "a.jpg")

    queue.add_files([path, variant])

    assert queue.count() == 1
    assert seen == [variant]


def test_slider_pressed_released_signals(qapp):
    from gui.controls import ControlsPanel
    from PyQt6.QtCore import Qt, QPoint
    from PyQt6.QtTest import QTest

    panel = ControlsPanel()
    panel.resize(1200, 160)
    panel.show()
    qapp.processEvents()
    pressed, released = [], []
    panel.slider_pressed.connect(lambda: pressed.append(1))
    panel.slider_released.connect(lambda: released.append(1))

    slider = panel._brightness._slider
    pos = slider.rect().center()
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=pos)
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=pos)

    assert pressed == [1]
    assert released == [1]


def test_grayscale_toggle_signal_and_reset_silence(qapp):
    from gui.controls import ControlsPanel

    panel = ControlsPanel()
    toggled = []
    panel.grayscale_toggled.connect(toggled.append)

    panel._cb_bw.setChecked(True)
    assert toggled == [True]

    panel.reset_all()
    assert toggled == [True]
    assert panel._cb_bw.isChecked() is False


def test_settings_window_history_steps_roundtrip(qapp):
    from gui.settings_window import SettingsWindow

    window = SettingsWindow()
    window.load_from_file()
    assert window._collect_settings()["history_max_steps"] == 5

    window._spin_history_steps.setValue(9)
    assert window._collect_settings()["history_max_steps"] == 9
