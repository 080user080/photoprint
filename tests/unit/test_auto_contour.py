"""
Тести авто-перспективи на панелі «До» (оранжевий контур + правило кута).

Фокус:
1. set_auto_contour / clear_auto_contour / get_auto_contour — стан контуру.
2. Клік усередині контуру — сигнал auto_contour_clicked.
3. Рух хендла рамки або кружечка — контур зникає (auto_contour_cancelled).
4. Правило кута: задіяний кружечок тягне сторону рамки; два задіяні на
   стороні — сторона на крайньому; кружечок за фото тягне кут за фото;
   прямий drag кутів рамки — за фото не виходить.
5. set_perspective_points_detached — кружечки одразу відв'язані.
6. set_crop_rect(allow_outside=True) — кути можуть трохи вийти за фото.
"""

import os
import numpy as np
import pytest

# Встановлюємо offscreen-платформу ДО імпорту PyQt6
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QPoint, QPointF, QEvent, Qt
from PyQt6.QtGui import QMouseEvent

from gui.preview import ImageLabel, CROP_MIN_SIZE_PX
from gui.preview_crop_rules import snap_crop_rect_to_detached


@pytest.fixture(scope="session")
def qapp():
    """Створює єдиний QApplication для всіх тестів."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def label(qapp):
    """ImageLabel з завантаженим зображенням 100x80."""
    img = np.full((80, 100, 3), 128, dtype=np.uint8)
    lbl = ImageLabel()
    lbl.set_image(img)
    lbl.resize(400, 300)
    return lbl


def _make_mouse_event(etype, pos: QPoint) -> QMouseEvent:
    """Створює QMouseEvent для тестів."""
    return QMouseEvent(
        etype,
        QPointF(pos),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )


def _setup_crop(label):
    """Рамка на весь кадр + звичайний СТАРТ сесії, як при наведенні."""
    label.set_crop_rect([QPoint(0, 0), QPoint(99, 0), QPoint(99, 79), QPoint(0, 79)])
    return list(label._crop_rect)


def _contour_points():
    """Прямокутний документ усередині кадру 100x80."""
    return [QPoint(20, 15), QPoint(80, 15), QPoint(80, 65), QPoint(20, 65)]


# ---------------------------------------------------------------------------
# Стан контуру
# ---------------------------------------------------------------------------

class TestAutoContourState:
    def test_set_and_get(self, label):
        pts = _contour_points()
        label.set_auto_contour(pts)
        assert label.get_auto_contour() == pts

    def test_clear(self, label):
        label.set_auto_contour(_contour_points())
        label.clear_auto_contour()
        assert label.get_auto_contour() == []

    def test_wrong_count_ignored(self, label):
        label.set_auto_contour([QPoint(0, 0), QPoint(1, 1)])
        assert label.get_auto_contour() == []

    def test_disable_hover_clears_contour(self, label):
        label.set_auto_contour(_contour_points())
        label._disable_hover()
        assert label.get_auto_contour() == []

    def test_abort_resize_clears_contour(self, label):
        label.set_auto_contour(_contour_points())
        label._abort_crop_session_due_to_resize()
        assert label.get_auto_contour() == []


# ---------------------------------------------------------------------------
# Клік усередині контуру
# ---------------------------------------------------------------------------

class TestAutoContourClick:
    def test_click_inside_emits_and_clears(self, label):
        _setup_crop(label)
        label.set_auto_contour(_contour_points())
        emitted = []
        label.auto_contour_clicked.connect(lambda pts: emitted.append(pts))
        inside = label._img_to_widget(QPoint(50, 40))
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, inside))
        label.mouseReleaseEvent(_make_mouse_event(QEvent.Type.MouseButtonRelease, inside))
        assert len(emitted) == 1
        assert emitted[0] == _contour_points()
        assert label.get_auto_contour() == []

    def test_click_outside_contour_no_emit(self, label):
        _setup_crop(label)
        label.set_auto_contour(_contour_points())
        emitted = []
        label.auto_contour_clicked.connect(lambda pts: emitted.append(pts))
        # Точка поза контуром, але всередині кадру (зверху від документа)
        outside = label._img_to_widget(QPoint(50, 5))
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, outside))
        label.mouseReleaseEvent(_make_mouse_event(QEvent.Type.MouseButtonRelease, outside))
        assert emitted == []

    def test_press_on_handle_then_release_does_not_apply(self, label):
        # Прес на хендлі рамки (всередині контуру) — це початок drag,
        # а не клік по контуру: застосування не відбувається.
        _setup_crop(label)
        label.set_auto_contour(_contour_points())
        emitted = []
        label.auto_contour_clicked.connect(lambda pts: emitted.append(pts))
        handle = label._img_to_widget(QPoint(0, 0))
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, handle))
        assert label._crop_drag_idx == 0
        label.mouseReleaseEvent(_make_mouse_event(QEvent.Type.MouseButtonRelease, handle))
        assert emitted == []


# ---------------------------------------------------------------------------
# Скасування контуру рухом хендла
# ---------------------------------------------------------------------------

class TestAutoContourCancel:
    def test_crop_handle_move_cancels(self, label):
        _setup_crop(label)
        label.set_auto_contour(_contour_points())
        cancelled = []
        label.auto_contour_cancelled.connect(lambda: cancelled.append(True))
        handle = label._img_to_widget(QPoint(0, 0))
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, handle))
        moved = label._img_to_widget(QPoint(10, 10))
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, moved))
        assert cancelled == [True]
        assert label.get_auto_contour() == []

    def test_persp_circle_move_cancels(self, label):
        _setup_crop(label)
        label.set_auto_contour(_contour_points())
        cancelled = []
        label.auto_contour_cancelled.connect(lambda: cancelled.append(True))
        circle = label._img_to_widget(label._persp_points[0])
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, circle))
        moved = label._img_to_widget(QPoint(30, 25))
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, moved))
        assert cancelled == [True]
        assert label.get_auto_contour() == []

    def test_tap_without_move_keeps_contour(self, label):
        _setup_crop(label)
        label.set_auto_contour(_contour_points())
        cancelled = []
        label.auto_contour_cancelled.connect(lambda: cancelled.append(True))
        handle = label._img_to_widget(QPoint(0, 0))
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, handle))
        label.mouseReleaseEvent(_make_mouse_event(QEvent.Type.MouseButtonRelease, handle))
        assert cancelled == []
        assert label.get_auto_contour() == _contour_points()


# ---------------------------------------------------------------------------
# Правило кута: snap_crop_rect_to_detached (чиста функція)
# ---------------------------------------------------------------------------

RECT = [QPoint(10, 10), QPoint(90, 10), QPoint(90, 70), QPoint(10, 70)]


class TestSnapCropRectRule:
    def test_one_detached_circle_moves_two_sides(self):
        pts = [QPoint(30, 30), QPoint(85, 12), QPoint(88, 68), QPoint(12, 69)]
        det = [True, False, False, False]
        result = snap_crop_rect_to_detached(RECT, pts, det, CROP_MIN_SIZE_PX)
        # Ліва і верхня — на кружечок TL; праві/нижня лишились
        assert result == [QPoint(30, 30), QPoint(90, 30), QPoint(90, 70), QPoint(30, 70)]

    def test_two_detached_on_side_take_extreme(self):
        # Конфліктний випадок з плану: TL тягнуть вниз, TR задіяний вище —
        # верхня сторона на рівні TR (крайня з задіяних).
        pts = [QPoint(30, 40), QPoint(85, 15), QPoint(88, 68), QPoint(12, 69)]
        det = [True, True, False, False]
        result = snap_crop_rect_to_detached(RECT, pts, det, CROP_MIN_SIZE_PX)
        assert result[0].y() == 15  # верхня — на TR
        assert result[1].y() == 15
        assert result[0].x() == 30  # ліва — на TL
        assert result[3].x() == 30

    def test_linked_circles_do_not_pull(self):
        pts = [QPoint(30, 30), QPoint(85, 12), QPoint(88, 68), QPoint(12, 69)]
        det = [False, False, False, False]
        result = snap_crop_rect_to_detached(RECT, pts, det, CROP_MIN_SIZE_PX)
        assert result == RECT

    def test_min_size_expansion_keeps_circles_inside(self):
        # Два задіяні кружечки дуже близько — щільна рамка менша за мінімум
        pts = [QPoint(40, 40), QPoint(45, 41), QPoint(88, 68), QPoint(12, 69)]
        det = [True, True, False, False]
        result = snap_crop_rect_to_detached(RECT, pts, det, CROP_MIN_SIZE_PX)
        width = result[1].x() - result[0].x()
        height = result[2].y() - result[0].y()
        assert width >= CROP_MIN_SIZE_PX
        assert height >= CROP_MIN_SIZE_PX
        # Задіяні кружечки не виштовхнуті назовні
        for pt in (pts[0], pts[1]):
            assert result[0].x() <= pt.x() <= result[1].x()
            assert result[0].y() <= pt.y() <= result[2].y()

    def test_circle_outside_photo_pulls_corner_outside(self):
        # Кружечок за фото (негативні координати) — кут рамки йде за ним
        pts = [QPoint(-15, -10), QPoint(85, 12), QPoint(88, 68), QPoint(12, 69)]
        det = [True, False, False, False]
        result = snap_crop_rect_to_detached(RECT, pts, det, CROP_MIN_SIZE_PX)
        assert result[0] == QPoint(-15, -10)


# ---------------------------------------------------------------------------
# Drag кружечка через події: рамка підтягується, за фото — з запасом
# ---------------------------------------------------------------------------

class TestPerspDragSnapEvents:
    def test_detached_drag_snaps_frame_live(self, label):
        _setup_crop(label)
        circle = label._img_to_widget(label._persp_points[0])
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, circle))
        target = label._img_to_widget(QPoint(30, 30))
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, target))
        # Рамка підтягнута: ліва/верхня на кружечок, праві/нижня — як були
        assert label._crop_rect == [
            QPoint(30, 30), QPoint(99, 30), QPoint(99, 79), QPoint(30, 79),
        ]
        # Коміт під час drag не емітиться
        assert label._crop_session_dirty is False

    def test_release_emits_preview_update(self, label):
        _setup_crop(label)
        emitted = []
        label.persp_points_changed_hover.connect(lambda pts: emitted.append(pts))
        circle = label._img_to_widget(label._persp_points[0])
        label.mousePressEvent(_make_mouse_event(QEvent.Type.MouseButtonPress, circle))
        target = label._img_to_widget(QPoint(30, 30))
        label.mouseMoveEvent(_make_mouse_event(QEvent.Type.MouseMove, target))
        label.mouseReleaseEvent(_make_mouse_event(QEvent.Type.MouseButtonRelease, target))
        assert len(emitted) == 1
        assert label._crop_session_dirty is True

    def test_circle_clamp_allows_margin_outside_photo(self, label):
        # Кружечок може трохи вийти за фото: кламп — запас ±5%, не межі фото.
        # Для 100x80: margin_x=int(100*0.05)=5, margin_y=int(80*0.05)=4.
        assert label._clamp_to_image(QPoint(-25, -20)) == QPoint(-5, -4)
        assert label._clamp_to_image(QPoint(120, 95)) == QPoint(104, 83)

    def test_tap_no_move_rolls_back_frame(self, label):
        # Торкання кружечка без руху: стан повністю відкочується —
        # точка, detached-прапорець і рамка (знімок пресу).
        _setup_crop(label)
        crop_before = list(label._crop_rect)
        label._persp_drag_idx = 0
        label._persp_point_drag_snapshot = QPoint(label._persp_points[0])
        label._persp_detached_drag_snapshot = False
        label._persp_crop_rect_drag_snapshot = list(crop_before)
        # штучно псуємо стан — відкат має його повернути
        label._persp_points[0] = QPoint(50, 50)
        label._persp_detached[0] = True
        label._crop_rect = [
            QPoint(20, 20), QPoint(90, 20), QPoint(90, 70), QPoint(20, 70),
        ]
        circle = label._img_to_widget(label._persp_points[0])
        emitted = []
        label.persp_points_changed_hover.connect(lambda pts: emitted.append(pts))
        label.mouseReleaseEvent(_make_mouse_event(QEvent.Type.MouseButtonRelease, circle))
        assert label._crop_rect == crop_before
        assert label._persp_detached[0] is False
        assert emitted == []
        assert label._crop_session_dirty is False


# ---------------------------------------------------------------------------
# set_perspective_points_detached / allow_outside
# ---------------------------------------------------------------------------

class TestDetachedPointsAndOutside:
    def test_set_perspective_points_detached(self, label):
        _setup_crop(label)
        pts = [QPoint(20, 15), QPoint(80, 15), QPoint(80, 65), QPoint(20, 65)]
        label.set_perspective_points_detached(pts)
        assert label._persp_points == pts
        assert label._persp_detached == [True, True, True, True]
        # Рамка не чіпається
        assert label._crop_rect == [QPoint(0, 0), QPoint(99, 0), QPoint(99, 79), QPoint(0, 79)]

    def test_set_crop_rect_clamps_inside_by_default(self, label):
        label.set_crop_rect([QPoint(-5, -5), QPoint(50, -5), QPoint(50, 50), QPoint(-5, 50)])
        assert label._crop_rect[0] == QPoint(0, 0)

    def test_set_crop_rect_allow_outside_keeps_margin(self, label):
        # allow_outside бере запас кружечків (±5%), а не «тільки всередині
        # фото»: точка за фото, але в межах запасу, лишається (на відміну від
        # дефолтного клампінгу в _crop_rect[0] == (0,0)).
        label.set_crop_rect(
            [QPoint(-3, -2), QPoint(50, -5), QPoint(50, 50), QPoint(-5, 50)],
            allow_outside=True,
        )
        assert label._crop_rect[0] == QPoint(-3, -2)

    def test_crop_state_reflects_detached_corners(self, label):
        _setup_crop(label)
        pts = [QPoint(20, 15), QPoint(80, 15), QPoint(80, 65), QPoint(20, 65)]
        label.set_crop_rect([QPoint(20, 15), QPoint(80, 15), QPoint(80, 65), QPoint(20, 65)])
        label.set_perspective_points_detached(pts)
        crop, persp, det = label.get_crop_state()
        assert det == [True, True, True, True]
        assert persp == pts
