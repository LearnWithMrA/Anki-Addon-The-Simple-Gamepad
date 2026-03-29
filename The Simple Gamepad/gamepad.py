"""
Simple Gamepad — main controller handler.

Creates a hidden AnkiWebView that runs the Gamepad API JavaScript,
receives button presses via bridgeCommand, and dispatches the
configured Anki action for each button.

Xbox / XInput standard button mapping:
  0=A, 1=B, 2=X, 3=Y, 4=LB, 5=RB, 6=LT, 7=RT,
  8=Back, 9=Start, 10=LS, 11=RS,
  12=DPad-Up, 13=DPad-Down, 14=DPad-Left, 15=DPad-Right

Some controllers report D-pad as axes instead of buttons.
We handle both cases.
"""

from __future__ import annotations

import os
from typing import Any, Callable

from aqt import gui_hooks, mw
from aqt.qt import QAction, qconnect
from aqt.utils import tooltip
from aqt.webview import AnkiWebView

from .actions import ACTION_LIST
from .config_dialog import SimpleGamepadConfig

assert mw is not None

# Addon directory name (for config read/write)
ADDON_DIR = os.path.basename(os.path.dirname(os.path.abspath(__file__)))

# Load the JS polling script
_js_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "controller.js")
with open(_js_path, "r", encoding="utf-8") as f:
    CONTROLLER_JS = f.read()


# ---------------------------------------------------------------------------
# Xbox / Standard Gamepad button index -> config key mapping
# https://w3c.github.io/gamepad/#remapping (Standard Gamepad layout)
# ---------------------------------------------------------------------------

BUTTON_INDEX_MAP: dict[int, str] = {
    0:  "button_a",
    1:  "button_b",
    2:  "button_x",
    3:  "button_y",
    4:  "left_shoulder",
    5:  "right_shoulder",
    6:  "left_trigger",
    7:  "right_trigger",
    8:  "options",
    9:  "menu",
    10: "left_thumbstick",
    11: "right_thumbstick",
    12: "dpad_up",
    13: "dpad_down",
    14: "dpad_left",
    15: "dpad_right",
}


