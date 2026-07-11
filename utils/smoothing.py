"""
utils/smoothing.py
-------------------
Signal-smoothing helpers used to stabilise the eye-gaze -> cursor mapping.

Two filters are provided:

* ExponentialSmoother  - simple, cheap exponential moving average. Good
  default, controlled by a single alpha/smoothing_factor.
* OneEuroFilter        - adaptive filter that reduces jitter when the
  signal is slow-moving but stays responsive during fast movement.
  https://cristal.univ-lille.fr/~casiez/1euro/ (classic algorithm,
  reimplemented here from first principles, no external dependency).
"""

from __future__ import annotations

import math
import time
from typing import Optional, Tuple


class ExponentialSmoother:
    """1D/2D exponential moving average smoother."""

    def __init__(self, alpha: float = 0.35):
        """
        alpha: smoothing factor in [0, 1]. Higher alpha => more smoothing
        (slower, steadier), lower alpha => more responsive (twitchier).
        Internally we treat `alpha` as the weight given to the *previous*
        smoothed value, matching the semantics used by config.smoothing_factor.
        """
        self.alpha = max(0.0, min(alpha, 0.98))
        self._value: Optional[Tuple[float, float]] = None

    def set_alpha(self, alpha: float) -> None:
        self.alpha = max(0.0, min(alpha, 0.98))

    def reset(self) -> None:
        self._value = None

    @property
    def value(self) -> Optional[Tuple[float, float]]:
        """Peek the current smoothed value without feeding a new sample in."""
        return self._value

    def update(self, x: float, y: float) -> Tuple[float, float]:
        if self._value is None:
            self._value = (x, y)
            return self._value
        prev_x, prev_y = self._value
        new_x = self.alpha * prev_x + (1 - self.alpha) * x
        new_y = self.alpha * prev_y + (1 - self.alpha) * y
        self._value = (new_x, new_y)
        return self._value


class _LowPassFilter:
    """Internal single-value low-pass filter used by OneEuroFilter."""

    def __init__(self):
        self._initialized = False
        self._value = 0.0

    def apply(self, value: float, alpha: float) -> float:
        if not self._initialized:
            self._value = value
            self._initialized = True
        else:
            self._value = alpha * value + (1.0 - alpha) * self._value
        return self._value


class OneEuroFilter:
    """
    Adaptive low-pass filter: heavy smoothing when the signal barely moves
    (reduces jitter while the user is fixating), lighter smoothing when it
    moves quickly (keeps the cursor responsive during intentional saccades).
    """

    def __init__(self, freq: float = 30.0, min_cutoff: float = 1.0,
                 beta: float = 0.02, d_cutoff: float = 1.0):
        self.freq = freq
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff

        self._x_filter_x = _LowPassFilter()
        self._x_filter_y = _LowPassFilter()
        self._dx_filter_x = _LowPassFilter()
        self._dx_filter_y = _LowPassFilter()

        self._last_time: Optional[float] = None
        self._last_x: Optional[float] = None
        self._last_y: Optional[float] = None

    @staticmethod
    def _alpha(cutoff: float, freq: float) -> float:
        tau = 1.0 / (2 * math.pi * max(cutoff, 1e-5))
        te = 1.0 / max(freq, 1e-5)
        return 1.0 / (1.0 + tau / te)

    def reset(self) -> None:
        self.__init__(self.freq, self.min_cutoff, self.beta, self.d_cutoff)

    def update(self, x: float, y: float, timestamp: Optional[float] = None) -> Tuple[float, float]:
        now = timestamp if timestamp is not None else time.time()

        if self._last_time is not None:
            dt = now - self._last_time
            if dt > 0:
                self.freq = 1.0 / dt

        if self._last_x is None:
            dx, dy = 0.0, 0.0
        else:
            dx = (x - self._last_x) * self.freq
            dy = (y - self._last_y) * self.freq

        edx = self._dx_filter_x.apply(dx, self._alpha(self.d_cutoff, self.freq))
        edy = self._dx_filter_y.apply(dy, self._alpha(self.d_cutoff, self.freq))

        cutoff_x = self.min_cutoff + self.beta * abs(edx)
        cutoff_y = self.min_cutoff + self.beta * abs(edy)

        smoothed_x = self._x_filter_x.apply(x, self._alpha(cutoff_x, self.freq))
        smoothed_y = self._x_filter_y.apply(y, self._alpha(cutoff_y, self.freq))

        self._last_time = now
        self._last_x = x
        self._last_y = y

        return smoothed_x, smoothed_y


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(value, high))
