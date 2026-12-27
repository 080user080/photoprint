"""
Тести віджета сітки «шість квадратів»: структура 2×3, порядок тайлів,
клік-сигнал, заповнення та скидання тайлів.
"""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint, QPointF, Qt, QEvent
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication

from gui.six_grid import GRID_POSITIONS, ORIGINAL_KEY, SixGridWidget, np_to_pixmap


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _img(value=128):
    return np.full((40, 60, 3), value, dtype=np.uint8)


def _mouse_press(widget):
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(widget.size().width() / 2, widget.size().height() / 2),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mousePressEvent(event)


def test_grid_has_six_tiles_in_plan_positions(qapp):
    grid = SixGridWidget()
    assert len(grid._tiles) == 6
    assert set(grid._tiles) == set(GRID_POSITIONS)
    # Лівий стовпець: оригінал, різкість, контраст+різкість (зверху вниз)
    assert GRID_POSITIONS[ORIGINAL_KEY] == (0, 0)
    assert GRID_POSITIONS["sharpen"] == (1, 0)
    assert GRID_POSITIONS["contrast_sharpen"] == (2, 0)
    # Правий стовпець: контраст, «для мутного», автофікс
    assert GRID_POSITIONS["contrast"] == (0, 1)
    assert GRID_POSITIONS["blur"] == (1, 1)
    assert GRID_POSITIONS["autofix"] == (2, 1)


def test_click_tile_emits_variant_selected(qapp):
    grid = SixGridWidget()
    seen = []
    grid.variant_selected.connect(seen.append)
    _mouse_press(grid._tiles["sharpen"])
    _mouse_press(grid._tiles[ORIGINAL_KEY])
    assert seen == ["sharpen", ORIGINAL_KEY]


def test_set_original_and_variant_fill_tiles(qapp):
    grid = SixGridWidget()
    grid.set_original(_img(200))
    grid.set_variant("contrast", _img(100))
    assert grid._tiles[ORIGINAL_KEY]._pixmap is not None
    assert grid._tiles["contrast"]._pixmap is not None
    # Інші варіанти лишаються заглушками
    assert grid._tiles["blur"]._pixmap is None


def test_reset_variants_keeps_original(qapp):
    grid = SixGridWidget()
    grid.set_original(_img())
    grid.set_variant("sharpen", _img())
    grid.reset_variants()
    assert grid._tiles[ORIGINAL_KEY]._pixmap is not None
    assert grid._tiles["sharpen"]._pixmap is None


def test_reset_all_clears_everything(qapp):
    grid = SixGridWidget()
    grid.set_original(_img())
    grid.set_variant("autofix", _img())
    grid.reset_all()
    assert all(tile._pixmap is None for tile in grid._tiles.values())


def test_np_to_pixmap_size(qapp):
    pm = np_to_pixmap(_img())
    assert pm.width() == 60
    assert pm.height() == 40
