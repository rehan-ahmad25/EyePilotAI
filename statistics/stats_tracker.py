"""
statistics/stats_tracker.py
------------------------------
Tracks session-level metrics shown in the GUI's statistics panel:
total blinks, left/right/double clicks, recording duration, and a
rolling average FPS.

Note: this local package is named "statistics" (per the required project
layout) which shadows the Python standard-library `statistics` module for
any code running inside this project. Nothing in this codebase imports the
stdlib module, so this is safe, but keep it in mind if you extend the app.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from collections import deque
from typing import Deque


@dataclass
class SessionStats:
    total_blinks: int = 0
    left_clicks: int = 0
    right_clicks: int = 0
    double_clicks: int = 0
    recordings_made: int = 0
    total_recording_seconds: float = 0.0
    session_start: float = field(default_factory=time.time)

    @property
    def session_duration(self) -> float:
        return time.time() - self.session_start

    def as_dict(self) -> dict:
        return {
            "Total Blinks": self.total_blinks,
            "Left Clicks": self.left_clicks,
            "Right Clicks": self.right_clicks,
            "Double Clicks": self.double_clicks,
            "Recordings Made": self.recordings_made,
            "Total Recording Time (s)": round(self.total_recording_seconds, 1),
            "Session Duration (s)": round(self.session_duration, 1),
        }


class StatisticsTracker:
    """Accumulates counters + a rolling FPS average over a sliding window."""

    def __init__(self, fps_window: int = 60):
        self.stats = SessionStats()
        self._frame_times: Deque[float] = deque(maxlen=fps_window)

    # ------------------------------------------------------------------ #
    def record_frame(self) -> None:
        self._frame_times.append(time.time())

    @property
    def average_fps(self) -> float:
        if len(self._frame_times) < 2:
            return 0.0
        span = self._frame_times[-1] - self._frame_times[0]
        if span <= 0:
            return 0.0
        return (len(self._frame_times) - 1) / span

    # ------------------------------------------------------------------ #
    def record_left_click(self) -> None:
        self.stats.left_clicks += 1
        self.stats.total_blinks += 1

    def record_right_click(self) -> None:
        self.stats.right_clicks += 1
        self.stats.total_blinks += 1

    def record_double_click(self) -> None:
        self.stats.double_clicks += 1
        self.stats.total_blinks += 1

    def record_recording_session(self, duration_seconds: float) -> None:
        self.stats.recordings_made += 1
        self.stats.total_recording_seconds += max(duration_seconds, 0.0)

    def reset(self) -> None:
        self.stats = SessionStats()
        self._frame_times.clear()
