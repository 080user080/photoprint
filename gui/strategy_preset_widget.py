"""
Віджет вибору пресета стратегії обробки.
"""

from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QListWidget, QListWidgetItem, QVBoxLayout,
    QWidget,
)

from gui.settings_constants import PIPELINE_STEPS_FIXED_ORDER, PRESETS


class StrategyPresetWidget(QWidget):
    """Віджет вибору пресета стратегії обробки."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._combo = QComboBox()
        for key, preset in PRESETS.items():
            self._combo.addItem(preset["label"], key)
        layout.addWidget(self._combo)

        self._list = QListWidget()
        self._list.setMaximumHeight(200)
        self._checkboxes = []
        for key, label in PIPELINE_STEPS_FIXED_ORDER:
            item = QListWidgetItem()
            cb = QCheckBox(label)
            cb.setChecked(True)
            item.setSizeHint(cb.sizeHint())
            self._list.addItem(item)
            self._list.setItemWidget(item, cb)
            self._checkboxes.append((key, cb))
        layout.addWidget(self._list)

        self._combo.currentIndexChanged.connect(self._on_preset_changed)
        self._on_preset_changed(0)

    def _on_preset_changed(self, index):
        key = self._combo.currentData()
        self._list.setVisible(key == "custom")

    def get_preset(self) -> str:
        return self._combo.currentData()

    def get_enabled_steps(self) -> list[str]:
        key = self._combo.currentData()
        if key != "custom":
            steps = PRESETS.get(key, {}).get("steps", [])
            return steps if steps else []
        enabled = []
        for step_key, cb in self._checkboxes:
            if cb.isChecked():
                enabled.append(step_key)
        return enabled

    def set_state(self, preset: str, enabled: list[str] | None = None):
        idx = self._combo.findData(preset)
        if idx >= 0:
            self._combo.setCurrentIndex(idx)
        if preset == "custom" and enabled is not None:
            for step_key, cb in self._checkboxes:
                cb.setChecked(step_key in enabled)
        self._on_preset_changed(self._combo.currentIndex())
