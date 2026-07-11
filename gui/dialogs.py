"""
gui/dialogs.py
---------------
Settings dialog and Calibration dialog for EyePilot AI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QDoubleSpinBox,
    QSpinBox, QPushButton, QFileDialog, QComboBox, QDialogButtonBox, QWidget,
    QProgressBar,
)

from calibration.calibrator import Calibrator, CalibrationPoint, CALIBRATION_ORDER, SCREEN_TARGETS
from config import config


class SettingsDialog(QDialog):
    """Lets the user tune cursor, blink-timing, camera and recording settings."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("EyePilot AI - Settings")
        self.setMinimumWidth(420)

        s = config.settings
        layout = QVBoxLayout(self)
        form = QFormLayout()

        # Camera
        self.camera_index_spin = QSpinBox()
        self.camera_index_spin.setRange(0, 10)
        self.camera_index_spin.setValue(s.camera_index)
        form.addRow("Camera index:", self.camera_index_spin)

        # Cursor
        self.cursor_speed_spin = QDoubleSpinBox()
        self.cursor_speed_spin.setRange(0.1, 5.0)
        self.cursor_speed_spin.setSingleStep(0.1)
        self.cursor_speed_spin.setValue(s.cursor_speed)
        form.addRow("Cursor speed:", self.cursor_speed_spin)

        self.cursor_sensitivity_spin = QDoubleSpinBox()
        self.cursor_sensitivity_spin.setRange(0.1, 5.0)
        self.cursor_sensitivity_spin.setSingleStep(0.1)
        self.cursor_sensitivity_spin.setValue(s.cursor_sensitivity)
        form.addRow("Cursor sensitivity:", self.cursor_sensitivity_spin)

        self.smoothing_spin = QDoubleSpinBox()
        self.smoothing_spin.setRange(0.0, 0.95)
        self.smoothing_spin.setSingleStep(0.05)
        self.smoothing_spin.setValue(s.smoothing_factor)
        form.addRow("Smoothing factor:", self.smoothing_spin)

        self.head_influence_spin = QDoubleSpinBox()
        self.head_influence_spin.setRange(0.0, 1.0)
        self.head_influence_spin.setSingleStep(0.05)
        self.head_influence_spin.setValue(s.head_influence)
        self.head_influence_spin.setToolTip(
            "0 = pure eye-iris gaze (small range, jittery)\n"
            "1 = pure head position (bigger range, steadier)\n"
            "Higher values reduce jitter and the 'stuck at center' problem."
        )
        form.addRow("Head-tracking influence:", self.head_influence_spin)

        self.gaze_smoothing_spin = QDoubleSpinBox()
        self.gaze_smoothing_spin.setRange(0.0, 0.95)
        self.gaze_smoothing_spin.setSingleStep(0.05)
        self.gaze_smoothing_spin.setValue(s.gaze_smoothing)
        self.gaze_smoothing_spin.setToolTip(
            "Smooths the raw gaze signal before calibration mapping. "
            "Raise this if the cursor still feels jittery."
        )
        form.addRow("Raw gaze smoothing:", self.gaze_smoothing_spin)

        # Blink timing
        self.blink_min_spin = QDoubleSpinBox()
        self.blink_min_spin.setRange(0.02, 1.0)
        self.blink_min_spin.setSingleStep(0.01)
        self.blink_min_spin.setValue(s.blink_min_duration)
        form.addRow("Min blink duration (s):", self.blink_min_spin)

        self.blink_max_spin = QDoubleSpinBox()
        self.blink_max_spin.setRange(0.1, 2.0)
        self.blink_max_spin.setSingleStep(0.01)
        self.blink_max_spin.setValue(s.blink_max_duration)
        form.addRow("Max blink duration (s):", self.blink_max_spin)

        self.double_click_min_spin = QDoubleSpinBox()
        self.double_click_min_spin.setRange(0.1, 3.0)
        self.double_click_min_spin.setSingleStep(0.05)
        self.double_click_min_spin.setValue(s.double_click_min)
        form.addRow("Double-click min hold (s):", self.double_click_min_spin)

        self.double_click_max_spin = QDoubleSpinBox()
        self.double_click_max_spin.setRange(0.2, 3.0)
        self.double_click_max_spin.setSingleStep(0.05)
        self.double_click_max_spin.setValue(s.double_click_window)
        form.addRow("Double-click max hold (s):", self.double_click_max_spin)

        self.ear_threshold_spin = QDoubleSpinBox()
        self.ear_threshold_spin.setRange(0.05, 0.45)
        self.ear_threshold_spin.setSingleStep(0.01)
        self.ear_threshold_spin.setValue(s.ear_threshold)
        form.addRow("Eye-closed sensitivity (EAR threshold):", self.ear_threshold_spin)

        # Recording
        self.recording_folder_edit = QLabel(s.recording_folder)
        self.recording_folder_edit.setWordWrap(True)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_folder)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.recording_folder_edit, 1)
        folder_row.addWidget(browse_btn)
        folder_widget = QWidget()
        folder_widget.setLayout(folder_row)
        form.addRow("Recording folder:", folder_widget)

        self.recording_fps_spin = QSpinBox()
        self.recording_fps_spin.setRange(5, 60)
        self.recording_fps_spin.setValue(s.recording_fps)
        form.addRow("Recording FPS:", self.recording_fps_spin)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save_and_close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ------------------------------------------------------------------ #
    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select recording folder",
                                                    self.recording_folder_edit.text())
        if folder:
            self.recording_folder_edit.setText(folder)

    def _save_and_close(self) -> None:
        config.update(
            camera_index=self.camera_index_spin.value(),
            cursor_speed=self.cursor_speed_spin.value(),
            cursor_sensitivity=self.cursor_sensitivity_spin.value(),
            smoothing_factor=self.smoothing_spin.value(),
            head_influence=self.head_influence_spin.value(),
            gaze_smoothing=self.gaze_smoothing_spin.value(),
            blink_min_duration=self.blink_min_spin.value(),
            blink_max_duration=self.blink_max_spin.value(),
            double_click_min=self.double_click_min_spin.value(),
            double_click_window=self.double_click_max_spin.value(),
            ear_threshold=self.ear_threshold_spin.value(),
            recording_folder=self.recording_folder_edit.text(),
            recording_fps=self.recording_fps_spin.value(),
        )
        self.accept()


