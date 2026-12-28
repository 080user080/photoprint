"""
Тести сторінки налаштувань «шість квадратів»: віджети на вікні,
apply/collect із типовими значеннями, Wiring у SettingsWindow та
round-trip через settings.ini.
"""

import os
import tempfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from config import app_settings
from gui.settings_constants import SECTIONS
from gui.settings_six_grid_page import (
    _FIELDS, _GROUPS, apply_six_grid, build_six_grid_page, collect_six_grid,
)

_FIELD_KEYS = {field[0] for field in _FIELDS}
_SIX_GRID_KEYS = _FIELD_KEYS | {"six_grid_enabled"}


class _FakeWindow:
    pass


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def test_build_creates_widgets_on_window(qapp):
    window = _FakeWindow()
    box = build_six_grid_page(window)   # box тримаємо: віджети живуть доти, доки живий box
    assert box is not None
    assert window._cb_six_grid_enabled is not None
    assert set(window._six_grid_spins) == _FIELD_KEYS


def test_groups_cover_all_fields_without_overlap(qapp):
    """Групи по квадратах 1–6: кожен ключ рівно в одній групі, квадрат 1 без полів."""
    assert [title.split(" ")[1] for title, _keys in _GROUPS] == ["1", "2", "3", "4", "5", "6"]
    grouped = [key for _title, keys in _GROUPS for key in keys]
    assert set(grouped) == _FIELD_KEYS
    assert len(grouped) == len(set(grouped))
    assert _GROUPS[0][1] == ()


def test_apply_defaults_when_keys_missing(qapp):
    window = _FakeWindow()
    _keep = build_six_grid_page(window)
    apply_six_grid(window, {})
    assert window._cb_six_grid_enabled.isChecked() is False
    for key, _label, _tip, _mn, _mx, _step, _dec, default in _FIELDS:
        assert window._six_grid_spins[key].value() == pytest.approx(default), key


def test_roundtrip_custom_values(qapp):
    window = _FakeWindow()
    _keep = build_six_grid_page(window)
    values = {
        "six_grid_enabled": True,
        "six_grid_sharpen_strength": 0.75,
        "six_grid_blur_highlight_strength": 1.2,
        "six_grid_autofix_contrast": 0.3,
        "six_grid_contrast_sharpen_low": 4.0,
        "six_grid_autofix_sharpen_strength": 0.55,
    }
    apply_six_grid(window, values)
    collected = collect_six_grid(window)
    assert collected["six_grid_enabled"] is True
    assert collected["six_grid_sharpen_strength"] == pytest.approx(0.75)
    assert collected["six_grid_blur_highlight_strength"] == pytest.approx(1.2)
    assert collected["six_grid_autofix_contrast"] == pytest.approx(0.3)
    assert collected["six_grid_contrast_sharpen_low"] == pytest.approx(4.0)
    assert collected["six_grid_autofix_sharpen_strength"] == pytest.approx(0.55)
    # Решта ключів притомна
    assert _SIX_GRID_KEYS <= set(collected)


def test_settings_window_has_page_and_keys(qapp):
    from gui.settings_window import SettingsWindow

    window = SettingsWindow()
    assert window._stack.count() == len(SECTIONS)
    collected = window._collect_settings()
    assert _SIX_GRID_KEYS <= set(collected)


def test_settings_window_apply_then_collect(qapp):
    from gui.settings_window import SettingsWindow

    window = SettingsWindow()
    window._apply_settings({
        "six_grid_enabled": True,
        "six_grid_sharpen_strength": 0.66,
    })
    assert window._cb_six_grid_enabled.isChecked() is True
    assert window._six_grid_spins["six_grid_sharpen_strength"].value() == pytest.approx(0.66)
    assert window._collect_settings()["six_grid_sharpen_strength"] == pytest.approx(0.66)


def test_extras_widgets_for_five_variants(qapp):
    """Кожен квадрат 2–6 має набір extras: 6 обробок, у Ч/Б спіну немає."""
    window = _FakeWindow()
    _keep = build_six_grid_page(window)
    assert set(window._six_grid_extra_widgets) == {
        "contrast", "sharpen", "blur", "contrast_sharpen", "autofix",
    }
    for widgets in window._six_grid_extra_widgets.values():
        assert set(widgets) == {
            "shadow_highlight", "brightness", "contrast",
            "sharpen_strength", "hdr_strength", "grayscale",
        }
        assert widgets["grayscale"][1] is None
        assert widgets["brightness"][1] is not None


def test_extras_apply_collect_roundtrip(qapp):
    window = _FakeWindow()
    _keep = build_six_grid_page(window)
    apply_six_grid(window, {
        "six_grid_sharpen_extras": "brightness=0.3;grayscale=1",
        "six_grid_blur_extras": "hdr_strength=0.5",
    })
    sharpen_widgets = window._six_grid_extra_widgets["sharpen"]
    assert sharpen_widgets["brightness"][0].isChecked() is True
    assert sharpen_widgets["brightness"][1].value() == pytest.approx(0.3)
    assert sharpen_widgets["grayscale"][0].isChecked() is True
    assert sharpen_widgets["contrast"][0].isChecked() is False

    collected = collect_six_grid(window)
    assert collected["six_grid_sharpen_extras"] == "brightness=0.3;grayscale=1"
    assert collected["six_grid_blur_extras"] == "hdr_strength=0.5"
    # Решта варіантів без extras — порожні рядки
    assert collected["six_grid_contrast_extras"] == ""


def test_extras_user_toggles_collected(qapp):
    """Прапорці, виставлені користувачем, потрапляють у collect."""
    window = _FakeWindow()
    _keep = build_six_grid_page(window)
    apply_six_grid(window, {})
    widgets = window._six_grid_extra_widgets["autofix"]
    widgets["contrast"][0].setChecked(True)
    widgets["contrast"][1].setValue(-0.2)
    assert collect_six_grid(window)["six_grid_autofix_extras"] == "contrast=-0.2"


def test_roundtrip_via_ini(qapp):
    fd, path = tempfile.mkstemp(suffix=".ini")
    os.close(fd)
    try:
        values = {
            "six_grid_enabled": True,
            "six_grid_blur_sharpen_strength": 0.85,
            "six_grid_contrast_low": 3.0,
        }
        app_settings.save(values, path)
        loaded = app_settings.load(path)

        from gui.settings_window import SettingsWindow

        window = SettingsWindow()
        window._apply_settings(loaded)
        collected = window._collect_settings()
        assert collected["six_grid_enabled"] is True
        assert collected["six_grid_blur_sharpen_strength"] == pytest.approx(0.85)
        assert collected["six_grid_contrast_low"] == pytest.approx(3.0)
    finally:
        os.unlink(path)