class SimpleGamepad(AnkiWebView):
    """Hidden webview that polls the gamepad and dispatches actions."""

    connected: bool = False
    controller_name: str = ""

    # Track dpad-as-axes state to detect transitions
    _axis_dpad_state: dict[str, bool] = {
        "dpad_up": False,
        "dpad_down": False,
        "dpad_left": False,
        "dpad_right": False,
    }

    def __init__(self, parent):
        super().__init__(parent=parent)
        self.setFixedSize(0, 0)  # invisible

        # Hook into Anki's JS bridge
        gui_hooks.webview_did_receive_js_message.append(self._on_js_message)

        # Survive profile switches
        gui_hooks.profile_will_close.append(self._suspend)
        gui_hooks.profile_did_open.append(self._resume)

        # Menu entry for config
        self._menu_action = QAction("Simple Gamepad Settings…", mw)
        qconnect(self._menu_action.triggered, self._open_config)
        mw.form.menuTools.addAction(self._menu_action)

        # Also register as the addon's config action (gear icon)
        mw.addonManager.setConfigAction(ADDON_DIR, self._open_config)

        # Start the JS
        self._resume()

    # ------------------------------------------------------------------
    # JS lifecycle
    # ------------------------------------------------------------------

    def _suspend(self):
        self.stdHtml("")

    def _resume(self):
        self.stdHtml(
            f'<script type="text/javascript">\n{CONTROLLER_JS}\n</script>'
        )

    # ------------------------------------------------------------------
    # Config
    # ------------------------------------------------------------------

    def _get_config(self) -> dict:
        config = mw.addonManager.getConfig(ADDON_DIR)
        if config is None:
            config = {
                "button_a": "Flip Card",
                "button_b": "Undo",
                "dpad_up": "Good",
                "dpad_down": "Again",
                "dpad_left": "Hard",
                "dpad_right": "Easy",
            }
        return config

    def _open_config(self):
        dlg = SimpleGamepadConfig(mw, ADDON_DIR)
        if self.connected:
            dlg.set_status(f"Controller: {self.controller_name}")
        else:
            dlg.set_status("No controller detected")
        dlg.exec()

    # ------------------------------------------------------------------
    # Bridge message handler
    # ------------------------------------------------------------------

    def _on_js_message(
        self, handled: tuple[bool, Any], message: str, _context
    ) -> tuple[bool, Any]:
        if not message.startswith("sgp::"):
            return handled

        parts = message.split("::")
        cmd = parts[1] if len(parts) > 1 else ""

        if cmd == "ready":
            pass  # JS initialised OK

        elif cmd == "connected":
            con_id = parts[2] if len(parts) > 2 else "Unknown"
            num_buttons = parts[3] if len(parts) > 3 else "?"
            num_axes = parts[4] if len(parts) > 4 else "?"
            self.connected = True
            self.controller_name = con_id
            tooltip(f"Gamepad connected: {con_id}")

        elif cmd == "disconnected":
            self.connected = False
            self.controller_name = ""
            self._axis_dpad_state = {k: False for k in self._axis_dpad_state}
            tooltip("Gamepad disconnected")

        elif cmd == "button":
            try:
                btn_index = int(parts[2])
            except (IndexError, ValueError):
                return (True, None)
            self._handle_button(btn_index)

        elif cmd == "axes":
            try:
                axes_str = parts[2]
                axes = [float(v) for v in axes_str.split(",")]
            except (IndexError, ValueError):
                return (True, None)
            self._handle_axes_dpad(axes)

        return (True, None)

    # ------------------------------------------------------------------
    # Action dispatch
    # ------------------------------------------------------------------

    def _handle_button(self, btn_index: int):
        """Dispatch the configured action for a button press."""
        config_key = BUTTON_INDEX_MAP.get(btn_index)
        if config_key is None:
            return  # unmapped button, ignore

        config = self._get_config()
        action_name = config.get(config_key, "Nothing")
        self._execute_action(action_name)

    def _handle_axes_dpad(self, axes: list[float]):
        """
        Handle D-pad reported as axes rather than buttons.
        On many Xbox-compatible controllers, axes[6]=dpad horizontal
        and axes[7]=dpad vertical. On simpler ones it may be axes[0]/[1].
        We check both and fire on transition from neutral to pressed.
        """
        THRESHOLD = 0.5
        dpad_signals: dict[str, bool] = {
            "dpad_up": False,
            "dpad_down": False,
            "dpad_left": False,
            "dpad_right": False,
        }

        # Check axes 6,7 (standard xinput dpad)
        if len(axes) > 7:
            h, v = axes[6], axes[7]
            if h < -THRESHOLD:
                dpad_signals["dpad_left"] = True
            elif h > THRESHOLD:
                dpad_signals["dpad_right"] = True
            if v < -THRESHOLD:
                dpad_signals["dpad_up"] = True
            elif v > THRESHOLD:
                dpad_signals["dpad_down"] = True

        # Also check axes 0,1 for controllers with fewer axes that
        # report dpad there (only if axes 6,7 aren't giving us signal)
        if not any(dpad_signals.values()) and len(axes) >= 2:
            # Only treat as dpad if the value is exactly ±1 (dpad-like)
            # to avoid false triggers from analog sticks
            h, v = axes[0], axes[1]
            if abs(abs(h) - 1.0) < 0.01:
                if h < 0:
                    dpad_signals["dpad_left"] = True
                else:
                    dpad_signals["dpad_right"] = True
            if abs(abs(v) - 1.0) < 0.01:
                if v < 0:
                    dpad_signals["dpad_up"] = True
                else:
                    dpad_signals["dpad_down"] = True

        # Fire actions on press (transition from not-pressed to pressed)
        config = self._get_config()
        for key in dpad_signals:
            now_pressed = dpad_signals[key]
            was_pressed = self._axis_dpad_state.get(key, False)
            if now_pressed and not was_pressed:
                action_name = config.get(key, "Nothing")
                self._execute_action(action_name)
            self._axis_dpad_state[key] = now_pressed

    def _execute_action(self, action_name: str):
        """Look up and execute an action by name."""
        if not action_name or action_name == "Nothing":
            return
        func = ACTION_LIST.get(action_name)
        if func is None:
            tooltip(f"Simple Gamepad: unknown action '{action_name}'")
            return
        try:
            func()
        except Exception as e:
            tooltip(f"Simple Gamepad error: {e}")
