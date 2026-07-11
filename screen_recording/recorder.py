"""
screen_recording/recorder.py
------------------------------
Records the full desktop to an MP4 file using `mss` for fast screen capture
and OpenCV's VideoWriter for encoding. Runs capture on a dedicated thread so
it never blocks the eye-tracking / GUI loop.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import mss
import numpy as np

from config import config
from utils.logger import get_logger

logger = get_logger("screen_recording")


class ScreenRecorder:
    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._recording = False
        self._start_time: Optional[float] = None
        self._output_path: Optional[Path] = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    @property
    def is_recording(self) -> bool:
        return self._recording

    @property
    def elapsed_seconds(self) -> float:
        if not self._recording or self._start_time is None:
            return 0.0
        return time.time() - self._start_time

    @property
    def output_path(self) -> Optional[Path]:
        return self._output_path

    # ------------------------------------------------------------------ #
    def start(self) -> Path:
        with self._lock:
            if self._recording:
                logger.warning("Recorder already running; ignoring start() call.")
                return self._output_path

            s = config.settings
            out_dir = Path(s.recording_folder)
            out_dir.mkdir(parents=True, exist_ok=True)
            filename = f"eyepilot_recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
            self._output_path = out_dir / filename

            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run, name="ScreenRecorderThread", daemon=True)
            self._thread.start()
            self._recording = True
            self._start_time = time.time()
            logger.info("Screen recording started -> %s", self._output_path)
            return self._output_path

    def stop(self) -> Optional[Path]:
        with self._lock:
            if not self._recording:
                return None
            self._stop_event.set()

        if self._thread is not None:
            self._thread.join(timeout=5.0)

        self._recording = False
        path = self._output_path
        logger.info("Screen recording stopped -> %s (%.1fs)", path, self.elapsed_seconds)
        self._start_time = None
        return path

    def toggle(self) -> Optional[Path]:
        """Start if idle, stop if recording. Returns the output path."""
        if self._recording:
            return self.stop()
        return self.start()

    # ------------------------------------------------------------------ #
    def _run(self) -> None:
        s = config.settings
        fourcc = cv2.VideoWriter_fourcc(*s.recording_codec)

        with mss.mss() as sct:
            monitor = sct.monitors[0]  # full virtual screen (all monitors combined)
            width, height = monitor["width"], monitor["height"]

            writer = cv2.VideoWriter(
                str(self._output_path), fourcc, s.recording_fps, (width, height)
            )
            if not writer.isOpened():
                logger.error("Failed to open VideoWriter for %s", self._output_path)
                self._recording = False
                return

            frame_interval = 1.0 / max(s.recording_fps, 1)
            try:
                while not self._stop_event.is_set():
                    loop_start = time.time()

                    raw = sct.grab(monitor)
                    frame = np.array(raw)  # BGRA
                    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                    writer.write(frame_bgr)

                    elapsed = time.time() - loop_start
                    sleep_for = frame_interval - elapsed
                    if sleep_for > 0:
                        time.sleep(sleep_for)
            except Exception:
                logger.exception("Error during screen recording loop")
            finally:
                writer.release()

