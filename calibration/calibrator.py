"""
calibration/calibrator.py
---------------------------
5-point calibration: CENTER, LEFT, RIGHT, UP, DOWN.

For each point the user fixates on a marker for a short window while raw
gaze ratios (from eye_tracking.EyeTracker.estimate_gaze) are sampled and
averaged. The resulting five (gaze_x, gaze_y) samples define a per-user
mapping from raw gaze-ratio space to normalized screen space [0,1]x[0,1],
via simple linear min/max scaling anchored at the CENTER sample.

This is intentionally a lightweight linear model (not a full polynomial
regression) so it is fast, explainable and robust with only 5 points -
sufficient for cursor navigation, which is the project's goal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

from config import config
from utils.logger import get_logger
from utils.smoothing import clamp

logger = get_logger("calibration")


class CalibrationPoint(Enum):
    CENTER = "center"
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"


CALIBRATION_ORDER = [
    CalibrationPoint.CENTER,
    CalibrationPoint.LEFT,
    CalibrationPoint.RIGHT,
    CalibrationPoint.UP,
    CalibrationPoint.DOWN,
]

# Bumped whenever the underlying gaze-signal computation changes (e.g. the
# head+eye blend introduced in tracker.py) so that old calibration.json
# files using a different signal scale are safely ignored instead of
# silently producing a badly-scaled, jittery cursor mapping.
CALIBRATION_SCHEMA_VERSION = 2

# Where on screen each calibration point's target marker is displayed
# (normalized screen position, used by the GUI to draw the dot).
SCREEN_TARGETS: Dict[CalibrationPoint, Tuple[float, float]] = {
    CalibrationPoint.CENTER: (0.5, 0.5),
    CalibrationPoint.LEFT: (0.05, 0.5),
    CalibrationPoint.RIGHT: (0.95, 0.5),
    CalibrationPoint.UP: (0.5, 0.05),
    CalibrationPoint.DOWN: (0.5, 0.95),
}


@dataclass
class Calibrator:
    samples: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    _buffer: List[Tuple[float, float]] = field(default_factory=list)
    calibrated: bool = False

    def __post_init__(self):
        self.load()

    # ------------------------------------------------------------------ #
    def begin_point_capture(self) -> None:
        self._buffer = []

    def add_sample(self, gaze_x: float, gaze_y: float) -> None:
        self._buffer.append((gaze_x, gaze_y))

    def finish_point_capture(self, point: CalibrationPoint) -> Optional[Tuple[float, float]]:
        if not self._buffer:
            logger.warning("No samples captured for calibration point %s", point.value)
            return None
        avg_x = sum(p[0] for p in self._buffer) / len(self._buffer)
        avg_y = sum(p[1] for p in self._buffer) / len(self._buffer)
        self.samples[point.value] = (avg_x, avg_y)
        self._buffer = []
        logger.info("Calibration point %s captured: (%.4f, %.4f)", point.value, avg_x, avg_y)
        return avg_x, avg_y

    # ------------------------------------------------------------------ #
    def finalize(self) -> bool:
        required = {p.value for p in CALIBRATION_ORDER}
        if not required.issubset(self.samples.keys()):
            missing = required - self.samples.keys()
            logger.warning("Cannot finalize calibration, missing points: %s", missing)
            return False
        self.calibrated = True
        self.save()
        logger.info("Calibration finalized and saved.")
        return True

    def reset(self) -> None:
        self.samples = {}
        self._buffer = []
        self.calibrated = False

    # ------------------------------------------------------------------ #
    def map_gaze_to_screen(self, gaze_x: float, gaze_y: float) -> Tuple[float, float]:
        """
        Maps a raw gaze ratio to a normalized [0,1] screen coordinate using
        the calibrated LEFT/RIGHT bounds for X and UP/DOWN bounds for Y,
        anchored at CENTER. Falls back to identity mapping if not calibrated.
        """
        if not self.calibrated:
            return clamp(gaze_x, 0.0, 1.0), clamp(gaze_y, 0.0, 1.0)

        cx, cy = self.samples[CalibrationPoint.CENTER.value]
        lx, _ = self.samples[CalibrationPoint.LEFT.value]
        rx, _ = self.samples[CalibrationPoint.RIGHT.value]
        _, uy = self.samples[CalibrationPoint.UP.value]
        _, dy = self.samples[CalibrationPoint.DOWN.value]

        # X axis: lx..rx maps to 0..1 (guard against degenerate/reversed calibration)
        if abs(rx - lx) < 1e-6:
            norm_x = 0.5
        else:
            norm_x = (gaze_x - lx) / (rx - lx)

        # Y axis: uy..dy maps to 0..1
        if abs(dy - uy) < 1e-6:
            norm_y = 0.5
        else:
            norm_y = (gaze_y - uy) / (dy - uy)

        return clamp(norm_x, 0.0, 1.0), clamp(norm_y, 0.0, 1.0)

    # ------------------------------------------------------------------ #
    def save(self) -> None:
        config.save_calibration({
            "samples": self.samples,
            "calibrated": self.calibrated,
            "schema_version": CALIBRATION_SCHEMA_VERSION,
        })

    def load(self) -> None:
        data = config.load_calibration()
        if data and data.get("schema_version") == CALIBRATION_SCHEMA_VERSION:
            self.samples = data.get("samples", {})
            self.calibrated = data.get("calibrated", False)
            if self.calibrated:
                logger.info("Loaded existing calibration from disk.")
        elif data:
            logger.warning(
                "Ignoring calibration.json from an older schema version "
                "(gaze-signal computation changed) - please recalibrate."
            )
