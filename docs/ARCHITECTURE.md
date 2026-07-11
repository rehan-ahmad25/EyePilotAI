# Project Architecture

## Design Goals

- **Separation of concerns** — each capability (tracking, blink detection,
  mouse control, recording, calibration, statistics) is an independent
  package with a single public class, so any one of them could be reused
  or swapped without touching the others.
- **Non-blocking GUI** — all camera I/O and CV inference runs on a
  dedicated `QThread` (`gui/worker.py`); the Qt main thread only paints
  frames and handles UI events, keeping the interface responsive.
- **Config-driven behaviour** — almost every tunable number (thresholds,
  timing windows, sensitivity) lives in `config.Settings` and is read live
  by each module every frame, so Settings changes apply immediately.

## Data Flow (per frame)

```
 Webcam (cv2.VideoCapture)
        │
        ▼
 EyeTracker.process()          # MediaPipe FaceMesh -> 478 landmarks
        │
        ▼
 EyeTracker.estimate_gaze()    # -> GazeResult(gaze_x, gaze_y, left_ear, right_ear, ...)
        │
        ├────────────────────────────────────────────┐
        ▼                                             ▼
 BlinkDetector.update(left_ear, right_ear)     Calibrator.map_gaze_to_screen(gaze_x, gaze_y)
        │                                             │
        ▼                                             ▼
 [BlinkEvent, ...]                              (norm_x, norm_y) in [0,1]
        │                                             │
        ▼                                             ▼
 MouseController.left_click()/right_click()/   MouseController.move_to_gaze()
 double_click()  +  ScreenRecorder.start/stop          │
        │                                             │
        └───────────────► StatisticsTracker ◄─────────┘
                                  │
                                  ▼
                         GUI signals -> MainWindow
```

## Module Responsibilities

| Package | Responsibility |
|---|---|
| `eye_tracking` | Wrap MediaPipe FaceMesh; convert raw landmarks into per-eye EAR and a normalized gaze ratio; draw debug overlays |
| `blink_detection` | Pure state machine: EAR time-series → discrete gesture events (left/right blink, double-click hold, recording-toggle hold) |
| `calibration` | 5-point linear calibration mapping raw gaze ratio → normalized screen position; persisted to `calibration.json` |
| `mouse_control` | PyAutoGUI wrapper; applies sensitivity, One-Euro-filter smoothing, and a dead-zone before issuing real cursor moves/clicks |
| `screen_recording` | Threaded `mss` capture + OpenCV `VideoWriter` encoding to MP4 |
| `statistics` | Session counters (blinks, clicks, recording time) and rolling FPS |
| `gui` | PyQt6 presentation layer: `MainWindow`, `SettingsDialog`, `CalibrationDialog`, and the `EyePilotWorker` QThread that ties every backend module together each frame |
| `utils` | Cross-cutting concerns: logging setup, smoothing filter primitives |
| `config` | Single source of truth for defaults + JSON persistence of settings/calibration |

## Why a linear 5-point calibration (not a trained regressor)?

Gaze-to-screen mapping is inherently per-user (eye shape, camera angle,
monitor distance all vary). A full polynomial/neural regression needs many
more calibration points to avoid overfitting and would add a heavyweight
dependency for marginal accuracy gain in a cursor-navigation use case. The
linear min/max mapping anchored at center is fast, requires only 5 points,
and is easy to reason about and debug — consistent with the project's
real-time, explainable design goal. See `docs/FUTURE_IMPROVEMENTS.md` for
where a learned model would help (e.g., multi-monitor setups, off-axis
webcam placement).

## Threading Model

- **Main (Qt) thread:** UI rendering, dialogs, button handling.
- **`EyePilotWorker` (QThread):** camera read → CV inference → gesture
  detection → mouse actions, emits Qt signals back to the main thread.
- **`ScreenRecorder` thread:** independent capture/encode loop, started and
  stopped on demand (from either the GUI thread or the worker thread via
  gesture), guarded by a lock around start/stop.

Qt signals/slots handle all cross-thread communication safely; no shared
mutable GUI state is touched directly from the worker thread.
