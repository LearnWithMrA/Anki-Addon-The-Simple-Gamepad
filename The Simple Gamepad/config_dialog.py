"""
Config dialog for Simple Gamepad.
Full gamepad button mapping + custom keyboard shortcut slots.
"""

from __future__ import annotations

from aqt import mw
from aqt.qt import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QPushButton,
    QGroupBox,
    QGridLayout,
    QFrame,
    QKeySequence,
    QScrollArea,
    QWidget,
    Qt,
    QFont,
)
from aqt.utils import tooltip

from .actions import ACTION_NAMES, NUM_CUSTOM_SLOTS

assert mw is not None

# Config keys and their display labels, grouped for the UI
FACE_BUTTONS = [
    ("button_a", "A"),
    ("button_b", "B"),
    ("button_x", "X"),
    ("button_y", "Y"),
]

DPAD_BUTTONS = [
    ("dpad_up", "\u25b2  Up"),
    ("dpad_down", "\u25bc  Down"),
    ("dpad_left", "\u25c0  Left"),
    ("dpad_right", "\u25b6  Right"),
]

SHOULDER_BUTTONS = [
    ("left_shoulder", "Left Shoulder"),
    ("right_shoulder", "Right Shoulder"),
    ("left_trigger", "Left Trigger"),
    ("right_trigger", "Right Trigger"),
]

OTHER_BUTTONS = [
    ("left_thumbstick", "Left Thumbstick Button"),
    ("right_thumbstick", "Right Thumbstick Button"),
    ("options", "Options"),
    ("menu", "Menu"),
]

ALL_BUTTON_KEYS = FACE_BUTTONS + DPAD_BUTTONS + SHOULDER_BUTTONS + OTHER_BUTTONS

# Keys that are only modifiers
MODIFIER_KEYS = {
    Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt,
    Qt.Key.Key_Meta, Qt.Key.Key_Super_L, Qt.Key.Key_Super_R,
    Qt.Key.Key_AltGr,
}


class ShortcutCaptureField(QLineEdit):
    """A line edit that captures key combos when focused."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Click, then press a key…")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._shortcut = ""

    def keyPressEvent(self, event):
        key = event.key()
        if key in MODIFIER_KEYS:
            return

        mods = event.modifiers()
        parts = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("Ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("Alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("Shift")
        if mods & Qt.KeyboardModifier.MetaModifier:
            parts.append("Meta")

        seq = QKeySequence(key)
        key_str = seq.toString()

        if key_str:
            parts.append(key_str)
            self._shortcut = "+".join(parts)
            self.setText(self._shortcut)

    def get_shortcut(self) -> str:
        return self._shortcut

    def set_shortcut(self, shortcut: str):
        self._shortcut = shortcut
        self.setText(shortcut)


def _add_button_group(
    parent_layout: QVBoxLayout,
    title: str,
    buttons: list[tuple[str, str]],
    combos: dict[str, QComboBox],
):
    """Helper to add a group of button dropdowns."""
    group = QGroupBox(title)
    grid = QGridLayout(group)
    grid.setSpacing(8)

    for row, (key, label) in enumerate(buttons):
        lbl = QLabel(label + ":")
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        combo = QComboBox()
        combo.addItems(ACTION_NAMES)
        combo.setMinimumWidth(200)
        grid.addWidget(lbl, row, 0)
        grid.addWidget(combo, row, 1)
        combos[key] = combo

    parent_layout.addWidget(group)


class SimpleGamepadConfig(QDialog):
    def __init__(self, parent, addon_dir: str):
        super().__init__(parent)
        self.addon_dir = addon_dir
        self.setWindowTitle("Simple Gamepad — Button Mapping")
        self.setMinimumWidth(480)
        self.setMinimumHeight(600)
        self.combos: dict[str, QComboBox] = {}
        self.custom_fields: dict[str, ShortcutCaptureField] = {}
        self._build_ui()
        self._load_config()

    def _build_ui(self):
        outer_layout = QVBoxLayout(self)

        # Scrollable area for all the groups
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        layout = QVBoxLayout(scroll_widget)
        layout.setSpacing(12)

        # Title
        title = QLabel("Simple Gamepad")
        font = QFont()
        font.setPointSize(14)
        font.setBold(True)
        title.setFont(font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Map each button to an Anki action")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: gray; margin-bottom: 8px;")
        layout.addWidget(subtitle)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Button groups
        _add_button_group(layout, "Face Buttons", FACE_BUTTONS, self.combos)
        _add_button_group(layout, "D-Pad", DPAD_BUTTONS, self.combos)
        _add_button_group(layout, "Shoulders && Triggers", SHOULDER_BUTTONS, self.combos)
        _add_button_group(layout, "Other", OTHER_BUTTONS, self.combos)

        # --- Custom keyboard shortcuts ---
        custom_group = QGroupBox("Custom Actions (Keyboard Shortcuts)")
        custom_layout = QGridLayout(custom_group)
        custom_layout.setSpacing(8)

        hint = QLabel("Click a field, then press the key or combo you want:")
        hint.setStyleSheet("color: gray; font-size: 11px;")
        custom_layout.addWidget(hint, 0, 0, 1, 3)

        for i in range(1, NUM_CUSTOM_SLOTS + 1):
            slot_key = f"Custom {i}"
            lbl = QLabel(slot_key + ":")
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            field = ShortcutCaptureField()
            field.setMaximumWidth(180)

            clear_btn = QPushButton("Clear")
            clear_btn.setMaximumWidth(60)
            clear_btn.clicked.connect(lambda checked, f=field: f.set_shortcut(""))

            custom_layout.addWidget(lbl, i, 0)
            custom_layout.addWidget(field, i, 1)
            custom_layout.addWidget(clear_btn, i, 2)
            self.custom_fields[slot_key] = field

        layout.addWidget(custom_group)

        # --- Status label ---
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: gray; font-style: italic;")
        layout.addWidget(self.status_label)

        scroll.setWidget(scroll_widget)
        outer_layout.addWidget(scroll)

        # --- Save / Cancel (outside scroll area) ---
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        save_btn = QPushButton("Save")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._save_config)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        outer_layout.addLayout(btn_layout)

    def _load_config(self):
        config = mw.addonManager.getConfig(self.addon_dir)
        if config is None:
            return

        # Load button mappings
        for key, _label in ALL_BUTTON_KEYS:
            action = config.get(key, "Nothing")
            combo = self.combos.get(key)
            if combo is None:
                continue
            idx = combo.findText(action)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setCurrentIndex(0)

        # Load custom keyboard shortcuts
        keys_map = config.get("custom_keys", {})
        for key, field in self.custom_fields.items():
            field.set_shortcut(keys_map.get(key, ""))

    def _save_config(self):
        config = {}

        # Save button mappings
        for key, _label in ALL_BUTTON_KEYS:
            combo = self.combos.get(key)
            if combo:
                config[key] = combo.currentText()

        # Save custom keyboard shortcuts
        keys_map = {}
        for key, field in self.custom_fields.items():
            keys_map[key] = field.get_shortcut()
        config["custom_keys"] = keys_map

        mw.addonManager.writeConfig(self.addon_dir, config)
        tooltip("Simple Gamepad config saved! Changes take effect immediately.")
        self.accept()

    def set_status(self, text: str):
        self.status_label.setText(text)
