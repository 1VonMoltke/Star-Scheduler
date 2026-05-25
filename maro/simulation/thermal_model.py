"""Thermal model simulating device temperature changes.

Physics:
  dT/dt = (heat_generated - heat_dissipated) / thermal_mass

  heat_generated  ~ CPU_utilization * freq * power_factor
  heat_dissipated ~ (T_current - T_ambient) * cooling_coefficient * thermal_capacity

Uses Newton's law of cooling with stochastic perturbations.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


AMBIENT_TEMP = 25.0  # °C baseline
POWER_FACTOR = 0.5   # Watts per %CPU per GHz
COOLING_COEFF = 0.05  # heat dissipation rate


@dataclass
class ThermalState:
    """Current thermal state of a device."""

    temperature: float = AMBIENT_TEMP
    ambient_temp: float = AMBIENT_TEMP
    heat_accumulated: float = 0.0


class ThermalModel:
    """Simulates temperature dynamics for a single device."""

    def __init__(
        self,
        thermal_capacity: float = 1.0,
        thermal_mass: float = 2.0,
        ambient_temp: float = AMBIENT_TEMP,
    ) -> None:
        self.thermal_capacity = thermal_capacity
        self.thermal_mass = thermal_mass
        self.state = ThermalState(temperature=ambient_temp, ambient_temp=ambient_temp)
        self._time = 0.0

    def update(self, dt: float, cpu_percent: float, cpu_freq_ghz: float = 2.0) -> float:
        """Advance the thermal model by dt seconds.

        Args:
            dt: time step in seconds
            cpu_percent: current CPU utilization (0-100)
            cpu_freq_ghz: current CPU frequency

        Returns:
            New temperature in °C.
        """
        self._time += dt

        # Heat generated: proportional to CPU load and frequency
        heat_generated = (cpu_percent / 100.0) * cpu_freq_ghz * POWER_FACTOR

        # Ambient temperature fluctuation: sine wave + noise
        ambient = self.state.ambient_temp + 2.0 * math.sin(self._time * 0.01) + random.gauss(0, 0.3)

        # Cooling efficiency perturbation (fan speed, dust, etc.)
        cooling_efficiency = self.thermal_capacity * (1.0 + random.gauss(0, 0.05))
        cooling_efficiency = max(0.1, cooling_efficiency)

        # Heat dissipated (Newton's cooling law)
        heat_dissipated = (self.state.temperature - ambient) * COOLING_COEFF * cooling_efficiency

        # Temperature change
        dT = (heat_generated - heat_dissipated) * dt / self.thermal_mass

        # 5% chance of sudden cooling anomaly (thermal spike)
        if random.random() < 0.05:
            dT += random.uniform(2.0, 5.0)

        self.state.temperature += dT
        # Temperature cannot drop below ambient
        self.state.temperature = max(ambient, self.state.temperature)

        return self.state.temperature

    def reset(self) -> None:
        """Reset to ambient temperature."""
        self.state.temperature = self.state.ambient_temp
        self._time = 0.0
