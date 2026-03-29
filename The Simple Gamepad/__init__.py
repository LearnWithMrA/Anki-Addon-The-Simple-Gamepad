"""
Simple Gamepad — A minimal Anki addon for gamepad/controller support.
Maps A, B, and D-pad buttons to configurable Anki actions.

Based on concepts from Contanki by Sam Bradshaw (MIT License).
https://github.com/roxgib/anki-contanki
"""

from aqt import mw
from .gamepad import SimpleGamepad

assert mw is not None

mw.simple_gamepad = SimpleGamepad(mw)  # type: ignore
