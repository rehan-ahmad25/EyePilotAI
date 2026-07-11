"""
config.py
---------
Central configuration for EyePilot AI.

Handles default runtime settings, persistence of user settings/calibration
to a JSON file in the user's home directory, and exposes a single Config
object that every module reads from / writes to.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict


APP_NAME = "EyePilotAI"
APP_VERSION = "1.0.0"

# Root of the project (folder containing this file)
BASE_DIR = Path(__file__).resolve().parent

# Where user-writable data (settings, calibration, logs, recordings) lives.
# Defaults to a folder inside the project, but can be overridden by the user
# via Settings -> Recording folder.
DATA_DIR = BASE_DIR
LOGS_DIR = DATA_DIR / "logs"
RECORDINGS_DIR = DATA_DIR / "recordings"
MODELS_DIR = DATA_DIR / "models"
ASSETS_DIR = DATA_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"

SETTINGS_FILE = DATA_DIR / "settings.json"
CALIBRATION_FILE = DATA_DIR / "calibration.json"

for _d in (LOGS_DIR, RECORDINGS_DIR, MODELS_DIR, ASSETS_DIR, ICONS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


@dataclass
class Settings:
    """User-tunable runtime settings. Persisted to settings.json."""

    # Camera
    camera_index: int = 0
    camera_width: int = 640
    camera_height: int = 480

    # Cursor behaviour
    cursor_speed: float = 1.0          # multiplier applied to raw gaze delta
    cursor_sensitivity: float = 1.0    # gain applied when mapping gaze -> screen
    smoothing_factor: float = 0.4      # 0..1, higher = smoother/slower cursor
    dead_zone_px: int = 4              # ignore jitter smaller than this many px

    # Gaze-signal composition. Pure iris-in-eye-socket tracking has a very
    # small natural range (the iris only shifts a few pixels within the eye
    # socket), so calibration ends up amplifying tiny landmark noise into
    # wild cursor jitter. Blending in head/face position (which has a much
    # larger, more stable range of motion from a normal webcam) fixes this;
    # head_influence is the blend weight given to head position vs. pure
    # eye-iris position when computing the combined gaze ratio each frame.
    head_influence: float = 0.65       # 0 = pure eye gaze, 1 = pure head position
    gaze_smoothing: float = 0.5        # EMA smoothing applied to the raw gaze ratio, pre-calibration

    # Blink timing (seconds)
    blink_min_duration: float = 0.09      # minimum closed-time to count as an intentional blink
    blink_max_duration: float = 0.45      # above this it's treated as "eyes closed", not a blink
    double_click_window: float = 0.8      # both-eyes-closed between 0.5-0.8s => double click
    double_click_min: float = 0.5
    recording_toggle_hold: float = 5.0    # both eyes closed this long => start/stop recording
    ear_threshold: float = 0.21           # eye-aspect-ratio below this = eye considered closed
    blink_cooldown: float = 0.25          # minimum gap between two registered blinks

    # Recording
    recording_folder: str = str(RECORDINGS_DIR)
    recording_fps: int = 20
    recording_codec: str = "mp4v"

    # Misc
    show_landmarks: bool = True
    theme: str = "dark"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Settings":
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)


class Config:
    """
    Loads/saves Settings to disk and provides a single shared instance
    used throughout the application.
    """

    def __init__(self) -> None:
        self.settings: Settings = self._load_settings()

    # ------------------------------------------------------------------ #
    def _load_settings(self) -> Settings:
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return Settings.from_dict(data)
            except (json.JSONDecodeError, OSError):
                pass
        return Settings()

    def save(self) -> None:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.settings.to_dict(), f, indent=4)

    def update(self, **kwargs) -> None:
        for key, value in kwargs.items():
            if hasattr(self.settings, key):
                setattr(self.settings, key, value)
        self.save()

    # ------------------------------------------------------------------ #
    @staticmethod
    def load_calibration() -> Dict[str, Any] | None:
        if CALIBRATION_FILE.exists():
            try:
                with open(CALIBRATION_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                return None
        return None

    @staticmethod
    def save_calibration(data: Dict[str, Any]) -> None:
        with open(CALIBRATION_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)


# Shared singleton used across the app
config = Config()
