"""
mouse_control/controller.py
-----------------------------
Wraps PyAutoGUI to perform real mouse actions, and maps a normalized gaze
ratio (0..1, 0..1) coming from calibration.calibrator into absolute screen
coordinates with smoothing + a small dead-zone to suppress jitter.
"""

from __future__ import annotations

from typing import Optional, Tuple

import pyautogui

from config import config
from utils.logger import get_logger
from utils.smoothing import OneEuroFilter, clamp

logger = get_logger("mouse_control")

# Safety: don't let PyAutoGUI throw when the mouse hits a screen corner,
# but keep the fail-safe available (move mouse to a corner to abort).
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.0


class MouseController:
    def __init__(self):
        self.screen_w, self.screen_h = pyautogui.size()
        self._filter = OneEuroFilter(min_cutoff=1.0, beta=0.02)
        self._last_pos: Optional[Tuple[float, float]] = None
        self.enabled = False
        logger.info("MouseController ready. Screen size: %dx%d", self.screen_w, self.screen_h)

    # ------------------------------------------------------------------ #
    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        if not enabled:
            self._filter.reset()
            self._last_pos = None
        logger.info("Eye-control mouse movement %s", "ENABLED" if enabled else "DISABLED")

    # ------------------------------------------------------------------ #
    def move_to_gaze(self, mapped_x: float, mapped_y: float) -> Tuple[int, int]:
        """
        mapped_x, mapped_y: already-calibrated normalized screen position
        in [0, 1]. Applies sensitivity, smoothing and a dead-zone, then
        performs a real cursor move if enabled.
        """
        s = config.settings

        target_x = clamp(mapped_x, 0.0, 1.0) * self.screen_w
        target_y = clamp(mapped_y, 0.0, 1.0) * self.screen_h

        # Apply sensitivity as a gain around the screen center for finer/wider control
        cx, cy = self.screen_w / 2, self.screen_h / 2
        target_x = cx + (target_x - cx) * s.cursor_sensitivity
        target_y = cy + (target_y - cy) * s.cursor_sensitivity
        target_x = clamp(target_x, 0, self.screen_w - 1)
        target_y = clamp(target_y, 0, self.screen_h - 1)

        self._filter.min_cutoff = max(0.1, 1.5 - s.smoothing_factor)
        smooth_x, smooth_y = self._filter.update(target_x, target_y)

        final_x = int(smooth_x)
        final_y = int(smooth_y)

        if self._last_pos is not None:
            dx = final_x - self._last_pos[0]
            dy = final_y - self._last_pos[1]
            if abs(dx) < s.dead_zone_px and abs(dy) < s.dead_zone_px:
                return self._last_pos  # skip micro-jitter moves

        if self.enabled:
            try:
                pyautogui.moveTo(final_x, final_y, duration=0)
            except pyautogui.FailSafeException:
                logger.warning("PyAutoGUI fail-safe triggered (cursor hit screen corner).")
                self.set_enabled(False)

        self._last_pos = (final_x, final_y)
        return final_x, final_y

    # ------------------------------------------------------------------ #
    def left_click(self) -> None:
        if self.enabled:
            pyautogui.click(button="left")
        logger.debug("Left click")

    def right_click(self) -> None:
        if self.enabled:
            pyautogui.click(button="right")
        logger.debug("Right click")

    def double_click(self) -> None:
        if self.enabled:
            pyautogui.doubleClick()
        logger.debug("Double click")

    def scroll(self, amount: int) -> None:
        if self.enabled:
            pyautogui.scroll(amount)

    def drag_to(self, x: int, y: int, duration: float = 0.2) -> None:
        if self.enabled:
            pyautogui.dragTo(x, y, duration=duration)

    def current_position(self) -> Tuple[int, int]:
        return pyautogui.position()
