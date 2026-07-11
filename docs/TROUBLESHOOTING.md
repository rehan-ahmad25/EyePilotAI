# Troubleshooting Guide

## Camera won't open / "Could not open camera index 0"

- Another application (Zoom, Teams, browser tab) may be holding the camera.
  Close other apps using the webcam and try again.
- Try a different **Camera index** in Settings (0, 1, 2...) if you have
  multiple video devices.
- Confirm Windows camera privacy settings allow desktop apps to access the
  camera: *Settings → Privacy & security → Camera*.

## Face / eyes not detected (no green outline in preview)

- Improve lighting — face a light source, avoid strong backlight.
- Move closer to the camera (MediaPipe FaceMesh works best with the face
  filling a reasonable portion of the frame).
- Remove strongly reflective glasses if detection is unstable; MediaPipe can
  usually handle regular glasses but glare can interfere.

## Blinks not registering, or registering too often

- Adjust **EAR threshold** in Settings: lower it if intentional blinks
  aren't detected, raise it if it fires too easily.
- Adjust **Min/Max blink duration** — very fast or very slow deliberate
  winks may fall outside the default 0.09–0.45s window.
- Make sure you're winking one eye at a time for clicks — closing both eyes
  is reserved for double-click/recording-toggle gestures.

## Cursor jumps the instant you blink/wink to click

Fixed in `eye_tracking/tracker.py`: while either eye is closed, that eye's
contour collapses and briefly skews the gaze/head-position estimate, which
used to make the cursor jump right as a click gesture started. The gaze
signal is now frozen at its last known-good (both-eyes-open) value for the
duration of any blink/wink, so the cursor holds still through the click and
only resumes moving once both eyes are open again. If you still notice a
small jump, raise **Raw gaze smoothing** slightly in Settings.

## Cursor is jittery / jumps around, or feels "stuck" near the center

This is the most common symptom of a normal webcam trying to do pure
iris-in-eye-socket gaze tracking: the iris only physically shifts a few
pixels within the eye socket, so calibration ends up stretching that tiny
range across the whole screen, amplifying ordinary landmark-detection noise
into big, jittery cursor jumps while the real signal barely moves.

Fixes, in order of what to try first:

1. **Recalibrate**, and this time move your head slightly toward each dot
   in addition to your eyes (don't just move your eyes while holding your
   head rigid) - this widens the calibration range a lot.
2. In **Settings**, raise **Head-tracking influence** (try 0.7-0.85). This
   shifts more weight onto head position, which has a much bigger and
   steadier range of motion than pure iris movement.
3. Raise **Raw gaze smoothing** (try 0.6-0.7) if it's still jittery after
   step 2.
4. Increase **Smoothing factor** for additional steadying on top of that.
5. Reduce **Cursor sensitivity** slightly if the cursor overshoots once
   it does move.

- Re-run **Calibration** — a poor calibration widens the raw-gaze-to-screen
  mapping and amplifies small head/eye movements.
- Reduce **Cursor sensitivity** slightly.

## Cursor doesn't reach screen edges

- Increase **Cursor sensitivity**, or re-calibrate looking further toward
  each screen edge during the LEFT/RIGHT/UP/DOWN calibration steps.

## PyAutoGUI fail-safe triggered / mouse control stopped

- PyAutoGUI's fail-safe stops automation if the cursor is moved to a screen
  corner (a safety escape hatch). Eye Control is automatically disabled;
  simply re-enable it from the Controls panel.

## Screen recording file is 0 KB or won't play

- Ensure the configured **Recording folder** is writable.
- Try a different **Recording codec** by editing `settings.json`
  (`recording_codec`, default `"mp4v"`); some systems require `"XVID"`
  with an `.avi` extension instead of `.mp4` if the default codec is
  unavailable.
- Very short recordings (<1s) may not flush properly on some systems —
  record for at least a couple of seconds.

## Low FPS / laggy preview

- Lower `camera_width` / `camera_height` in Settings/`settings.json`.
- Close other GPU/CPU-heavy applications.
- Ensure `refine_landmarks=True` isn't paired with an extremely low-power
  CPU; if needed this can be set to `False` in `eye_tracking/tracker.py`
  (iris landmarks — and therefore gaze precision — will be disabled).

## ImportError on startup (mediapipe / PyQt6 / pyautogui)

- Re-run `pip install -r requirements.txt` inside the active virtual
  environment.
- Confirm you're using a 64-bit Python 3.12+ interpreter.

## "ModuleNotFoundError: No module named 'mediapipe.python'" or "...has no attribute 'solutions'"

Confirmed upstream issue: MediaPipe versions **0.10.30 and newer** (e.g.
0.10.31, 0.10.35) removed the legacy Solutions Python API
(`mediapipe.python.solutions.*`, including Face Mesh) from the package
entirely (see `google-ai-edge/mediapipe` issue #6192). This project's
`eye_tracking/tracker.py` depends on that legacy API, so `requirements.txt`
pins an exact, confirmed-working version. Fix:

```powershell
pip uninstall mediapipe -y
pip install mediapipe==0.10.14
```

Also make sure numpy is below 2.0 (`pip install "numpy<2.0"`), since older
mediapipe builds can be incompatible with numpy 2.x. Do not upgrade
mediapipe past this pin unless `eye_tracking/tracker.py` is first migrated
to the newer MediaPipe Tasks API (`mediapipe.tasks.python.vision.FaceLandmarker`),
which is a different API surface (model-bundle download, callback-based
results) — tracked in `docs/FUTURE_IMPROVEMENTS.md`.
