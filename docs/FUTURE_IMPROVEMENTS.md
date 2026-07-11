# Future Improvements

- **Migrate to MediaPipe Tasks API** — the legacy Solutions API this
  project uses (`mediapipe.python.solutions.face_mesh`) was removed from
  MediaPipe wheels starting at version 0.10.30 (see
  `docs/TROUBLESHOOTING.md`). A future revision should migrate
  `eye_tracking/tracker.py` to `mediapipe.tasks.python.vision.FaceLandmarker`,
  which requires downloading a `.task` model bundle into `models/` and
  switching to its callback/result-based API, so the project isn't
  permanently pinned to an old mediapipe release.
- **Learned gaze estimation** — replace/augment the linear 5-point
  calibration with a lightweight per-user regression (e.g., ridge
  regression or a small MLP) trained on more calibration samples for
  higher precision, especially off-axis webcam placements.
- **Multi-monitor support** — extend calibration and `mss` capture to
  handle cursor movement and recording across multiple displays
  individually rather than the combined virtual screen.
- **Dwell-click / gaze-based drag** — trigger a click after sustained gaze
  on one spot (useful for users who find blinking tiring), and support
  drag-and-drop via a dwell-to-grab, gaze-to-move, dwell-to-release flow.
- **Voice-command fallback** — combine with a small speech-command layer
  (e.g., "click", "record") for accessibility redundancy when blink
  detection is unreliable (e.g., due to certain medical conditions).
- **Cross-platform mouse/recording backends** — swap PyAutoGUI/mss calls
  behind an interface so macOS/Linux equivalents (e.g., `pynput`,
  platform-specific capture APIs) can be added without touching the
  eye-tracking or blink-detection layers.
- **On-device model quantization** — package a quantized MediaPipe/TFLite
  model bundle in `models/` for faster inference on lower-end laptops.
- **Cloud/local session analytics export** — export `statistics` sessions
  to CSV/JSON for longitudinal accessibility research or personal usage
  tracking.
- **Accessibility presets** — one-click profiles (e.g., "Slow & steady",
  "Fast gamer") that adjust the whole Settings panel at once.
- **Automatic re-calibration drift correction** — periodically nudge the
  calibration mapping using implicit feedback (e.g., click accuracy near
  UI targets) without a full manual recalibration.
