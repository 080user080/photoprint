"""Тести прилипання хендлів до країв зображення (gui.preview_edge_snap + drag).

Фокус:
1. Чиста функція snap_point_to_edges: прилипання до кожного краю, поріг у
   екранних px (перерахунок через масштаб), точка за межами, вироджений вхід.
2. Integration через реальний ImageLabel: drag кружечка/кута близько до краю
   прилипає; у середині — не чіпається.
"""

import os

import numpy as np
import pytest

# Встановлюємо offscreen-платформу ДО імпорту PyQt6
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QPoint, QPointF, QEvent, Qt
from PyQt6.QtGui import QMouseEvent

from gui.preview import ImageLabel
from gui.preview_edge_snap import EDGE_SNAP_THRESHOLD_PX, snap_point_to_edges


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _make_mouse_event(etype, pos: QPoint) -> QMouseEvent:
    return QMouseEvent(
        etype, QPointF(pos),
        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )


# ---------------------------------------------------------------------------
# Чиста функція snap_point_to_edges
# ---------------------------------------------------------------------------

class TestSnapPointToEdges:
    # масштаб 1.0 → поріг = EDGE_SNAP_THRESHOLD_PX image px
    def test_snaps_to_left_edge(self):
        assert snap_point_to_edges(QPoint(3, 40), 100, 80, 1.0) == QPoint(0, 40)

    def test_snaps_to_right_edge(self):
        assert snap_point_to_edges(QPoint(97, 40), 100, 80, 1.0) == QPoint(99, 40)

    def test_snaps_to_top_edge(self):
        assert snap_point_to_edges(QPoint(40, 2), 100, 80, 1.0) == QPoint(40, 0)

    def test_snaps_to_bottom_edge(self):
        assert snap_point_to_edges(QPoint(40, 78), 100, 80, 1.0) == QPoint(40, 79)

    def test_snaps_both_axes_near_corner(self):
        assert snap_point_to_edges(QPoint(2, 3), 100, 80, 1.0) == QPoint(0, 0)

    def test_no_snap_in_middle(self):
        assert snap_point_to_edges(QPoint(50, 40), 100, 80, 1.0) == QPoint(50, 40)

    def test_just_outside_threshold_no_snap(self):
        # EDGE_SNAP_THRESHOLD_PX + 1 — уже за порогом
        assert snap_point_to_edges(QPoint(EDGE_SNAP_THRESHOLD_PX + 1, 40), 100, 80, 1.0).x() == EDGE_SNAP_THRESHOLD_PX + 1

    def test_scale_enlarges_image_space_threshold(self):
        # масштаб 0.5 (зображення стиснуте вдвічі): поріг у img px = 5/0.5 = 10
        assert snap_point_to_edges(QPoint(6, 40), 100, 80, 0.5) == QPoint(0, 40)
        # той самий зсув 6 px при масштаб 2.0 (поріг 2.5 img px) — не прилипає
        assert snap_point_to_edges(QPoint(6, 40), 100, 80, 2.0) == QPoint(6, 40)

    def test_point_slightly_outside_snaps_to_edge(self):
        # кружечок трохи за лівим краєм (−3) — близько, прилипає до 0
        assert snap_point_to_edges(QPoint(-3, 40), 100, 80, 1.0) == QPoint(0, 40)

    def test_point_far_outside_stays(self):
        # далеко за лівим краєм — не прилипає (лишаємо дозвіл ±20%)
        assert snap_point_to_edges(QPoint(-50, 40), 100, 80, 1.0) == QPoint(-50, 40)

    def test_degenerate_inputs_return_pt(self):
        pt = QPoint(7, 8)
        assert snap_point_to_edges(pt, 0, 80, 1.0) == pt
        assert snap_point_to_edges(pt, 100, 0, 1.0) == pt
        assert snap_point_to_edges(pt, 100, 80, 0.0) == pt
        assert snap_point_to_edges(pt, 100, 80, -1.0) == pt


# ---------------------------------------------------------------------------
# Integration: drag через реальний ImageLabel
# ---------------------------------------------------------------------------

@pytest.fixture
def label(qapp):
    """ImageLabel 200x150 у віджеті 400x300 (масштаб ~1.8, поріг ~3 image px)."""
    img = np.full((150, 200, 3), 128, dtype=np.uint8)
    lbl = ImageLabel()
    lbl.set_image(img)
    lbl.resize(400, 300)
    return lbl


def _setup_crop(label):
    label.set_crop_rect([QPoint(20, 20), QPoint(180, 20), QPoint(180, 130), QPoint(20, 130)])
    return list(label._crop_rect)


class TestEdgeSnapDragIntegration:
    def test_persp_circle_drag_snaps_to_corner(self, label):
        _setup_crop(label)
        label._persp_drag_idx = 0
        label._persp_detached[0] = True
        # тягнемо кружечок близько до лівого-верхнього кута (image 2,2)
        target = label._img_to_widget(QPoint(2, 2))
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, target))
        assert label._persp_points[0] == QPoint(0, 0)

    def test_persp_circle_drag_middle_no_snap(self, label):
        _setup_crop(label)
        label._persp_drag_idx = 0
        label._persp_detached[0] = True
        target = label._img_to_widget(QPoint(100, 75))  # центр, далеко від країв
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, target))
        assert label._persp_points[0] == QPoint(100, 75)

    def test_crop_corner_drag_snaps_to_edge(self, label):
        _setup_crop(label)
        label._crop_rect_drag_snapshot = list(label._crop_rect)
        label._crop_drag_idx = 0  # TL
        # тягнемо TL кут близько до лівого-верхнього краю (image 2,2)
        target = label._img_to_widget(QPoint(2, 2))
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, target))
        assert label._crop_rect[0] == QPoint(0, 0)

    def test_crop_corner_drag_middle_no_snap(self, label):
        _setup_crop(label)
        label._crop_rect_drag_snapshot = list(label._crop_rect)
        label._crop_drag_idx = 0  # TL (20,20)
        target = label._img_to_widget(QPoint(60, 50))  # не близько до краю
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, target))
        # кут рухався, але не прилип (лишається далеко від 0/країв)
        assert label._crop_rect[0].x() > EDGE_SNAP_THRESHOLD_PX
        assert label._crop_rect[0].y() > EDGE_SNAP_THRESHOLD_PX
