"""
Тести атомарного збереження налаштувань (config/app_settings.py, save()).

Запис іде спочатку у времений файл у тій самій папці, потім os.replace.
Якщо процес впаде посеред запису — старий settings.ini має залишитися цілим.
"""

import os
from unittest.mock import patch

import pytest

from config import app_settings


def test_save_writes_valid_ini_and_no_temp_leftovers(tmp_path):
    """Після успішного запису — валідний .ini і жодних .tmp-сміттів у папці."""
    path = str(tmp_path / "settings.ini")

    app_settings.save({"default_mode": "manual"}, path)

    assert os.path.exists(path)
    leftovers = [n for n in os.listdir(tmp_path) if n.endswith(".tmp")]
    assert leftovers == []
    assert app_settings.load(path)["default_mode"] == "manual"


def test_failed_write_keeps_old_file_intact(tmp_path):
    """Запис упав — старий файл цілий, времений прибрано, помилка проброшена."""
    path = str(tmp_path / "settings.ini")
    app_settings.save({"default_mode": "auto"}, path)
    with open(path, encoding="utf-8") as f:
        before = f.read()

    with patch.object(
        app_settings.configparser.ConfigParser, "write",
        side_effect=OSError("збій диска"),
    ):
        with pytest.raises(OSError):
            app_settings.save({"default_mode": "manual"}, path)

    with open(path, encoding="utf-8") as f:
        after = f.read()
    assert after == before                       # старі дані не пошкоджені
    leftovers = [n for n in os.listdir(tmp_path) if n.endswith(".tmp")]
    assert leftovers == []                       # сміття не лишилось


def test_repeated_save_replaces_values(tmp_path):
    """Повторний запис замінює значення (replace, а не дописування)."""
    path = str(tmp_path / "settings.ini")

    app_settings.save({"default_mode": "auto"}, path)
    app_settings.save({"default_mode": "manual"}, path)

    assert app_settings.load(path)["default_mode"] == "manual"
