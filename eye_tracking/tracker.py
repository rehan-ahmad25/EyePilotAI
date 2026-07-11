"""
eye_tracking/tracker.py
------------------------
Wraps MediaPipe FaceMesh (with iris refinement) to provide:

* Per-frame facial landmark detection
* Eye-corner + iris-center extraction for both eyes
* A normalized gaze ratio (horizontal/vertical) per eye, averaged
* Eye-aspect-ratio (EAR) values consumed by blink_detection.detector

MediaPipe's refine_landmarks=True mode returns 478 landmarks, where indices
468-477 are the iris landmarks (468-472 right eye, 473-477 left eye in
MediaPipe's canonical topology). We use well-established index sets for the
eye contour (used both for EAR and for the gaze bounding box).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

try:
    import mediapipe as mp
    # NOTE: mediapipe versions 0.10.30+ (e.g. 0.10.31, 0.10.35) removed the
    # legacy Solutions Python API (mediapipe.python.solutions.*) from the
    # wheel entirely - see google-ai-edge/mediapipe issue #6192. This
    # project's requirements.txt pins `mediapipe==0.10.14`, a version
    # confirmed to still ship this API, which we import directly here
    # (bypassing `mp.solutions.x`, whose lazy-attribute shim is also
    # fragile across versions).
    from mediapipe.python.solutions import face_mesh as _mp_face_mesh_module
    from mediapipe.python.solutions import drawing_utils as _mp_drawing_module
    from mediapipe.python.solutions import drawing_styles as _mp_styles_module
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "mediapipe is required for eye tracking, and must be the version "
        "pinned in requirements.txt (mediapipe==0.10.14). Newer mediapipe "
        "releases (0.10.30+) removed the legacy Solutions API this module "
        "depends on. Install with: pip install mediapipe==0.10.14"
    ) from exc

from config import config
from utils.logger import get_logger
from utils.smoothing import ExponentialSmoother

logger = get_logger("eye_tracking")

# --------------------------------------------------------------------------- #
# MediaPipe FaceMesh landmark index sets (canonical topology, refine_landmarks=True)
# --------------------------------------------------------------------------- #

# Six-point eye contour used for EAR (matches classic dlib-style ordering:
# [outer_corner, top1, top2, inner_corner, bottom1, bottom2])
RIGHT_EYE_EAR = [33, 160, 158, 133, 153, 144]
LEFT_EYE_EAR = [362, 385, 387, 263, 373, 380]

# Wider eye contour used to build a bounding box for gaze-ratio estimation
RIGHT_EYE_CONTOUR = [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7]
LEFT_EYE_CONTOUR = [362, 398, 384, 385, 386, 387, 388, 466, 263, 249, 390, 373, 374, 380, 381, 382]

RIGHT_IRIS = [469, 470, 471, 472]
LEFT_IRIS = [474, 475, 476, 477]


@dataclass
class FaceLandmarksResult:
    found: bool
    landmarks_px: Optional[np.ndarray] = None  # (478, 2) pixel coords
    frame_w: int = 0
    frame_h: int = 0


@dataclass
class GazeResult:
    found: bool
    gaze_x: float = 0.5          # normalized horizontal gaze ratio, 0=left .. 1=right
    gaze_y: float = 0.5          # normalized vertical gaze ratio, 0=up .. 1=down
    left_ear: float = 0.35
    right_ear: float = 0.35
    left_eye_center: Optional[Tuple[int, int]] = None
    right_eye_center: Optional[Tuple[int, int]] = None
    left_iris_center: Optional[Tuple[int, int]] = None
    right_iris_center: Optional[Tuple[int, int]] = None


class EyeTracker:
    """
    Thin, stateful wrapper around MediaPipe FaceMesh that turns a raw BGR
    frame into a GazeResult (gaze ratios + per-eye EAR) each call.
    """

    def __init__(self, max_num_faces: int = 1, refine_landmarks: bool = True,
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        self._mp_face_mesh = _mp_face_mesh_module
        self._face_mesh = self._mp_face_mesh.FaceMesh(
            max_num_faces=max_num_faces,
            refine_landmarks=refine_landmarks,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._mp_drawing = _mp_drawing_module
        self._mp_styles = _mp_styles_module
        self._gaze_smoother = ExponentialSmoother(alpha=config.settings.gaze_smoothing)
        logger.info("MediaPipe FaceMesh initialized (refine_landmarks=%s)", refine_landmarks)

    # ------------------------------------------------------------------ #
    def close(self) -> None:
        self._face_mesh.close()

    # ------------------------------------------------------------------ #
    def process(self, frame_bgr: np.ndarray) -> FaceLandmarksResult:
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._face_mesh.process(rgb)

        if not results.multi_face_landmarks:
            return FaceLandmarksResult(found=False, frame_w=w, frame_h=h)

        face_landmarks = results.multi_face_landmarks[0]
        pts = np.array(
            [(lm.x * w, lm.y * h) for lm in face_landmarks.landmark],
            dtype=np.float32,
        )
        return FaceLandmarksResult(found=True, landmarks_px=pts, frame_w=w, frame_h=h)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _ear(points: np.ndarray, idx: List[int]) -> float:
        """Eye Aspect Ratio for a single eye given its 6-point contour."""
        p1, p2, p3, p4, p5, p6 = (points[i] for i in idx)
        vert1 = np.linalg.norm(p2 - p6)
        vert2 = np.linalg.norm(p3 - p5)
        horiz = np.linalg.norm(p1 - p4)
        if horiz < 1e-6:
            return 0.35
        return float((vert1 + vert2) / (2.0 * horiz))

    @staticmethod
    def _gaze_ratio_for_eye(points: np.ndarray, contour_idx: List[int],
                             iris_idx: List[int]) -> Tuple[float, float, Tuple[int, int], Tuple[int, int]]:
        contour_pts = points[contour_idx]
        iris_pts = points[iris_idx]

        x_min, y_min = contour_pts.min(axis=0)
        x_max, y_max = contour_pts.max(axis=0)

        iris_center = iris_pts.mean(axis=0)
        eye_center = contour_pts.mean(axis=0)

        width = max(x_max - x_min, 1e-6)
        height = max(y_max - y_min, 1e-6)

        gx = float((iris_center[0] - x_min) / width)
        gy = float((iris_center[1] - y_min) / height)

        return gx, gy, (int(eye_center[0]), int(eye_center[1])), (int(iris_center[0]), int(iris_center[1]))

    # ------------------------------------------------------------------ #
    def estimate_gaze(self, landmarks: FaceLandmarksResult) -> GazeResult:
        if not landmarks.found or landmarks.landmarks_px is None:
            self._gaze_smoother.reset()
            return GazeResult(found=False)

        pts = landmarks.landmarks_px

        left_ear = self._ear(pts, LEFT_EYE_EAR)
        right_ear = self._ear(pts, RIGHT_EYE_EAR)

        lgx, lgy, l_center, l_iris = self._gaze_ratio_for_eye(pts, LEFT_EYE_CONTOUR, LEFT_IRIS)
        rgx, rgy, r_center, r_iris = self._gaze_ratio_for_eye(pts, RIGHT_EYE_CONTOUR, RIGHT_IRIS)

        eye_gaze_x = (lgx + rgx) / 2.0
        eye_gaze_y = (lgy + rgy) / 2.0

        # Head/face position within the frame (0..1). A pure iris-in-socket
        # ratio only spans a few percent of its range in practice, so tiny
        # landmark-detection noise gets massively amplified once calibration
        # stretches that narrow range across the whole screen - this is what
        # causes a cursor to jitter wildly while barely leaving the center.
        # Blending in head position (which has a much larger, steadier range
        # of motion for a normal desk webcam) fixes that; head_influence
        # controls how much of the final signal comes from head position
        # vs. pure eye-iris position.
        frame_w = max(landmarks.frame_w, 1)
        frame_h = max(landmarks.frame_h, 1)
        head_x = ((l_center[0] + r_center[0]) / 2.0) / frame_w
        head_y = ((l_center[1] + r_center[1]) / 2.0) / frame_h

        w = config.settings.head_influence
        combined_x = w * head_x + (1 - w) * eye_gaze_x
        combined_y = w * head_y + (1 - w) * eye_gaze_y

        # While either eye is closed (mid-wink/blink), that eye's contour
        # collapses and skews both the eye-gaze ratio and the head-position
        # estimate - feeding this into the smoother would otherwise make the
        # cursor visibly jump right as a click gesture starts. So we freeze
        # the gaze signal at its last known-good (both-eyes-open) value for
        # the duration of the gesture instead of updating it with noisy data.
        both_eyes_open = (
            left_ear >= config.settings.ear_threshold
            and right_ear >= config.settings.ear_threshold
        )

        if both_eyes_open:
            self._gaze_smoother.set_alpha(config.settings.gaze_smoothing)
            smooth_x, smooth_y = self._gaze_smoother.update(combined_x, combined_y)
        else:
            frozen = self._gaze_smoother.value
            smooth_x, smooth_y = frozen if frozen is not None else (combined_x, combined_y)

        return GazeResult(
            found=True,
            gaze_x=smooth_x,
            gaze_y=smooth_y,
            left_ear=left_ear,
            right_ear=right_ear,
            left_eye_center=l_center,
            right_eye_center=r_center,
            left_iris_center=l_iris,
            right_iris_center=r_iris,
        )

    # ------------------------------------------------------------------ #
    def draw_landmarks(self, frame_bgr: np.ndarray, landmarks: FaceLandmarksResult,
                        gaze: Optional[GazeResult] = None) -> np.ndarray:
        """Draw eye contours + iris centers on a copy of the frame for the GUI preview."""
        if not landmarks.found or landmarks.landmarks_px is None:
            return frame_bgr

        out = frame_bgr.copy()
        pts = landmarks.landmarks_px.astype(int)

        for idx_set, color in ((LEFT_EYE_CONTOUR, (0, 255, 120)), (RIGHT_EYE_CONTOUR, (0, 255, 120))):
            poly = pts[idx_set]
            cv2.polylines(out, [poly.reshape(-1, 1, 2)], isClosed=True, color=color, thickness=1)

        if gaze and gaze.found:
            if gaze.left_iris_center:
                cv2.circle(out, gaze.left_iris_center, 2, (0, 140, 255), -1)
            if gaze.right_iris_center:
                cv2.circle(out, gaze.right_iris_center, 2, (0, 140, 255), -1)

        return out
