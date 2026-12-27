"""Налаштування кількості кроків історії «Назад» (history_max_steps)."""

from config import app_settings


def test_default_5_when_key_missing(tmp_path):
    path = tmp_path / "settings.ini"
    path.write_text("[processing]\n", encoding="utf-8")
    assert app_settings.load(str(path))["history_max_steps"] == 5


def test_roundtrip_value(tmp_path):
    path = tmp_path / "settings.ini"
    app_settings.save({"history_max_steps": 9}, str(path))
    assert app_settings.load(str(path))["history_max_steps"] == 9


def test_save_without_key_writes_default(tmp_path):
    path = tmp_path / "settings.ini"
    app_settings.save({}, str(path))
    assert app_settings.load(str(path))["history_max_steps"] == 5
