"""Simulated sensor: reads state from the device simulator."""

from __future__ import annotations

from maro.simulation.device_simulator import DeviceSimulator, DeviceState


class Sensor:
    """Reads simulated device metrics."""

    def __init__(self, simulator: DeviceSimulator) -> None:
        self.simulator = simulator

    def read(self, dt: float = 1.0) -> DeviceState:
        """Read current device state (advances simulation by dt)."""
        return self.simulator.update(dt)

    @property
    def temperature(self) -> float:
        return self.simulator.state.temperature

    @property
    def cpu_percent(self) -> float:
        return self.simulator.state.cpu_percent

    @property
    def ram_used(self) -> float:
        return self.simulator.state.ram_used_gb
