# User Manual

## 1. Main Window Overview

| Element | Description |
|---|---|
| Video preview | Live webcam feed with eye-contour and iris overlay |
| REC indicator | Blinking red dot + timer shown while screen recording is active |
| FPS label | Rolling average frames-per-second of the tracking loop |
| Blink-hold label | Shows live "both eyes closed" hold duration while approaching a double-click / recording-toggle gesture |
| Eye control status | Shows whether gaze currently drives the real mouse cursor |
| Controls panel | Start/Stop Camera, Enable/Disable Eye Control, Calibration, Start/Stop Recording, Settings, Exit |
| Statistics panel | Live session counters |

## 2. First-time Setup

> **Note:** Pure iris-in-eye-socket tracking from a normal webcam has a very
> small natural range of motion, which makes a cursor driven by it feel
> stuck near the center and jittery. To fix this, EyePilot AI blends in
> head/face position (a much bigger, steadier signal) alongside eye gaze -
> see **Settings → Head-tracking influence**. Moving your head slightly
> along with your eyes when looking toward each calibration point gives
> the best results.

1. **Start Camera** — verify your face is detected (eye outlines appear in
   green over your eyes in the preview).
2. **Calibration** — click the button, then look at each of the 5 dots
   (center, left, right, up, down) in turn, holding steady while the
   progress bar fills (~2 seconds per point). It's fine (and recommended)
   to turn your head slightly toward each dot too, not just move your
   eyes — this gives a wider, steadier calibration range.
3. **Enable Eye Control** — the real Windows cursor now follows your gaze.

## 3. Gestures Reference

| Gesture | Action |
|---|---|
| Wink **left** eye only | Left mouse click |
| Wink **right** eye only | Right mouse click |
| Close **both** eyes for 0.5–0.8s | Double click |
| Close **both** eyes for 5+ seconds | Toggle screen recording (start/stop) |

A "wink" must be brief (configurable, default 0.09–0.45s) and only in one
eye — this prevents ordinary reflexive full-face blinks from firing clicks.

## 4. Recording

- Start/stop manually via the **Start Recording** / **Stop Recording**
  buttons, or hands-free by closing both eyes for 5 seconds.
- Files are saved as `eyepilot_recording_YYYYMMDD_HHMMSS.mp4` inside the
  folder configured in **Settings → Recording folder** (default:
  `recordings/`).

## 5. Settings Reference

| Setting | Effect |
|---|---|
| Camera index | Which webcam device to open (0 = default) |
| Cursor speed / sensitivity | Gain applied when mapping gaze to screen movement |
| Smoothing factor | Higher = steadier but slower-reacting cursor (applied after screen mapping) |
| Head-tracking influence | Blend weight between head position and pure eye-iris gaze (0=pure eye, 1=pure head). Raise this if the cursor feels stuck near the center or jitters a lot |
| Raw gaze smoothing | EMA smoothing applied to the raw gaze signal *before* calibration mapping - raise if jitter persists after increasing head-tracking influence |
| Min/Max blink duration | Window of closed-eye time counted as an intentional wink |
| Double-click min/max hold | Both-eyes-closed duration window that triggers a double click |
| EAR threshold | Eye-aspect-ratio below which an eye is considered "closed"; lower it if blinks aren't detected, raise it if clicks fire accidentally |
| Recording folder / FPS | Where recordings are saved and at what frame rate |

## 6. Exiting

Click **Exit**, or close the window — the app safely stops any active
recording and releases the camera before quitting.
