# API Documentation (Internal Modules)

This is not a network API — it documents the public Python classes/methods
each package exposes, for anyone extending the project.

## `eye_tracking.tracker.EyeTracker`

```python
tracker = EyeTracker(max_num_faces=1, refine_landmarks=True)
landmarks = tracker.process(frame_bgr)          # -> FaceLandmarksResult
gaze = tracker.estimate_gaze(landmarks)          # -> GazeResult
overlay_frame = tracker.draw_landmarks(frame_bgr, landmarks, gaze)
tracker.close()
```

`GazeResult` fields: `found`, `gaze_x`, `gaze_y` (0..1 raw ratios),
`left_ear`, `right_ear`, `left_eye_center`, `right_eye_center`,
`left_iris_center`, `right_iris_center`.

## `blink_detection.detector.BlinkDetector`

```python
detector = BlinkDetector()
events = detector.update(left_ear, right_ear, timestamp)  # -> List[BlinkEvent]
detector.both_eyes_closed_duration                          # property, seconds
```

`BlinkEvent.gesture` is a `GestureType` enum:
`LEFT_BLINK`, `RIGHT_BLINK`, `DOUBLE_CLICK`, `RECORDING_TOGGLE`.

## `calibration.calibrator.Calibrator`

```python
cal = Calibrator()
cal.begin_point_capture()
cal.add_sample(gaze_x, gaze_y)                 # called every frame during capture
cal.finish_point_capture(CalibrationPoint.CENTER)
cal.finalize()                                   # -> bool, also persists to disk
norm_x, norm_y = cal.map_gaze_to_screen(gaze_x, gaze_y)
```

## `mouse_control.controller.MouseController`

```python
mouse = MouseController()
mouse.set_enabled(True)
x, y = mouse.move_to_gaze(norm_x, norm_y)        # applies sensitivity + smoothing + dead-zone
mouse.left_click(); mouse.right_click(); mouse.double_click()
mouse.scroll(amount); mouse.drag_to(x, y)
```

## `screen_recording.recorder.ScreenRecorder`

```python
recorder = ScreenRecorder()
path = recorder.start()          # begins background capture thread, returns output Path
recorder.is_recording             # bool
recorder.elapsed_seconds          # float
path = recorder.stop()            # stops thread, finalizes MP4, returns output Path
recorder.toggle()                 # start if idle / stop if recording
```

## `statistics.stats_tracker.StatisticsTracker`

```python
stats = StatisticsTracker()
stats.record_frame()
stats.average_fps                  # rolling average over a sliding window
stats.record_left_click() / record_right_click() / record_double_click()
stats.record_recording_session(duration_seconds)
stats.stats.as_dict()               # dict for display in the GUI
```

## `config.Config` / `config.Settings`

```python
from config import config
config.settings.cursor_sensitivity      # read current value
config.update(cursor_sensitivity=2.0)   # updates + persists to settings.json
config.load_calibration() / config.save_calibration(dict)
```

## `gui.worker.EyePilotWorker` (QThread, Qt signals)

Signals: `frame_ready(np.ndarray)`, `gaze_status(bool, float, float)`,
`gesture_fired(str)`, `fps_updated(float)`, `error_occurred(str)`,
`calibration_sample(float, float)`, `both_eyes_hold(float)`.

Methods: `set_camera_active(bool)`, `set_eye_control_enabled(bool)`,
`set_calibration_capturing(bool)`, `stop()`.
