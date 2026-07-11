"""
tests/test_basic.py
---------------------
Unit tests for the pure-logic parts of EyePilot AI that don't require a
live webcam: blink/gesture detection state machine, calibration mapping
math, and the smoothing filters.

Run with:
    pytest tests/
"""

import sys
import time
from pathlib import Path

# Ensure the project root is importable when running `pytest` from anywhere
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # noqa: E402

from blink_detection.detector import BlinkDetector, GestureType  # noqa: E402
from calibration.calibrator import Calibrator, CalibrationPoint  # noqa: E402
from config import config  # noqa: E402
from utils.smoothing import ExponentialSmoother, OneEuroFilter, clamp  # noqa: E402


# --------------------------------------------------------------------------- #
# Blink detection
# --------------------------------------------------------------------------- #

def test_left_wink_triggers_left_blink():
    detector = BlinkDetector()
    s = config.settings
    t0 = time.time()

    # Both eyes open
    detector.update(0.35, 0.35, t0)
    # Left eye closes (right stays open) for a valid wink duration
    detector.update(0.10, 0.35, t0 + 0.01)
    mid_duration = (s.blink_min_duration + s.blink_max_duration) / 2
    events = detector.update(0.35, 0.35, t0 + 0.01 + mid_duration)

    gestures = [e.gesture for e in events]
    assert GestureType.LEFT_BLINK in gestures


def test_right_wink_triggers_right_blink():
    detector = BlinkDetector()
    s = config.settings
    t0 = time.time()

    detector.update(0.35, 0.35, t0)
    detector.update(0.35, 0.10, t0 + 0.01)
    mid_duration = (s.blink_min_duration + s.blink_max_duration) / 2
    events = detector.update(0.35, 0.35, t0 + 0.01 + mid_duration)

    gestures = [e.gesture for e in events]
    assert GestureType.RIGHT_BLINK in gestures


def test_both_eyes_short_hold_triggers_double_click():
    detector = BlinkDetector()
    s = config.settings
    t0 = time.time()

    detector.update(0.35, 0.35, t0)
    detector.update(0.10, 0.10, t0 + 0.01)  # both close
    hold = (s.double_click_min + s.double_click_window) / 2
    events = detector.update(0.35, 0.35, t0 + 0.01 + hold)  # both open again

    gestures = [e.gesture for e in events]
    assert GestureType.DOUBLE_CLICK in gestures
    assert GestureType.LEFT_BLINK not in gestures
    assert GestureType.RIGHT_BLINK not in gestures


def test_both_eyes_long_hold_triggers_recording_toggle():
    detector = BlinkDetector()
    s = config.settings
    t0 = time.time()

    detector.update(0.35, 0.35, t0)
    detector.update(0.10, 0.10, t0 + 0.01)  # both close
    events = detector.update(0.10, 0.10, t0 + 0.01 + s.recording_toggle_hold + 0.05)

    gestures = [e.gesture for e in events]
    assert GestureType.RECORDING_TOGGLE in gestures


def test_natural_full_blink_does_not_trigger_click():
    """A normal, brief full-face blink (both eyes close together very briefly)
    should not be misread as a left or right click."""
    detector = BlinkDetector()
    s = config.settings
    t0 = time.time()

    detector.update(0.35, 0.35, t0)
    detector.update(0.10, 0.10, t0 + 0.01)
    short_hold = s.double_click_min / 2  # shorter than the double-click window
    events = detector.update(0.35, 0.35, t0 + 0.01 + short_hold)

    gestures = [e.gesture for e in events]
    assert GestureType.LEFT_BLINK not in gestures
    assert GestureType.RIGHT_BLINK not in gestures
    assert GestureType.DOUBLE_CLICK not in gestures


# --------------------------------------------------------------------------- #
# Calibration mapping
# --------------------------------------------------------------------------- #

def test_calibration_maps_center_to_midpoint():
    cal = Calibrator()
    cal.reset()
    cal.samples = {
        CalibrationPoint.CENTER.value: (0.5, 0.5),
        CalibrationPoint.LEFT.value: (0.2, 0.5),
        CalibrationPoint.RIGHT.value: (0.8, 0.5),
        CalibrationPoint.UP.value: (0.5, 0.2),
        CalibrationPoint.DOWN.value: (0.5, 0.8),
    }
    cal.calibrated = True

    norm_x, norm_y = cal.map_gaze_to_screen(0.5, 0.5)
    assert abs(norm_x - 0.5) < 1e-6
    assert abs(norm_y - 0.5) < 1e-6


def test_calibration_maps_extremes():
    cal = Calibrator()
    cal.samples = {
        CalibrationPoint.CENTER.value: (0.5, 0.5),
        CalibrationPoint.LEFT.value: (0.2, 0.5),
        CalibrationPoint.RIGHT.value: (0.8, 0.5),
        CalibrationPoint.UP.value: (0.5, 0.2),
        CalibrationPoint.DOWN.value: (0.5, 0.8),
    }
    cal.calibrated = True

    left_x, _ = cal.map_gaze_to_screen(0.2, 0.5)
    right_x, _ = cal.map_gaze_to_screen(0.8, 0.5)
    assert left_x < 0.01
    assert right_x > 0.99


def test_calibration_uninitialized_uses_identity_clamped():
    cal = Calibrator()
    cal.reset()
    norm_x, norm_y = cal.map_gaze_to_screen(1.5, -0.5)
    assert norm_x == 1.0
    assert norm_y == 0.0


# --------------------------------------------------------------------------- #
# Smoothing filters
# --------------------------------------------------------------------------- #

def test_exponential_smoother_converges_towards_target():
    smoother = ExponentialSmoother(alpha=0.5)
    smoother.update(0.0, 0.0)
    for _ in range(50):
        x, y = smoother.update(10.0, 10.0)
    assert abs(x - 10.0) < 0.01
    assert abs(y - 10.0) < 0.01


def test_one_euro_filter_reduces_jitter():
    f = OneEuroFilter()
    values = [5.0, 5.2, 4.8, 5.1, 4.9, 5.0]
    outputs = [f.update(v, v)[0] for v in values]
    # Output variance should be lower than raw input variance (smoothing effect)
    raw_variance = sum((v - 5.0) ** 2 for v in values) / len(values)
    out_variance = sum((v - 5.0) ** 2 for v in outputs) / len(outputs)
    assert out_variance <= raw_variance


def test_clamp():
    assert clamp(5, 0, 10) == 5
    assert clamp(-5, 0, 10) == 0
    assert clamp(15, 0, 10) == 10


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
