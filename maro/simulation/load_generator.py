"""Load curve generator for simulated tasks.

Generates CPU utilization time-series for each task type using
piecewise functions with Perlin-like noise for natural variation.
"""

from __future__ import annotations

import math
import random
from typing import List

import numpy as np

from maro.models.task import TaskType

# Load profile parameters per task type
_LOAD_PARAMS = {
    TaskType.COMPILE: {
        "baseline": 0.85,
        "amplitude": 0.10,
        "ramp_up": 0.1,     # fraction of duration for ramp-up
        "ramp_down": 0.1,   # fraction of duration for ramp-down
        "noise_amp": 0.05,
    },
    TaskType.LLM_INFERENCE: {
        "baseline": 0.40,
        "amplitude": 0.08,
        "ramp_up": 0.05,
        "ramp_down": 0.15,
        "noise_amp": 0.04,
    },
    TaskType.COMPUTE: {
        "baseline": 0.55,
        "amplitude": 0.12,
        "ramp_up": 0.08,
        "ramp_down": 0.12,
        "noise_amp": 0.06,
    },
    TaskType.IO_INTENSIVE: {
        "baseline": 0.20,
        "amplitude": 0.08,
        "ramp_up": 0.1,
        "ramp_down": 0.15,
        "noise_amp": 0.03,
    },
}


def _smooth_noise(length: int, noise_amp: float, octaves: int = 3) -> np.ndarray:
    """Generate smooth Perlin-like noise using interpolated random values."""
    result = np.zeros(length)
    for octave in range(octaves):
        freq = 2 ** octave
        amp = noise_amp / (1.5 ** octave)
        # Generate control points at lower frequency
        n_points = max(2, length // max(1, 8 // freq))
        control = np.random.randn(n_points) * amp
        # Interpolate to full length
        x_control = np.linspace(0, length - 1, n_points)
        x_full = np.arange(length)
        interpolated = np.interp(x_full, x_control, control)
        result += interpolated
    return result


def generate_load_curve(task_type: TaskType, duration: float, step: float = 1.0) -> List[float]:
    """Generate a CPU utilization time-series for a task.

    Args:
        task_type: type of task
        duration: total duration in seconds
        step: time step resolution in seconds

    Returns:
        List of CPU utilization values (0-100 %) at each step.
    """
    params = _LOAD_PARAMS[task_type]
    n_steps = max(1, int(duration / step))
    t = np.linspace(0, 1, n_steps)

    baseline = params["baseline"]
    amplitude = params["amplitude"]
    ramp_up_end = params["ramp_up"]
    ramp_down_start = 1.0 - params["ramp_down"]

    # Piecewise envelope: ramp up → sustained → ramp down
    envelope = np.ones(n_steps)
    ramp_up_mask = t < ramp_up_end
    ramp_down_mask = t > ramp_down_start
    envelope[ramp_up_mask] = t[ramp_up_mask] / ramp_up_end
    envelope[ramp_down_mask] = (1.0 - t[ramp_down_mask]) / (1.0 - ramp_down_start)

    # Sustained level with some variation
    curve = baseline + amplitude * np.sin(2 * math.pi * t * 2.5)
    curve *= envelope

    # Add smooth noise
    if n_steps > 1:
        noise = _smooth_noise(n_steps, params["noise_amp"])
        curve += noise

    # Clamp to [0, 1] then scale to percentage
    curve = np.clip(curve, 0.0, 1.0)
    return [round(float(v) * 100, 1) for v in curve]
