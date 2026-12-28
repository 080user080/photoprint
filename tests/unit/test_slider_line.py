"""
Товсті лінійні слайдери: перерахунок x → значення, сигнали, клавіатура.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _make_slider(qapp, min_val, max_val, default, width=216):
    from gui.slider_line import SliderLine, WIDGET_HEIGHT

    slider = SliderLine(min_val, max_val, default)
    slider.resize(width, WIDGET_HEIGHT)
    slider.show()
    qapp.processEvents()
    return slider


def test_bipolar_x_to_value(qapp):
    # Трек: від x=8 до x=208 (ширина 216, поля по 8)
    slider = _make_slider(qapp, -1.0, 1.0, 0.0)
    assert slider._value_from_x(8) == pytest.approx(-1.0)
    assert slider._value_from_x(108) == pytest.approx(0.0)
    assert slider._value_from_x(208) == pytest.approx(1.0)
    assert slider._value_from_x(158) == pytest.approx(0.5)
    assert slider._value_from_x(58) == pytest.approx(-0.5)


def test_unipolar_x_to_value(qapp):
    slider = _make_slider(qapp, 0.0, 2.0, 0.0)
    assert slider._value_from_x(8) == pytest.approx(0.0)
    assert slider._value_from_x(108) == pytest.approx(1.0)
    assert slider._value_from_x(208) == pytest.approx(2.0)


def test_clamping_beyond_track(qapp):
    slider = _make_slider(qapp, -1.0, 1.0, 0.0)
    assert slider._value_from_x(-100) == pytest.approx(-1.0)
    assert slider._value_from_x(10000) == pytest.approx(1.0)

    slider.set_value(5.0)
    assert slider.value() == pytest.approx(1.0)
    slider.set_value(-5.0)
    assert slider.value() == pytest.approx(-1.0)


def test_set_value_silent_and_emit(qapp):
    slider = _make_slider(qapp, 0.0, 1.0, 0.4)
    seen = []
    slider.changed.connect(seen.append)

    slider.set_value(0.7, silent=True)
    assert seen == []
    assert slider.value() == pytest.approx(0.7)

    slider.set_value(0.9)
    assert seen == [pytest.approx(0.9)]

    # Те саме значення повторно — сигнал не емітиться
    slider.set_value(0.9)
    assert len(seen) == 1


def test_quantisation_rounding(qapp):
    slider = _make_slider(qapp, 0.0, 1.0, 0.0)
    slider.set_value(0.29, silent=True)
    assert slider.value() == pytest.approx(0.29)


def test_reset_returns_default(qapp):
    slider = _make_slider(qapp, 0.0, 1.0, 0.4)
    seen = []
    slider.changed.connect(seen.append)
    slider.set_value(0.9, silent=True)

    slider.reset()
    assert slider.value() == pytest.approx(0.4)
    assert seen == []


def test_mouse_press_move_release_signals(qapp):
    slider = _make_slider(qapp, -1.0, 1.0, 0.0)
    events = []
    slider.pressed.connect(lambda: events.append("pressed"))
    slider.released.connect(lambda: events.append("released"))
    slider.changed.connect(lambda v: events.append(f"changed:{v:.2f}"))

    center_y = slider.height() // 2
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(208, center_y))
    # pressed має прийти ДО зміни значення (undo-знімок бере стан до тяги)
    assert events[0] == "pressed"
    assert slider.value() == pytest.approx(1.0)

    QTest.mouseMove(slider, QPoint(108, center_y))
    assert slider.value() == pytest.approx(0.0)

    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=QPoint(108, center_y))
    assert events[-1] == "released"
    assert "changed:1.00" in events
    assert "changed:0.00" in events


def test_keyboard_navigation(qapp):
    slider = _make_slider(qapp, -1.0, 1.0, 0.0)
    slider.setFocus()
    qapp.processEvents()

    QTest.keyClick(slider, Qt.Key.Key_Right)
    assert slider.value() == pytest.approx(0.01)

    QTest.keyClick(slider, Qt.Key.Key_Left)
    QTest.keyClick(slider, Qt.Key.Key_Left)
    assert slider.value() == pytest.approx(-0.01)

    QTest.keyClick(slider, Qt.Key.Key_End)
    assert slider.value() == pytest.approx(1.0)

    QTest.keyClick(slider, Qt.Key.Key_Home)
    assert slider.value() == pytest.approx(-1.0)


def test_controls_panel_slider_drag_anywhere(qapp):
    from gui.controls import ControlsPanel

    panel = ControlsPanel()
    panel.resize(1200, 160)
    panel.show()
    qapp.processEvents()

    slider = panel._brightness._slider
    rect = slider._track_rect()
    x = int(rect.left() + 0.75 * rect.width())
    y = int(rect.center().y())
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(x, y))
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=QPoint(x, y))

    assert panel._brightness.value() == pytest.approx(0.5, abs=0.02)
    assert panel.values()["brightness"] == pytest.approx(0.5, abs=0.02)


def test_controls_panel_contrast_pressed_released(qapp):
    # Контраст раніше не підключав pressed/released — undo-знімок не спрацьовував
    from gui.controls import ControlsPanel

    panel = ControlsPanel()
    panel.resize(1200, 160)
    panel.show()
    qapp.processEvents()

    pressed, released = [], []
    panel.slider_pressed.connect(lambda: pressed.append(1))
    panel.slider_released.connect(lambda: released.append(1))

    slider = panel._contrast._slider
    pos = slider.rect().center()
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=pos)
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=pos)

    assert pressed == [1]
    assert released == [1]


def test_thicker_line_and_plain_cursor(qapp):
    from gui.slider_line import LINE_THICKNESS

    slider = _make_slider(qapp, -1.0, 1.0, 0.0)
    assert LINE_THICKNESS == pytest.approx(15.0)
    assert slider._track_rect().height() == pytest.approx(LINE_THICKNESS)
    # Курсор не змінюємо — лишається звичайна стрілка
    assert slider.cursor().shape() == Qt.CursorShape.ArrowCursor


def test_outline_shown_while_editing(qapp):
    from gui.slider_line import OUTLINE_COLOR

    slider = _make_slider(qapp, -1.0, 1.0, 0.0)
    # Попередні тести могли лишити фокус/наведення — прибираємо для чистого стану
    slider.clearFocus()
    slider._hovered = False
    slider.update()
    qapp.processEvents()
    assert slider._show_outline() is False

    outline = slider._outline_rect()
    x = int(outline.center().x())

    def _outline_drawn() -> bool:
        # Шукаємо темний піксель обводки біля верхньої межі прямокутника
        image = slider.grab().toImage()
        y0 = int(outline.top())
        for y in range(y0 - 2, y0 + 3):
            color = image.pixelColor(x, y)
            if color.red() < 60 and color.green() < 60 and color.blue() < 60 and color.alpha() > 200:
                return True
        return False

    assert _outline_drawn() is False

    # Фокус (редагування з клавіатури) — обводка з'являється
    slider.setFocus()
    qapp.processEvents()
    assert slider._show_outline() is True
    assert _outline_drawn() is True
    assert OUTLINE_COLOR.lightness() < 60