class CalibrationDialog(QDialog):
    """
    Full-screen-ish dialog that walks the user through the 5 calibration
    points (center, left, right, up, down). For each point, the worker
    thread streams raw gaze samples via `feed_sample()` while a countdown
    progress bar fills; when it completes the point average is stored.
    """

    calibration_finished = pyqtSignal(bool)
    request_capture_state = pyqtSignal(bool)  # tell worker to start/stop capturing

    CAPTURE_SECONDS = 2.0

    def __init__(self, calibrator: Calibrator, parent=None):
        super().__init__(parent)
        self.calibrator = calibrator
        self.setWindowTitle("EyePilot AI - Calibration")
        self.resize(700, 500)

        self._order = CALIBRATION_ORDER
        self._index = 0
        self._elapsed = 0.0

        layout = QVBoxLayout(self)
        self.instruction_label = QLabel("Look at the highlighted dot and hold still.")
        self.instruction_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.instruction_label.setStyleSheet("font-size: 16px; padding: 12px;")
        layout.addWidget(self.instruction_label)

        self.target_widget = _TargetWidget()
        layout.addWidget(self.target_widget, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)

        btn_row = QHBoxLayout()
        self.skip_btn = QPushButton("Cancel")
        self.skip_btn.clicked.connect(self._cancel)
        btn_row.addStretch()
        btn_row.addWidget(self.skip_btn)
        layout.addLayout(btn_row)

        self.calibrator.reset()
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)

        self._start_point()

    # ------------------------------------------------------------------ #
    def _start_point(self) -> None:
        if self._index >= len(self._order):
            success = self.calibrator.finalize()
            self.calibration_finished.emit(success)
            self.accept()
            return

        point = self._order[self._index]
        self.instruction_label.setText(
            f"Step {self._index + 1}/{len(self._order)}: look at the dot ({point.value.upper()})"
        )
        self.target_widget.set_target(SCREEN_TARGETS[point])
        self.progress.setValue(0)
        self._elapsed = 0.0
        self.calibrator.begin_point_capture()
        self.request_capture_state.emit(True)
        self._timer.start()

    def feed_sample(self, gaze_x: float, gaze_y: float) -> None:
        self.calibrator.add_sample(gaze_x, gaze_y)

    def _tick(self) -> None:
        self._elapsed += self._timer.interval() / 1000.0
        pct = min(100, int(100 * self._elapsed / self.CAPTURE_SECONDS))
        self.progress.setValue(pct)

        if self._elapsed >= self.CAPTURE_SECONDS:
            self._timer.stop()
            self.request_capture_state.emit(False)
            point = self._order[self._index]
            self.calibrator.finish_point_capture(point)
            self._index += 1
            self._start_point()

    def _cancel(self) -> None:
        self._timer.stop()
        self.request_capture_state.emit(False)
        self.calibrator.reset()
        self.calibration_finished.emit(False)
        self.reject()


class _TargetWidget(QWidget):
    """Draws a single pulsing target dot at a normalized position."""

    def __init__(self):
        super().__init__()
        self._target_norm = (0.5, 0.5)
        self.setMinimumHeight(300)

    def set_target(self, norm_pos) -> None:
        self._target_norm = norm_pos
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#111318"))

        w, h = self.width(), self.height()
        x = int(self._target_norm[0] * w)
        y = int(self._target_norm[1] * h)

        painter.setBrush(QColor("#00e5a0"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(x - 14, y - 14, 28, 28)
        painter.setBrush(QColor("#00e5a0").darker(150))
        painter.drawEllipse(x - 4, y - 4, 8, 8)
