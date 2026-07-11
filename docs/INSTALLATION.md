# Installation Guide

## Requirements

- **OS:** Windows 10/11 (mouse-control and screen-recording are implemented
  against Windows APIs via PyAutoGUI/mss; other OSes may work partially).
- **Python:** 3.12 or newer.
- **Hardware:** A functioning webcam. Reasonable, front-facing, indoor
  lighting improves face-mesh and blink accuracy significantly.

## 1. Get the project

Extract the `EyePilotAI` ZIP archive, or clone the repository, then open the
folder in Visual Studio Code:

```bash
code EyePilotAI
```

## 2. Create a virtual environment

```bash
cd EyePilotAI
python -m venv venv
venv\Scripts\activate
```

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

If `mediapipe` fails to install, make sure you're on a 64-bit Python
interpreter (3.12/3.13) — MediaPipe does not publish 32-bit wheels.

If `pyautogui` complains about missing `pygetwindow`/`pymsgbox` on some
systems, reinstall with:

```bash
pip install --upgrade pyautogui
```

## 4. Run

```bash
python main.py
```

The first run creates `settings.json`, `calibration.json`, and the
`logs/`, `recordings/`, `models/` folders (already present in the ZIP)
alongside `main.py`.

## 5. (Optional) VS Code setup

- Select the `venv` interpreter: `Ctrl+Shift+P` → *Python: Select Interpreter*.
- Recommended extensions: Python, Pylance.
- A `launch.json` is not required — `python main.py` runs directly from the
  integrated terminal.

## Uninstall / Reset

Delete `settings.json` and `calibration.json` from the project root to reset
all settings and calibration to defaults. Delete the `venv/` folder to remove
the Python environment.
