"""
Maps action names to Anki functions.
Simplified from Contanki by Sam Bradshaw (MIT License).
"""

from __future__ import annotations
from functools import partial
from typing import Any, Callable

from aqt import mw
from aqt.qt import Qt, QCoreApplication
from aqt.qt import QKeyEvent as QKE
from aqt.utils import tooltip, current_window

assert mw is not None

NoMod = Qt.KeyboardModifier.NoModifier


def _pass():
    pass


def key_press(key, mod=NoMod):
    """Simulates a key press and release."""
    focus = mw.app.focusObject()
    if focus:
        QCoreApplication.sendEvent(focus, QKE(QKE.Type.KeyPress, key, mod))
        QCoreApplication.sendEvent(focus, QKE(QKE.Type.KeyRelease, key, mod))


def undo():
    if mw.undo_actions_info().can_undo:
        mw.undo()
    else:
        tooltip("Nothing to undo")


def redo():
    if mw.undo_actions_info().can_redo:
        mw.redo()
    else:
        tooltip("Nothing to redo")


def flip_card():
    if mw.state == "review":
        mw.reviewer.onEnterKey()


def on_enter():
    if mw.state == "review":
        mw.reviewer.onEnterKey()
    else:
        key_press(Qt.Key.Key_Return)


def answer_again():
    if mw.state == "review" and mw.reviewer.state == "answer":
        mw.reviewer._answerCard(1)
    else:
        tooltip("Show answer first")


def answer_hard():
    if mw.state == "review" and mw.reviewer.state == "answer":
        mw.reviewer._answerCard(2)
    else:
        tooltip("Show answer first")


def answer_good():
    if mw.state == "review" and mw.reviewer.state == "answer":
        mw.reviewer._answerCard(3)
    else:
        tooltip("Show answer first")


def answer_easy():
    if mw.state == "review" and mw.reviewer.state == "answer":
        mw.reviewer._answerCard(4)
    else:
        tooltip("Show answer first")


def toggle_fullscreen():
    window = current_window()
    if window is None:
        return
    window = window.window()
    if window is None:
        return
    if window.isFullScreen():
        window.showNormal()
    else:
        window.showFullScreen()


def suspend_card():
    if mw.state == "review":
        mw.reviewer.suspend_current_card()


def bury_card():
    if mw.state == "review":
        mw.reviewer.bury_current_card()


def replay_audio():
    if mw.state == "review":
        mw.reviewer.replayAudio()


def mark_note():
    if mw.state == "review":
        mw.reviewer.toggle_mark_on_current_note()


def deck_options():
    """Open deck options for the current context."""
    from aqt.deckoptions import display_options_for_deck_id
    from anki.decks import DeckId
    if mw.state == "review":
        mw.reviewer.onOptions()
    elif mw.state == "overview" and mw.col:
        display_options_for_deck_id(mw.col.decks.get_current_id())
    else:
        mw.onPrefs()


def suspend_note():
    if mw.state == "review":
        mw.reviewer.suspend_current_note()


def bury_note():
    if mw.state == "review":
        mw.reviewer.bury_current_note()


def delete_note():
    if mw.state == "review":
        mw.reviewer.delete_current_note()


def pause_audio():
    if mw.state == "review":
        mw.reviewer.on_pause_audio()


def run_custom_key(slot: int):
    """Simulate a keyboard shortcut defined in the config."""
    import os
    addon_dir = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    config = mw.addonManager.getConfig(addon_dir)
    if config is None:
        tooltip("Simple Gamepad: could not read config")
        return
    keys_map = config.get("custom_keys", {})
    key_name = f"Custom {slot}"
    shortcut = keys_map.get(key_name, "").strip()
    if not shortcut:
        tooltip(f"{key_name} has no key assigned — set it in the config")
        return

    # Parse the shortcut string into a Qt key + modifiers
    # Supports: "r", "p", "F1", "Ctrl+R", "Ctrl+Shift+R", etc.
    from aqt.qt import QKeySequence
    seq = QKeySequence(shortcut)
    if seq.count() == 0:
        tooltip(f"{key_name}: invalid shortcut '{shortcut}'")
        return
    try:
        combo = seq[0]
        qt_key = combo.key()
        qt_mod = combo.keyboardModifiers()
    except Exception:
        # Fallback for older Qt
        qt_key = seq[0]
        qt_mod = Qt.KeyboardModifier.NoModifier

    key_press(qt_key, qt_mod)


NUM_CUSTOM_SLOTS = 4


# ---------------------------------------------------------------------------
# Action registry: name -> callable
# ---------------------------------------------------------------------------

ACTION_LIST: dict[str, Callable[[], Any]] = {
    "Nothing":          _pass,
    "Flip Card":        flip_card,
    "Again":            answer_again,
    "Hard":             answer_hard,
    "Good":             answer_good,
    "Easy":             answer_easy,
    "Undo":             undo,
    "Redo":             redo,
    "Replay Audio":     replay_audio,
    "Pause Audio":      pause_audio,
    "Suspend Card":     suspend_card,
    "Suspend Note":     suspend_note,
    "Bury Card":        bury_card,
    "Bury Note":        bury_note,
    "Delete Note":      delete_note,
    "Mark Note":        mark_note,
    "Fullscreen":       toggle_fullscreen,
    "Options":           deck_options,
    "Preferences":       mw.onPrefs,
    "Sync":             mw.onSync,
    "Enter":            on_enter,
    "Go to Main Screen": partial(mw.moveToState, "deckBrowser"),
    "Go to Overview":    partial(mw.moveToState, "overview"),
    "Go to Review":      partial(mw.moveToState, "review"),
    "Edit Note":         mw.onEditCurrent,
    "Add Notes":         mw.onAddCard,
    "Open Browser":      mw.onBrowse,
    "Open Statistics":   mw.onStats,
}

# Add custom keyboard shortcut slots to the action list
for _i in range(1, NUM_CUSTOM_SLOTS + 1):
    ACTION_LIST[f"Custom {_i}"] = partial(run_custom_key, _i)

# Sorted list for the config dropdowns (with "Nothing" first)
ACTION_NAMES: list[str] = ["Nothing"] + sorted(
    [k for k in ACTION_LIST if k != "Nothing"]
)
