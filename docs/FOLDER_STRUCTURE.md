# Folder Structure

```
EyePilotAI/
├── main.py                    Application entry point (creates QApplication + MainWindow)
├── config.py                  Settings dataclass, defaults, JSON load/save, path constants
├── requirements.txt           Pinned minimum dependency versions
├── README.md                  Project overview, quick start, badges
├── LICENSE                    MIT license text
├── .gitignore                 Ignores venv, logs, recordings, generated settings/calibration
│
├── gui/
│   ├── __init__.py
│   ├── main_window.py          MainWindow: layout, buttons, video preview, stats panel
│   ├── worker.py                EyePilotWorker (QThread): camera + CV + gesture + mouse loop
│   └── dialogs.py               SettingsDialog, CalibrationDialog, _TargetWidget
│
├── eye_tracking/
│   ├── __init__.py
│   └── tracker.py               EyeTracker: MediaPipe FaceMesh wrapper, gaze estimation, overlay drawing
│
├── blink_detection/
│   ├── __init__.py
│   └── detector.py               BlinkDetector: EAR-based gesture state machine, BlinkEvent/GestureType
│
├── mouse_control/
│   ├── __init__.py
│   └── controller.py             MouseController: PyAutoGUI wrapper with smoothing + sensitivity
│
├── screen_recording/
│   ├── __init__.py
│   └── recorder.py                ScreenRecorder: threaded mss+OpenCV desktop capture to MP4
│
├── calibration/
│   ├── __init__.py
│   └── calibrator.py               Calibrator: 5-point capture + linear gaze->screen mapping
│
├── statistics/
│   ├── __init__.py
│   └── stats_tracker.py             StatisticsTracker / SessionStats: counters + rolling FPS
│
├── utils/
│   ├── __init__.py
│   ├── logger.py                     Rotating file + console logger factory
│   └── smoothing.py                  ExponentialSmoother, OneEuroFilter, clamp()
│
├── assets/
│   └── icons/                         UI icon assets (placeholder)
│
├── recordings/                        Default output folder for screen recordings (gitignored contents)
├── logs/                               Rotating log files (gitignored contents)
├── models/                             Reserved for optional local ML model assets
│
├── tests/
│   └── test_basic.py                   Unit tests for blink detection, calibration math, smoothing
│
└── docs/
    ├── INSTALLATION.md
    ├── USER_MANUAL.md
    ├── ARCHITECTURE.md
    ├── FOLDER_STRUCTURE.md              (this file)
    ├── API.md
    ├── TROUBLESHOOTING.md
    ├── FUTURE_IMPROVEMENTS.md
    └── screenshots/                      Placeholder folder for README screenshots
```
