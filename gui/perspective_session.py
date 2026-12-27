"""
Завершення сесії ручної перспективи.

Винесено з головного вікна: коміт перспективи в _base відбувається лише
після реального перетягування точки, інакше сесія завершується без змін.
Функції отримують вікно як носія стану і діють так само, як колишні
методи вікна, через його спільний шлях коміту.
"""

from gui import preview_points
from processing import pipeline


def finish_perspective_session(window, commit: bool) -> None:
    """Завершує сесію ручної перспективи.

    Якщо commit=True — комітить поточні кути перспективи у _base.
    У будь-якому разі виходить із режиму (скидає _base_for_perspective/
    кути/кеш/драг-флаг і розморожує панелі)."""
    if window._base_for_perspective is None or window._perspective_corners is None:
        return
    if commit:
        result = pipeline.run_perspective_manual(
            window._base_for_perspective, window._perspective_corners
        )
        # Undo вже створює commit_pending_perspective; тут лише
        # застосовуємо результат через спільний commit-шлях вікна.
        window._commit_base_result(
            result,
            push_undo=False,
            update_before=False,
            update_after=False,
            update_buttons=False,
        )
    window._base_for_perspective = None
    window._perspective_corners = None
    window._perspective_cached_result = None
    window._persp_drag_applied = False
    window._clear_edit_mode()
    window._preview.disable_perspective_edit()
    preview_points.unfreeze_preview_panels(window._preview)


def commit_pending_perspective(window, commit: bool = True) -> None:
    """Комітить незавершену ручну перспективу в _base ТІЛЬКИ якщо був
    реальний drag точки. Інакше просто виходить з режиму, не змінюючи
    _base/orig."""
    if window._base_for_perspective is None or window._perspective_corners is None:
        return
    really_commit = commit and window._persp_drag_applied
    if really_commit:
        window._push_undo_snapshot()
    finish_perspective_session(window, commit=really_commit)
