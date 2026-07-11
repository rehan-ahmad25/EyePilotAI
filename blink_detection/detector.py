"""
blink_detection/detector.py
----------------------------
Turns per-frame left/right eye-aspect-ratio (EAR) values into discrete
gesture events:

* LEFT_BLINK           -> left mouse click
* RIGHT_BLINK          -> right mouse click
* DOUBLE_CLICK         -> both eyes closed together for 0.5-0.8s
* RECORDING_TOGGLE     -> both eyes closed continuously for >= 5s

Design notes
------------
A naive per-frame EAR threshold is noisy (natural, involuntary blinks last
~0.1-0.4s and happen on both eyes near-simultaneously; deliberate single-eye
"winks" are what should map to clicks). This detector uses a small state
machine per eye plus a combined "both-closed" timer to:

1. Debounce short natural double-blinks using `blink_cooldown`.
2. Distinguish a short "both-eyes-closed" gesture (double click) from a
   sustained one (recording toggle) using two duration thresholds.
3. Require a minimum closed duration (`blink_min_duration`) before counting
   a wink, to reject camera/detection noise.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum, auto
from typing import List, Optional

from config import config
from utils.logger import get_logger

logger = get_logger("blink_detection")


class GestureType(Enum):
    LEFT_BLINK = auto()
    RIGHT_BLINK = auto()
    DOUBLE_CLICK = auto()
    RECORDING_TOGGLE = auto()


@dataclass
class BlinkEvent:
    gesture: GestureType
    timestamp: float
    duration: float = 0.0


class _EyeState:
    """Tracks open/closed state + timing for a single eye."""

    def __init__(self):
        self.closed = False
        self.closed_since: Optional[float] = None

    def update(self, is_closed: bool, now: float) -> Optional[float]:
        """
        Returns the closed-duration (seconds) at the moment the eye
        transitions from closed -> open, otherwise None.
        """
        if is_closed and not self.closed:
            self.closed = True
            self.closed_since = now
            return None
        if not is_closed and self.closed:
            self.closed = False
            duration = now - self.closed_since if self.closed_since else 0.0
            self.closed_since = None
            return duration
        return None


class BlinkDetector:
    def __init__(self):
        self._left = _EyeState()
        self._right = _EyeState()

        self._both_closed_since: Optional[float] = None
        self._recording_toggle_fired = False

        self._last_left_blink_time = 0.0
        self._last_right_blink_time = 0.0
        self._last_double_click_time = 0.0

    # ------------------------------------------------------------------ #
    def reset(self) -> None:
        self.__init__()

    # ------------------------------------------------------------------ #
    def update(self, left_ear: float, right_ear: float, timestamp: Optional[float] = None) -> List[BlinkEvent]:
        """
        Feed the latest per-eye EAR values in. Returns zero or more
        BlinkEvent objects generated this frame.
        """
        now = timestamp if timestamp is not None else time.time()
        events: List[BlinkEvent] = []
        s = config.settings

        left_closed = left_ear < s.ear_threshold
        right_closed = right_ear < s.ear_threshold
        both_closed = left_closed and right_closed

        # --- sustained both-eyes-closed gestures (double click / recording) ---
        if both_closed:
            if self._both_closed_since is None:
                self._both_closed_since = now
                self._recording_toggle_fired = False
            held = now - self._both_closed_since

            if held >= s.recording_toggle_hold and not self._recording_toggle_fired:
                events.append(BlinkEvent(GestureType.RECORDING_TOGGLE, now, held))
                self._recording_toggle_fired = True
                logger.info("Gesture: RECORDING_TOGGLE (held %.2fs)", held)
        else:
            if self._both_closed_since is not None:
                held = now - self._both_closed_since
                if (
                    not self._recording_toggle_fired
                    and s.double_click_min <= held <= s.double_click_window
                    and (now - self._last_double_click_time) > s.blink_cooldown
                ):
                    events.append(BlinkEvent(GestureType.DOUBLE_CLICK, now, held))
                    self._last_double_click_time = now
                    logger.info("Gesture: DOUBLE_CLICK (held %.2fs)", held)
            self._both_closed_since = None
            self._recording_toggle_fired = False

        # --- single-eye winks -> clicks (only when the *other* eye stays open,
        #     so a natural full-face blink never triggers a click) ---
        left_duration = self._left.update(left_closed and not right_closed, now)
        right_duration = self._right.update(right_closed and not left_closed, now)

        if left_duration is not None:
            if (
                s.blink_min_duration <= left_duration <= s.blink_max_duration
                and (now - self._last_left_blink_time) > s.blink_cooldown
            ):
                events.append(BlinkEvent(GestureType.LEFT_BLINK, now, left_duration))
                self._last_left_blink_time = now
                logger.debug("Gesture: LEFT_BLINK (%.2fs)", left_duration)

        if right_duration is not None:
            if (
                s.blink_min_duration <= right_duration <= s.blink_max_duration
                and (now - self._last_right_blink_time) > s.blink_cooldown
            ):
                events.append(BlinkEvent(GestureType.RIGHT_BLINK, now, right_duration))
                self._last_right_blink_time = now
                logger.debug("Gesture: RIGHT_BLINK (%.2fs)", right_duration)

        return events

    # ------------------------------------------------------------------ #
    @property
    def both_eyes_closed_duration(self) -> float:
        """How long both eyes have been continuously closed right now (0 if open)."""
        if self._both_closed_since is None:
            return 0.0
        return time.time() - self._both_closed_since
