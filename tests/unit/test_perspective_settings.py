"""
Тести налаштувань перспективи: авто-пошук при кадруванні вимкнений
за замовчуванням, кнопки перспективи ховаються окремим перемикачем.
Round-trip app_settings.load()/save(), сторінка вікна налаштувань
та видимість кнопок панелі інструментів.
"""

import os
import tempfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from config import app_settings
from gui.settings_perspective_page import (
    apply_perspective, build_perspective_page, collect_perspective,
)

_KEYS = {"auto_detect_perspective_enabled", "perspective_buttons_hidden"}


class _FakeWindow:
    pass


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _make_tmp_ini() -> str:
    fd, path = tempfile.mkstemp(suffix=".ini")
    os.close(fd)
    return path


def test_defaults_old_ini_auto_detect_off_buttons_shown():
    """Старий INI без нових ключів: авто-пошук вимкнено, кнопки видимі."""
    path = _make_tmp_ini()
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("[general]\ndefault_mode = auto\n")
        s = app_settings.load(path)
        assert s["auto_detect_perspective_enabled"] is False
        assert s["perspective_buttons_hidden"] is False
    finally:
        os.unlink(path)


def test_defaults_when_no_file():
    path = os.path.join(tempfile.mkdtemp(), "missing.ini")
    s = app_settings.load(path)
    assert s["auto_detect_perspective_enabled"] is False
    assert s["perspective_buttons_hidden"] is False


def test_roundtrip_both_switches_independently():
    """Два перемикачі не залежать один від одного при збереженні."""
    path = _make_tmp_ini()
    try:
        app_settings.save(
            {"auto_detect_perspective_enabled": True, "perspective_buttons_hidden": False}, path)
        loaded = app_settings.load(path)
        assert loaded["auto_detect_perspective_enabled"] is True
        assert loaded["perspective_buttons_hidden"] is False

        app_settings.save(
            {"auto_detect_perspective_enabled": False, "perspective_buttons_hidden": True}, path)
        loaded = app_settings.load(path)
        assert loaded["auto_detect_perspective_enabled"] is False
        assert loaded["perspective_buttons_hidden"] is True
    finally:
        os.unlink(path)


def test_page_apply_collect_roundtrip(qapp):
    window = _FakeWindow()
    _keep = build_perspective_page(window)  # box тримаємо: віджети живуть разом із ним
    apply_perspective(window, {})
    assert window._cb_auto_detect_perspective.isChecked() is False
    assert window._cb_perspective_buttons_hidden.isChecked() is False

    apply_perspective(window, {
        "auto_detect_perspective_enabled": True,
        "perspective_buttons_hidden": True,
    })
    assert window._cb_auto_detect_perspective.isChecked() is True
    assert window._cb_perspective_buttons_hidden.isChecked() is True
    assert collect_perspective(window) == {
        "auto_detect_perspective_enabled": True,
        "perspective_buttons_hidden": True,
    }


def test_settings_window_collects_perspective_keys(qapp):
    from gui.settings_window import SettingsWindow

    window = SettingsWindow()
    window._apply_settings({
        "auto_detect_perspective_enabled": True,
        "perspective_buttons_hidden": True,
    })
    collected = window._collect_settings()
    assert _KEYS <= set(collected)
    assert collected["auto_detect_perspective_enabled"] is True
    assert collected["perspective_buttons_hidden"] is True


def test_controls_perspective_buttons_visibility(qapp):
    from gui.controls import ControlsPanel

    panel = ControlsPanel()
    # isHidden, бо сама панель без показу не є видимою для isVisible()
    assert panel._btn_persp_auto.isHidden() is False
    assert panel._btn_persp_manual.isHidden() is False

    panel.set_perspective_buttons_visible(False)
    assert panel._btn_persp_auto.isHidden() is True
    assert panel._btn_persp_manual.isHidden() is True
    # Кнопка скидання перспективи окремим перемикачем не ховається
    assert panel.findChild(type(panel._btn_persp_auto), "btn_persp_reset") is not None

    panel.set_perspective_buttons_visible(True)
    assert panel._btn_persp_auto.isHidden() is False
    assert panel._btn_persp_manual.isHidden() is False


def test_controls_panel_starts_with_hidden_buttons(qapp):
    from gui.controls import ControlsPanel

    panel = ControlsPanel(hide_perspective_buttons=True)
    assert panel._btn_persp_auto.isHidden() is True
    assert panel._btn_persp_manual.isHidden() is True

