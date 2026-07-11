#!/usr/bin/env python3
"""
main.py
--------
Entry point for EyePilot AI: Intelligent Eye-Controlled PC Assistant.

Run with:
    python main.py
"""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from config import APP_NAME, APP_VERSION
from utils.logger import get_logger

logger = get_logger("main")


def _check_platform() -> None:
    if not sys.platform.startswith("win"):
        logger.warning(
            "EyePilot AI is designed and tested for Windows. Mouse control and "
            "screen recording may behave differently on %s.", sys.platform,
        )


def main() -> int:
    _check_platform()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

    try:
        from gui.main_window import MainWindow
    except Exception as exc:  # noqa: BLE001
        logger.exception("Fatal error while importing application modules")
        QMessageBox.critical(
            None, f"{APP_NAME} - Startup Error",
            f"Failed to start the application:\n\n{exc}\n\n"
            "Check that all dependencies from requirements.txt are installed "
            "and that a webcam is connected.",
        )
        return 1

    window = MainWindow()
    window.show()

    logger.info("%s v%s started.", APP_NAME, APP_VERSION)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
