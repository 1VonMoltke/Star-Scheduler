"""Device simulator: combines thermal model + load generation to simulate a device."""

from __future__ import annotations

from dataclasses import dataclass, field

from maro.models.device_profile import DeviceProfile
from maro.simulation.load_generator import generate_load_curve
from maro.simulation.thermal_model import ThermalModel
from maro.models.task import Task, TaskType


@dataclass
class DeviceState:
    """Current simulated state of a device."""

    cpu_percent: float = 0.0
    temperature: float = 25.0
    ram_used_gb: float = 0.0
    active_cores: int = 0


class DeviceSimulator:
    """Simulates a single device's physical behavior over time."""

    def __init__(self, profile: DeviceProfile) -> None:
        self.profile = profile
        self.thermal = ThermalModel(
            thermal_capacity=profile.thermal_capacity,
            thermal_mass=profile.thermal_mass,
        )
        self.state = DeviceState(
            temperature=self.thermal.state.temperature,
        )
        self._load_curve: list[float] = []
        self._curve_index: int = 0
        self._idle_cpu = 0.0
        self._elapsed = 0.0

    def start_task(self, task: Task) -> None:
        """Begin simulating a task — generates load curve and starts execution."""
        self._load_curve = generate_load_curve(task.task_type, task.duration)
        self._curve_index = 0
        self.state.ram_used_gb = min(task.ram_need_gb, self.profile.ram_gb * 0.9)
        self.state.active_cores = min(task.cpu_need, self.profile.cpu_cores)

    def update(self, dt: float = 1.0) -> DeviceState:
        """Advance simulation by dt seconds.

        Returns updated device state.
        """
        self._elapsed += dt

        if self._load_curve and self._curve_index < len(self._load_curve):
            self.state.cpu_percent = self._load_curve[self._curve_index]
            self._curve_index += 1
            if self._curve_index >= len(self._load_curve):
                # Task finished, clear load curve
                self._load_curve = []
                self._curve_index = 0
        else:
            # Idle: low background CPU with small random fluctuation
            self.state.cpu_percent = self._idle_cpu
            self._idle_cpu = max(0, self._idle_cpu + (2.0 - self._idle_cpu) * 0.05)
            self.state.cpu_percent += __import__("random").gauss(0, 1)
            self.state.cpu_percent = max(0, min(15, self.state.cpu_percent))
            self.state.ram_used_gb = max(0, self.state.ram_used_gb - 0.1)
            self.state.active_cores = 0

        # Update temperature
        self.state.temperature = self.thermal.update(
            dt, self.state.cpu_percent, self.profile.cpu_base_freq_ghz
        )
        return self.state

    def reset(self) -> None:
        """Reset simulator to idle state."""
        self._load_curve = []
        self._curve_index = 0
        self.thermal.reset()
        self.state = DeviceState(temperature=self.thermal.state.temperature)

    @property
    def is_executing(self) -> bool:
        return len(self._load_curve) > 0 and self._curve_index < len(self._load_curve)
