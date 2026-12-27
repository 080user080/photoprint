"""
Тести для секції [six_grid] (режим перегляду «шість квадратів»).
Round-trip app_settings.load()/save() і зворотна сумісність зі старими INI:
без секції режим вимкнено, значення беруть типові.
"""

import os
import tempfile

from config import app_settings


def _make_tmp_ini() -> str:
    fd, path = tempfile.mkstemp(suffix=".ini")
    os.close(fd)
    return path


def test_defaults_without_section():
    """Старий INI без [six_grid] — режим вимкнено, решта секцій читається."""
    path = _make_tmp_ini()
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("[general]\ndefault_mode = auto\n")
        s = app_settings.load(path)
        assert s["six_grid_enabled"] is False
        assert s["six_grid_sharpen_strength"] == app_settings.DEFAULT_SIX_GRID_SHARPEN_STRENGTH
        assert s["six_grid_blur_sharpen_strength"] == app_settings.DEFAULT_SIX_GRID_BLUR_SHARPEN_STRENGTH
        assert s["six_grid_autofix_contrast"] == app_settings.DEFAULT_SIX_GRID_AUTOFIX_CONTRAST
    finally:
        os.unlink(path)


def test_defaults_when_no_file():
    path = os.path.join(tempfile.mkdtemp(), "missing.ini")
    s = app_settings.load(path)
    assert s["six_grid_enabled"] is False


def test_roundtrip_all_keys():
    """Збереження і повторне читання всіх ключів секції з незначеннями за замовчуванням."""
    path = _make_tmp_ini()
    try:
        settings = {
            "six_grid_enabled": True,
            "six_grid_sharpen_strength": 0.6,
            "six_grid_contrast_low": 3.0,
            "six_grid_contrast_high": 97.0,
            "six_grid_contrast_sharpen_strength": 0.5,
            "six_grid_blur_highlight_strength": 0.8,
            "six_grid_blur_contrast_low": 1.0,
            "six_grid_blur_contrast_high": 99.0,
            "six_grid_blur_sharpen_strength": 0.9,
            "six_grid_autofix_contrast": 0.2,
        }
        app_settings.save(settings, path)
        loaded = app_settings.load(path)
        for key, value in settings.items():
            assert loaded[key] == value, key
    finally:
        os.unlink(path)


def test_roundtrip_partial_keys():
    """Якщо задано лише частину ключів — решта бере типові."""
    path = _make_tmp_ini()
    try:
        app_settings.save({"six_grid_enabled": True, "six_grid_sharpen_strength": 0.75}, path)
        loaded = app_settings.load(path)
        assert loaded["six_grid_enabled"] is True
        assert loaded["six_grid_sharpen_strength"] == 0.75
        assert loaded["six_grid_contrast_low"] == app_settings.DEFAULT_SIX_GRID_CONTRAST_LOW
        assert loaded["six_grid_blur_highlight_strength"] == app_settings.DEFAULT_SIX_GRID_BLUR_HIGHLIGHT_STRENGTH
    finally:
        os.unlink(path)


def test_save_writes_section():
    """Навіть порожній словник — секція [six_grid] пиеться з типовими значеннями."""
    path = _make_tmp_ini()
    try:
        app_settings.save({}, path)
        with open(path, encoding="utf-8") as f:
            assert "[six_grid]" in f.read()
        loaded = app_settings.load(path)
        assert loaded["six_grid_enabled"] is False
    finally:
        os.unlink(path)


def test_other_sections_still_work():
    """Нова секція не ламає читання решти налаштувань."""
    path = _make_tmp_ini()
    try:
        app_settings.save({"test_images_enabled": True, "worker_threads": 4}, path)
        loaded = app_settings.load(path)
        assert loaded["test_images_enabled"] is True
        assert loaded["worker_threads"] == 4
        assert loaded["six_grid_enabled"] is False
    finally:
        os.unlink(path)
