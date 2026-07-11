"""
gui/worker.py
--------------
QThread-based worker that owns the camera capture loop and runs, every
frame:

    frame -> EyeTracker.process -> estimate_gaze -> BlinkDetector.update
          -> (optional) Calibrator.map_gaze_to_screen -> MouseController

Running this on a background thread keeps the Qt GUI thread free to repaint
smoothly. Results are published back to the GUI via Qt signals.
"""

from __future__ import annotations

import time
from typing import Optional

import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from blink_detection.detector import BlinkDetector, GestureType
from calibration.calibrator import Calibrator, CalibrationPoint
from config import config
from eye_tracking.tracker import EyeTracker
from mouse_control.controller import MouseController
from screen_recording.recorder import ScreenRecorder
from statistics.stats_tracker import StatisticsTracker
from utils.logger import get_logger

logger = get_logger("gui.worker")


class EyePilotWorker(QThread):
    frame_ready = pyqtSignal(np.ndarray)          # BGR frame (with overlays) for preview
    gaze_status = pyqtSignal(bool, float, float)   # found, gaze_x, gaze_y
    gesture_fired = pyqtSignal(str)                # gesture name, e.g. "LEFT_BLINK"
    fps_updated = pyqtSignal(float)
    error_occurred = pyqtSignal(str)
    calibration_sample = pyqtSignal(float, float)  # raw gaze sample during calibration capture
    both_eyes_hold = pyqtSignal(float)             # seconds both eyes currently closed

    def __init__(self, mouse: MouseController, recorder: ScreenRecorder,
                 stats: StatisticsTracker, calibrator: Calibrator):
        super().__init__()
        self.mouse = mouse
        self.recorder = recorder
        self.stats = stats
        self.calibrator = calibrator

        self._tracker: Optional[EyeTracker] = None
        self._blink_detector = BlinkDetector()

        self._running = False
        self._camera_active = False
        self._eye_control_enabled = False
        self._capturing_calibration_point = False

        self._cap: Optional[cv2.VideoCapture] = None

    # ------------------------------------------------------------------ #
    def set_camera_active(self, active: bool) -> None:
        self._camera_active = active

    def set_eye_control_enabled(self, enabled: bool) -> None:
        self._eye_control_enabled = enabled
        self.mouse.set_enabled(enabled)

    def set_calibration_capturing(self, capturing: bool) -> None:
        self._capturing_calibration_point = capturing

    def stop(self) -> None:
        self._running = False

    # ------------------------------------------------------------------ #
    def run(self) -> None:
        self._running = True
        try:
            self._tracker = EyeTracker()
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"Failed to initialize eye tracker: {exc}")
            return

        s = config.settings
        self._cap = cv2.VideoCapture(s.camera_index)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, s.camera_width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, s.camera_height)

        if not self._cap.isOpened():
            self.error_occurred.emit(f"Could not open camera index {s.camera_index}.")
            return

        logger.info("Worker loop started (camera index %d)", s.camera_index)

        last_fps_emit = time.time()

        while self._running:
            if not self._camera_active:
                time.sleep(0.05)
                continue

            ok, frame = self._cap.read()
            if not ok or frame is None:
                continue

            frame = cv2.flip(frame, 1)  # mirror for intuitive control
            now = time.time()

            landmarks = self._tracker.process(frame)
            gaze = self._tracker.estimate_gaze(landmarks)

            display_frame = frame
            if config.settings.show_landmarks:
                display_frame = self._tracker.draw_landmarks(frame, landmarks, gaze)

            self.gaze_status.emit(gaze.found, gaze.gaze_x, gaze.gaze_y)

            if gaze.found:
                if self._capturing_calibration_point:
                    self.calibration_sample.emit(gaze.gaze_x, gaze.gaze_y)

                events = self._blink_detector.update(gaze.left_ear, gaze.right_ear, now)
                self.both_eyes_hold.emit(self._blink_detector.both_eyes_closed_duration)

                for event in events:
                    self._handle_gesture(event.gesture)

                if self._eye_control_enabled and not self._capturing_calibration_point:
                    norm_x, norm_y = self.calibrator.map_gaze_to_screen(gaze.gaze_x, gaze.gaze_y)
                    self.mouse.move_to_gaze(norm_x, norm_y)

            self.stats.record_frame()
            self.frame_ready.emit(display_frame)

            if now - last_fps_emit > 0.5:
                self.fps_updated.emit(self.stats.average_fps)
                last_fps_emit = now

        self._cleanup()

    # ------------------------------------------------------------------ #
    def _handle_gesture(self, gesture: GestureType) -> None:
        if gesture == GestureType.LEFT_BLINK:
            self.mouse.left_click()
            self.stats.record_left_click()
            self.gesture_fired.emit("LEFT_BLINK")
        elif gesture == GestureType.RIGHT_BLINK:
            self.mouse.right_click()
            self.stats.record_right_click()
            self.gesture_fired.emit("RIGHT_BLINK")
        elif gesture == GestureType.DOUBLE_CLICK:
            self.mouse.double_click()
            self.stats.record_double_click()
            self.gesture_fired.emit("DOUBLE_CLICK")
        elif gesture == GestureType.RECORDING_TOGGLE:
            if self.recorder.is_recording:
                duration = self.recorder.elapsed_seconds
                self.recorder.stop()
                self.stats.record_recording_session(duration)
            else:
                self.recorder.start()
            self.gesture_fired.emit("RECORDING_TOGGLE")

    # ------------------------------------------------------------------ #
    def _cleanup(self) -> None:
        if self._cap is not None:
            self._cap.release()
        if self._tracker is not None:
            self._tracker.close()
        logger.info("Worker loop stopped and resources released.")
