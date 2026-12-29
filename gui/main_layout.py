"""
Побудова головного вікна: розкладка панелей.

Винесено з головного вікна. Функції отримують вікно як носія стану
і діють так само, як колишній метод _build_ui (зразок — gui/perspective_session.py).
Тут також живуть константи розкладки головного вікна.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QRadioButton, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from gui import auto_perspective_session, six_grid_session
from gui.controls import ControlsPanel
from gui.preview import PreviewPanel
from gui.queue_view import QueueView


# Константи
DEFAULT_WINDOW_WIDTH = 1100
DEFAULT_WINDOW_HEIGHT = 680
DEFAULT_QUEUE_WIDTH = 200
MIN_QUEUE_WIDTH = 150
MAX_QUEUE_WIDTH = 500

# Константи для layout
LAYOUT_MARGIN = 8
LAYOUT_SPACING = 8
LEFT_LAYOUT_SPACING = 4
CENTER_LAYOUT_SPACING = 6
CONTROLS_LAYOUT_SPACING = 4
MODE_ROW_SPACING = 8
BUTTONS_ROW_SPACING = 4
BUTTON_HEIGHT = 32

# Константи для таймерів
DROP_SETUP_DELAY_MS = 300

# Константи для режимів
MODE_AUTO_ID = 0
MODE_MANUAL_ID = 1

# Константа для стилю статус-бару (щоб уникнути дублювання CSS)
_STATUS_BAR_STYLE = (
    "QStatusBar {"
    "  color: #444444; font-size: 14px;"
    "  background: #D8DCE0;"
    "  border-top: 2px solid #BBBBBB;"
    "  padding: 4px 6px;"
    "  min-height: 30px;"
    "}"
)

_STATUS_BAR_STYLE_SUCCESS = (
    "QStatusBar {"
    "  color: #006600; font-size: 14px;"
    "  background: #D8DCE0;"
    "  border-top: 2px solid #BBBBBB;"
    "  padding: 4px 6px;"
    "  min-height: 30px;"
    "}"
)

_STATUS_BAR_STYLE_ERROR = (
    "QStatusBar {"
    "  color: #CC0000; font-size: 14px;"
    "  background: #D8DCE0;"
    "  border-top: 2px solid #BBBBBB;"
    "  padding: 4px 6px;"
    "  min-height: 30px;"
    "}"
)


def build_ui(window):
    """Створює центральний віджет, спліттер, панелі та статус-рядок."""
    central = QWidget()
    bg_color = window._settings.get("background_color", "#E8E8E8")
    central.setStyleSheet(f"background-color: {bg_color};")
    window.setCentralWidget(central)
    root = QVBoxLayout(central)
    root.setContentsMargins(LAYOUT_MARGIN, LAYOUT_MARGIN, LAYOUT_MARGIN, LAYOUT_MARGIN)
    root.setSpacing(LAYOUT_SPACING)

    # QSplitter: ліва панель (черга) + центральна (прев'ю)
    window._splitter = QSplitter(Qt.Orientation.Horizontal)
    window._splitter.setObjectName("main_splitter")
    window._splitter.setChildrenCollapsible(False)
    window._splitter.setHandleWidth(6)
    root.addWidget(window._splitter)

    left_widget = build_queue_panel(window)
    center_widget, center_layout = build_preview_panel(window)
    build_controls_panel(window, center_layout)

    # Додаємо обидві панелі в QSplitter
    window._splitter.addWidget(window._left_widget)
    window._splitter.addWidget(window._center_widget)
    # Встановлюємо початкові пропорції: 200px черга, решта — прев'ю
    window._splitter.setSizes([DEFAULT_QUEUE_WIDTH, max(DEFAULT_WINDOW_WIDTH - DEFAULT_QUEUE_WIDTH - LAYOUT_MARGIN * 2 - LAYOUT_SPACING, 600)])
    window._splitter.setStretchFactor(0, 0)
    window._splitter.setStretchFactor(1, 1)

    # Статусний рядок вбудований у QMainWindow
    sb = window.statusBar()
    if sb is not None:
        sb.setStyleSheet(_STATUS_BAR_STYLE)

        window._status_file_label = QLabel("")
        window._status_file_label.setStyleSheet("color: #888888; font-size: 12px; padding-right: 8px;")
        sb.addPermanentWidget(window._status_file_label)

    # Сесія «шість квадратів»: віджет сітки у стек вигляду + сигнали.
    # Головне вікно про сесію не знає — вся поведінка лишається в сесії.
    six_grid_session.setup(window)



def build_queue_panel(window):
    """Ліва панель: черга файлів і кнопки додавання."""
    # Ліва панель: черга (обгорнута в QWidget для QSplitter)
    left_widget = QWidget()
    left_widget.setObjectName("left_panel")
    left_widget.setMinimumWidth(MIN_QUEUE_WIDTH)
    left_widget.setMaximumWidth(MAX_QUEUE_WIDTH)
    left = QVBoxLayout(left_widget)
    left.setContentsMargins(0, 0, 0, 0)
    left.setSpacing(LEFT_LAYOUT_SPACING)

    lbl_q = QLabel("Черга файлів")
    lbl_q.setStyleSheet("font-weight:bold; color:#111111; font-size:13px;")
    lbl_q.setObjectName("lbl_queue_title")

    window._queue = QueueView()
    window._queue.setObjectName("queue_view")
    # QueueView.files_dropped — резервний (якщо Qt DnD раптом спрацює)
    window._queue.files_dropped.connect(window._on_win_drop)
    window._queue.selection_changed.connect(window._on_queue_selection)
    window._queue.duplicate_file_attempted.connect(window._on_duplicate_file_attempted)

    btn_add    = QPushButton("Додати файли…")
    btn_add.setObjectName("btn_add_files")
    btn_folder = QPushButton("Додати папку…")
    btn_folder.setObjectName("btn_add_folder")
    btn_clear  = QPushButton("Очистити чергу")
    btn_clear.setObjectName("btn_clear_queue")
    for b in (btn_add, btn_folder, btn_clear):
        b.setStyleSheet(window._btn_style())
    btn_add.clicked.connect(window._browse_files)
    btn_folder.clicked.connect(window._browse_folder)
    btn_clear.clicked.connect(window._clear_queue)

    left.addWidget(lbl_q)
    left.addWidget(window._queue, 1)
    left.addWidget(btn_add)
    left.addWidget(btn_folder)
    left.addWidget(btn_clear)
    window._left_widget = left_widget
    return left_widget



def build_preview_panel(window):
    """Центр: панелі «До»/«Після» та індикатор прогресу."""
    # === Центр: прев'ю + керування внизу (обгорнуто в QWidget для QSplitter) ===
    center_widget = QWidget()
    center_widget.setObjectName("center_panel")
    center_widget.setMinimumWidth(600)
    center = QVBoxLayout(center_widget)
    center.setContentsMargins(0, 0, 0, 0)
    center.setSpacing(CENTER_LAYOUT_SPACING)

    window._preview = PreviewPanel()
    window._preview.perspective_points_changed.connect(window._on_persp_pts_light)
    window._preview.perspective_points_released.connect(window._on_persp_pts_heavy)
    window._preview.crop_session_requested.connect(window._on_crop_session_requested)
    window._preview.crop_session_requested.connect(
        lambda: auto_perspective_session.maybe_start_detect(window)
    )
    window._preview.crop_session_committed.connect(window._on_crop_session_committed)
    window._preview.crop_rect_released.connect(window._on_crop_preview_changed)
    window._preview.persp_points_changed_hover.connect(window._on_crop_preview_changed)
    window._preview.auto_contour_clicked.connect(
        lambda pts: auto_perspective_session.on_contour_clicked(window, pts)
    )
    window._preview.auto_contour_cancelled.connect(
        lambda: auto_perspective_session.on_contour_cancelled(window)
    )

    window._progress = QProgressBar()
    window._progress.setVisible(False)

    # Стек вигляду: сторінка 0 — До/Після, сторінка 1 — сітка «шість квадратів»
    # (додає six_grid_session.setup). Кнопка повернення до сітки — прихована,
    # показується сесією після вибору варіанта.
    window._view_stack = QStackedWidget()
    window._view_stack.addWidget(window._preview)

    window._btn_back_grid = QPushButton("← До сітки «шість квадратів»")
    window._btn_back_grid.setObjectName("btn_back_grid")
    window._btn_back_grid.setVisible(False)
    window._btn_back_grid.setFixedHeight(BUTTON_HEIGHT)
    window._btn_back_grid.setStyleSheet(window._btn_style("#555555"))

    center.addWidget(window._btn_back_grid)
    center.addWidget(window._view_stack, 1)
    center.addWidget(window._progress)
    window._center_widget = center_widget
    return center_widget, center



def build_controls_panel(window, center):
    """Панель керування під прев'ю: режим, кнопки дій, слайдери, deskew."""
    # === Внизу під прев'ю: керування ===
    # Панель керування (controls + кнопки)
    controls_layout = QVBoxLayout()
    controls_layout.setContentsMargins(0, 0, 0, 0)
    controls_layout.setSpacing(CONTROLS_LAYOUT_SPACING)

    # Режим
    mode_row = QHBoxLayout()
    mode_row.setSpacing(MODE_ROW_SPACING)
    lbl_mode = QLabel("Режим:")
    lbl_mode.setStyleSheet("font-weight:bold; color:#111111; font-size:13px;")
    window._radio_auto   = QRadioButton("Пакетний")
    window._radio_auto.setObjectName("radio_auto")
    window._radio_manual = QRadioButton("Покроковий")
    window._radio_manual.setObjectName("radio_manual")
    window._radio_auto.setStyleSheet("color:#111111;")
    window._radio_manual.setStyleSheet("color:#111111;")
    window._radio_auto.setToolTip(
        "Пакетний режим: всі файли з черги будуть автоматично\n"
        "оброблені та надруковані без зупинок.\n"
        "Кнопка «Друкувати все» запускає повну чергу."
    )
    window._radio_manual.setToolTip(
        "Покроковий режим: кожне фото відкривається окремо.\n"
        "Можна відредагувати слайдерами, переглянути результат,\n"
        "потім надрукувати або пропустити."
    )
    window._mode_group = QButtonGroup()
    window._mode_group.addButton(window._radio_auto,   MODE_AUTO_ID)
    window._mode_group.addButton(window._radio_manual, MODE_MANUAL_ID)
    window._mode_group.idClicked.connect(window._on_mode_changed)
    mode_row.addWidget(lbl_mode)
    mode_row.addWidget(window._radio_auto)
    mode_row.addWidget(window._radio_manual)
    mode_row.addStretch()

    # Кнопки дій в один ряд
    buttons_row = QHBoxLayout()
    buttons_row.setSpacing(BUTTONS_ROW_SPACING)

    window._btn_autofix   = QPushButton("⚡ Auto Fix")
    window._btn_shadow_remove = QPushButton("🌗 Прибрати тінь")
    window._btn_universal = QPushButton("🧩 Універсальна")
    window._btn_print     = QPushButton("🖨  Друк")
    window._btn_skip      = QPushButton("⏭  Пропустити")
    window._btn_print_all = QPushButton("🖨  Друкувати все")
    window._btn_save_img  = QPushButton("💾  Зберегти")
    window._btn_undo      = QPushButton("◀ Назад")
    window._btn_redo      = QPushButton("Вперед ▶")
    window._btn_autofix.setObjectName("btn_autofix")
    window._btn_shadow_remove.setObjectName("btn_shadow_remove")
    window._btn_universal.setObjectName("btn_universal")
    window._btn_print.setObjectName("btn_print")
    window._btn_skip.setObjectName("btn_skip")
    window._btn_print_all.setObjectName("btn_print_all")
    window._btn_save_img.setObjectName("btn_save_image")
    window._btn_undo.setObjectName("btn_undo")
    window._btn_redo.setObjectName("btn_redo")

    for b in (window._btn_autofix, window._btn_shadow_remove, window._btn_universal, window._btn_print,
               window._btn_skip, window._btn_print_all, window._btn_save_img,
               window._btn_undo, window._btn_redo):
        b.setFixedHeight(BUTTON_HEIGHT)
        b.setStyleSheet(window._btn_style())

    # Група радіокнопок для режиму тіней
    shadow_group_widget = QWidget()
    shadow_layout = QHBoxLayout(shadow_group_widget)
    shadow_layout.setContentsMargins(4, 0, 4, 0)
    shadow_layout.setSpacing(2)

    shadow_label = QLabel("Тіні:")
    shadow_label.setStyleSheet("color: #555; font-size: 11px;")
    shadow_layout.addWidget(shadow_label)

    window._rb_shadow_auto   = QRadioButton("авто")
    window._rb_shadow_always = QRadioButton("завжди")
    window._rb_shadow_never  = QRadioButton("ніколи")

    for rb in (window._rb_shadow_auto, window._rb_shadow_always, window._rb_shadow_never):
        rb.setStyleSheet("color: #111; font-size: 12px;")
        shadow_layout.addWidget(rb)

    window._rb_shadow_auto.setChecked(True)
    window._rb_shadow_auto.setToolTip(
        "Алгоритм автоматично визначає чи є тіні на документі.\n"
        "Якщо тіней не знайдено — обробка пропускається."
    )
    window._rb_shadow_always.setToolTip(
        "Видаляти тіні завжди, навіть якщо алгоритм не виявив їх.\n"
        "Корисно для документів зі слабкими або нерівномірними тінями."
    )
    window._rb_shadow_never.setToolTip("Не обробляти тіні. Прискорює обробку.")

    window._shadow_mode_group = QButtonGroup()
    window._shadow_mode_group.addButton(window._rb_shadow_auto,   0)
    window._shadow_mode_group.addButton(window._rb_shadow_always, 1)
    window._shadow_mode_group.addButton(window._rb_shadow_never,  2)
    window._shadow_mode_group.idClicked.connect(window._on_shadow_mode_changed)

    window._btn_autofix.clicked.connect(window._do_autofix)
    window._btn_shadow_remove.clicked.connect(window._do_shadow_remove)
    window._btn_universal.clicked.connect(window._do_universal)
    window._btn_print.clicked.connect(window._do_print_current)
    window._btn_skip.clicked.connect(window._do_skip)
    window._btn_print_all.clicked.connect(window._do_print_all)
    window._btn_save_img.clicked.connect(window._do_save_image)
    window._btn_undo.clicked.connect(window._do_undo)
    window._btn_redo.clicked.connect(window._do_redo)

    buttons_row.addWidget(window._btn_autofix)
    buttons_row.addWidget(shadow_group_widget)
    buttons_row.addWidget(window._btn_shadow_remove)
    buttons_row.addWidget(window._btn_universal)
    buttons_row.addWidget(window._btn_print)
    buttons_row.addWidget(window._btn_skip)
    buttons_row.addWidget(window._btn_print_all)
    buttons_row.addWidget(window._btn_save_img)
    buttons_row.addWidget(window._btn_undo)
    buttons_row.addWidget(window._btn_redo)
    buttons_row.addStretch()

    # Налаштування
    btn_settings = QPushButton("⚙  Налаштування")
    btn_settings.setObjectName("btn_settings")
    btn_settings.setStyleSheet(window._btn_style("#555555"))
    btn_settings.clicked.connect(window._open_settings)
    buttons_row.addWidget(btn_settings)

    # Слайдери в два ряди
    window._controls = ControlsPanel(hide_perspective_buttons=window._settings.get("perspective_buttons_hidden", False))
    window._controls.changed.connect(window._on_controls_changed)
    window._controls.slider_pressed.connect(window._on_slider_pressed)
    window._controls.slider_released.connect(window._on_slider_released)
    window._controls.grayscale_toggled.connect(window._on_grayscale_toggled)
    window._controls.auto_brightness_clicked.connect(window._do_auto_brightness)
    window._controls.auto_contrast_clicked.connect(window._do_auto_contrast)
    window._controls.auto_sharpen_clicked.connect(window._do_auto_sharpen)
    window._controls.perspective_auto_clicked.connect(
        lambda: auto_perspective_session.on_auto_button(window)
    )
    # «Ручна перспектива» відв'язана: новий потік працює через crop-інструмент
    # (план авто_перспектива.md, Крок 5). Метод і кнопку не видаляємо.
    window._controls.perspective_reset_clicked.connect(window._do_persp_reset)
    window._settings_win.settings_saved.connect(
        lambda s: window._controls.set_perspective_buttons_visible(not s.get("perspective_buttons_hidden", False))
    )
    window._controls.reset_all_clicked.connect(window._do_reset_all)

    controls_layout.addLayout(mode_row)
    controls_layout.addLayout(buttons_row)
    controls_layout.addWidget(window._controls)

    # Кнопки "Застосувати deskew" / "Скасувати deskew" — приховані за замовчуванням
    deskew_row = QHBoxLayout()
    deskew_row.setSpacing(8)
    window._btn_apply_deskew = QPushButton("✔ Застосувати deskew")
    window._btn_apply_deskew.setObjectName("btn_apply_deskew")
    window._btn_apply_deskew.setStyleSheet(
        "background:#2E8B57; color:white; border:none; border-radius:4px; padding:5px 12px; font-size:13px; font-weight:bold;"
    )
    window._btn_apply_deskew.setVisible(False)
    window._btn_apply_deskew.clicked.connect(window._commit_deskew)
    window._btn_cancel_deskew = QPushButton("✖ Скасувати deskew")
    window._btn_cancel_deskew.setObjectName("btn_cancel_deskew")
    window._btn_cancel_deskew.setStyleSheet(
        "background:#CD5C5C; color:white; border:none; border-radius:4px; padding:5px 12px; font-size:13px; font-weight:bold;"
    )
    window._btn_cancel_deskew.setVisible(False)
    window._btn_cancel_deskew.clicked.connect(window._cancel_deskew)
    deskew_row.addStretch()
    deskew_row.addWidget(window._btn_apply_deskew)
    deskew_row.addWidget(window._btn_cancel_deskew)
    deskew_row.addStretch()
    controls_layout.addLayout(deskew_row)

    controls_container = QWidget()
    controls_container.setLayout(controls_layout)
    center.addWidget(controls_container)

