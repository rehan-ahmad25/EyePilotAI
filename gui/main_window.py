"""
gui/main_window.py
--------------------
The main application window: live webcam preview with eye-landmark overlay,
control buttons, status indicators, and a statistics panel.
"""

from __future__ import annotations

import cv2
import numpy as np
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap, QCloseEvent
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QGridLayout, QGroupBox, QStatusBar, QMessageBox, QFrame, QSizePolicy,
)

from calibration.calibrator import Calibrator
from config import config, APP_NAME, APP_VERSION
from gui.dialogs import SettingsDialog, CalibrationDialog
from gui.worker import EyePilotWorker
from mouse_control.controller import MouseController
from screen_recording.recorder import ScreenRecorder
from statistics.stats_tracker import StatisticsTracker
from utils.logger import get_logger

logger = get_logger("gui.main_window")

DARK_STYLESHEET = """
QMainWindow, QDialog { background-color: #14161c; color: #e6e6e6; }
QWidget { background-color: #14161c; color: #e6e6e6; font-family: 'Segoe UI', sans-serif; }
QGroupBox {
    border: 1px solid #2a2d36; border-radius: 8px; margin-top: 10px;
    padding: 10px; font-weight: 600;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #00e5a0; }
QPushButton {
    background-color: #1e212b; border: 1px solid #2f3340; border-radius: 6px;
    padding: 8px 14px; color: #e6e6e6;
}
QPushButton:hover { background-color: #262a37; border-color: #00e5a0; }
QPushButton:pressed { background-color: #00e5a0; color: #0b0c0f; }
QPushButton:disabled { color: #666a75; border-color: #22242c; }
QPushButton:checkable:checked { background-color: #00e5a0; color: #0b0c0f; }
QLabel#videoLabel { background-color: #000000; border-radius: 8px; }
QStatusBar { background-color: #0f1015; color: #9aa0ab; }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} - Intelligent Eye-Controlled PC Assistant  v{APP_VERSION}")
        self.resize(1180, 720)
        self.setStyleSheet(DARK_STYLESHEET)

        # Shared subsystems
        self.mouse = MouseController()
        self.recorder = ScreenRecorder()
        self.stats = StatisticsTracker()
        self.calibrator = Calibrator()

        self.worker = EyePilotWorker(self.mouse, self.recorder, self.stats, self.calibrator)
        self.worker.frame_ready.connect(self._on_frame_ready)
        self.worker.gaze_status.connect(self._on_gaze_status)
        self.worker.gesture_fired.connect(self._on_gesture_fired)
        self.worker.fps_updated.connect(self._on_fps_updated)
        self.worker.error_occurred.connect(self._on_worker_error)
        self.worker.both_eyes_hold.connect(self._on_both_eyes_hold)

        self._build_ui()
        self._recording_timer = QTimer(self)
        self._recording_timer.setInterval(250)
        self._recording_timer.timeout.connect(self._refresh_recording_indicator)
        self._recording_timer.start()

        self._stats_timer = QTimer(self)
        self._stats_timer.setInterval(1000)
        self._stats_timer.timeout.connect(self._refresh_stats_panel)
        self._stats_timer.start()

        self.worker.start()
        logger.info("MainWindow initialized and worker thread started.")

    # ------------------------------------------------------------------ #
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)

        # ---- Left: video preview -------------------------------------------------
        left_col = QVBoxLayout()

        self.video_label = QLabel()
        self.video_label.setObjectName("videoLabel")
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setText("Camera off")
        self.video_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        left_col.addWidget(self.video_label, 1)

        indicator_row = QHBoxLayout()
        self.recording_indicator = QLabel("\u25CF REC")
        self.recording_indicator.setStyleSheet("color: #ff3b3b; font-weight: bold;")
        self.recording_indicator.setVisible(False)
        self.recording_timer_label = QLabel("00:00")
        self.recording_timer_label.setVisible(False)
        self.fps_label = QLabel("FPS: 0.0")
        self.cursor_status_label = QLabel("Eye control: OFF")
        self.blink_hold_label = QLabel("")

        indicator_row.addWidget(self.recording_indicator)
        indicator_row.addWidget(self.recording_timer_label)
        indicator_row.addStretch()
        indicator_row.addWidget(self.blink_hold_label)
        indicator_row.addStretch()
        indicator_row.addWidget(self.cursor_status_label)
        indicator_row.addSpacing(16)
        indicator_row.addWidget(self.fps_label)
        left_col.addLayout(indicator_row)

        root_layout.addLayout(left_col, 3)

        # ---- Right: controls + stats ----------------------------------------------
        right_col = QVBoxLayout()

        controls_box = QGroupBox("Controls")
        controls_layout = QGridLayout(controls_box)

        self.btn_start_camera = QPushButton("Start Camera")
        self.btn_start_camera.setCheckable(True)
        self.btn_start_camera.clicked.connect(self._toggle_camera)

        self.btn_eye_control = QPushButton("Enable Eye Control")
        self.btn_eye_control.setCheckable(True)
        self.btn_eye_control.clicked.connect(self._toggle_eye_control)

        self.btn_calibrate = QPushButton("Calibration")
        self.btn_calibrate.clicked.connect(self._open_calibration)

        self.btn_start_recording = QPushButton("Start Recording")
        self.btn_start_recording.clicked.connect(self._start_recording)

        self.btn_stop_recording = QPushButton("Stop Recording")
        self.btn_stop_recording.clicked.connect(self._stop_recording)
        self.btn_stop_recording.setEnabled(False)

        self.btn_settings = QPushButton("Settings")
        self.btn_settings.clicked.connect(self._open_settings)

        self.btn_exit = QPushButton("Exit")
        self.btn_exit.clicked.connect(self.close)

        buttons = [
            self.btn_start_camera, self.btn_eye_control, self.btn_calibrate,
            self.btn_start_recording, self.btn_stop_recording, self.btn_settings,
            self.btn_exit,
        ]
        for i, btn in enumerate(buttons):
            controls_layout.addWidget(btn, i // 2, i % 2)

        right_col.addWidget(controls_box)

        # ---- Statistics panel ----
        stats_box = QGroupBox("Statistics")
        self.stats_layout = QGridLayout(stats_box)
        self._stats_value_labels = {}
        placeholder_keys = [
            "Total Blinks", "Left Clicks", "Right Clicks", "Double Clicks",
            "Recordings Made", "Total Recording Time (s)", "Session Duration (s)",
        ]
        for row, key in enumerate(placeholder_keys):
            name_label = QLabel(key + ":")
            value_label = QLabel("0")
            value_label.setStyleSheet("color: #00e5a0; font-weight: 600;")
            self.stats_layout.addWidget(name_label, row, 0)
            self.stats_layout.addWidget(value_label, row, 1)
            self._stats_value_labels[key] = value_label

        right_col.addWidget(stats_box)
        right_col.addStretch()

        root_layout.addLayout(right_col, 1)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready. Click 'Start Camera' to begin.")

    # ------------------------------------------------------------------ #
    # Worker signal handlers
    # ------------------------------------------------------------------ #
    def _on_frame_ready(self, frame_bgr: np.ndarray) -> None:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        image = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(image).scaled(
            self.video_label.width(), self.video_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(pixmap)

    def _on_gaze_status(self, found: bool, gaze_x: float, gaze_y: float) -> None:
        if not found:
            self.statusBar().showMessage("No face detected - adjust lighting / camera position.")

    def _on_gesture_fired(self, gesture_name: str) -> None:
        self.statusBar().showMessage(f"Gesture: {gesture_name}", 1500)

    def _on_fps_updated(self, fps: float) -> None:
        self.fps_label.setText(f"FPS: {fps:.1f}")

    def _on_both_eyes_hold(self, seconds: float) -> None:
        s = config.settings
        if seconds > 0.15:
            self.blink_hold_label.setText(f"Both eyes closed: {seconds:.1f}s / {s.recording_toggle_hold:.0f}s")
        else:
            self.blink_hold_label.setText("")

    def _on_worker_error(self, message: str) -> None:
        QMessageBox.critical(self, "EyePilot AI - Error", message)
        self.btn_start_camera.setChecked(False)
        self.statusBar().showMessage(message)

    # ------------------------------------------------------------------ #
    # Button actions
    # ------------------------------------------------------------------ #
    def _toggle_camera(self, checked: bool) -> None:
        self.worker.set_camera_active(checked)
        self.btn_start_camera.setText("Stop Camera" if checked else "Start Camera")
        if not checked:
            self.video_label.setText("Camera off")
            self.video_label.setPixmap(QPixmap())
        self.statusBar().showMessage("Camera started." if checked else "Camera stopped.")

    def _toggle_eye_control(self, checked: bool) -> None:
        self.worker.set_eye_control_enabled(checked)
        self.btn_eye_control.setText("Disable Eye Control" if checked else "Enable Eye Control")
        self.cursor_status_label.setText(f"Eye control: {'ON' if checked else 'OFF'}")
        if checked and not self.calibrator.calibrated:
            QMessageBox.information(
                self, "Calibration recommended",
                "You haven't calibrated yet. For accurate cursor control, "
                "run Calibration first.",
            )

    def _open_calibration(self) -> None:
        was_camera_on = self.btn_start_camera.isChecked()
        if not was_camera_on:
            self.btn_start_camera.setChecked(True)
            self._toggle_camera(True)

        dialog = CalibrationDialog(self.calibrator, self)
        dialog.request_capture_state.connect(self.worker.set_calibration_capturing)
        self.worker.calibration_sample.connect(dialog.feed_sample)

        dialog.calibration_finished.connect(self._on_calibration_finished)
        dialog.exec()

        try:
            self.worker.calibration_sample.disconnect(dialog.feed_sample)
        except TypeError:
            pass

    def _on_calibration_finished(self, success: bool) -> None:
        if success:
            QMessageBox.information(self, "Calibration complete",
                                     "Calibration saved successfully.")
            self.statusBar().showMessage("Calibration saved.")
        else:
            self.statusBar().showMessage("Calibration cancelled or incomplete.")

    def _start_recording(self) -> None:
        self.recorder.start()
        self.btn_start_recording.setEnabled(False)
        self.btn_stop_recording.setEnabled(True)

    def _stop_recording(self) -> None:
        duration = self.recorder.elapsed_seconds
        path = self.recorder.stop()
        self.stats.record_recording_session(duration)
        self.btn_start_recording.setEnabled(True)
        self.btn_stop_recording.setEnabled(False)
        if path:
            self.statusBar().showMessage(f"Recording saved: {path}", 5000)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self)
        dialog.exec()

    # ------------------------------------------------------------------ #
    def _refresh_recording_indicator(self) -> None:
        recording = self.recorder.is_recording
        self.recording_indicator.setVisible(recording)
        self.recording_timer_label.setVisible(recording)
        self.btn_start_recording.setEnabled(not recording)
        self.btn_stop_recording.setEnabled(recording)
        if recording:
            elapsed = int(self.recorder.elapsed_seconds)
            mins, secs = divmod(elapsed, 60)
            self.recording_timer_label.setText(f"{mins:02d}:{secs:02d}")

    def _refresh_stats_panel(self) -> None:
        data = self.stats.stats.as_dict()
        for key, value in data.items():
            if key in self._stats_value_labels:
                self._stats_value_labels[key].setText(str(value))

    # ------------------------------------------------------------------ #
    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        logger.info("Shutting down EyePilot AI...")
        if self.recorder.is_recording:
            self.recorder.stop()
        self.worker.stop()
        self.worker.wait(3000)
        event.accept()
