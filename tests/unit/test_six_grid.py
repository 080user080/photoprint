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


def _pump(app, times=10):
    """Прокрутити обробку подій, щоб layout встиг перерахуваться."""
    for _ in range(times):
        app.processEvents()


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


def test_tile_size_hints_uniform(qapp):
    """Усі тайли мають однаковий sizeHint — інакше pixmap робить рядки нерівними."""
    grid = SixGridWidget()
    grid.set_original(_img(200))
    grid.set_variant("sharpen", _img(100))
    hints = {tile.sizeHint() for tile in grid._tiles.values()}
    assert len(hints) == 1


def test_tiles_uniform_size_during_progressive_fill(qapp):
    """Всі тайли однакового розміру під час поступового заповнення
    і при різних пропорціях зображень (регресія нерівномірної сітки).

    Допускається різниця в 1px — округлення при діленні висоти на рядки;
    раніше розбіжність була ~60px, бо sizeHint QLabel слідував за pixmap."""
    grid = SixGridWidget()
    grid.resize(900, 700)
    grid.show()
    _pump(qapp)

    # Різні пропорції — як буває, коли рецепт змінює розмір (перспектива тощо)
    dims = {
        ORIGINAL_KEY: (300, 400),
        "sharpen": (400, 300),
        "contrast_sharpen": (400, 400),
        "contrast": (500, 250),
        "blur": (350, 350),
        "autofix": (300, 400),
    }

    def tile_spread():
        widths = [t.size().width() for t in grid._tiles.values()]
        heights = [t.size().height() for t in grid._tiles.values()]
        return max(widths) - min(widths), max(heights) - min(heights)

    def fill(key):
        h, w = dims[key]
        img = np.zeros((h, w, 3), dtype=np.uint8)
        if key == ORIGINAL_KEY:
            grid.set_original(img)
        else:
            grid.set_variant(key, img)

    fill(ORIGINAL_KEY)
    _pump(qapp)
    dw, dh = tile_spread()
    assert dw <= 1 and dh <= 1              # варіанти ще не заповнені
    for key in ("sharpen", "contrast", "blur", "contrast_sharpen", "autofix"):
        fill(key)
        _pump(qapp)
        dw, dh = tile_spread()
        assert dw <= 1 and dh <= 1          # рівні після кожного тайла
