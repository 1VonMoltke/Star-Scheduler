"""Device capability profile for simulated workers."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class DeviceProfile:
    """Represents a simulated 'old device' with varied capabilities."""

    name: str
    cpu_cores: int
    cpu_base_freq_ghz: float
    ram_gb: int
    thermal_capacity: float  # 0.5 (poor cooling) to 1.5 (good cooling)
    base_token_balance: float = 100.0

    @staticmethod
    def random(name: str) -> DeviceProfile:
        """Generate a random profile simulating an old/used device."""
        return DeviceProfile(
            name=name,
            cpu_cores=random.randint(2, 8),
            cpu_base_freq_ghz=round(random.uniform(1.5, 3.0), 2),
            ram_gb=random.choice([4, 6, 8, 12, 16]),
            thermal_capacity=round(random.uniform(0.5, 1.5), 2),
            base_token_balance=round(random.uniform(50.0, 150.0), 1),
        )

    @property
    def max_cpu_load(self) -> float:
        """Maximum aggregate CPU load (cores * freq)."""
        return self.cpu_cores * self.cpu_base_freq_ghz

    @property
    def thermal_mass(self) -> float:
        """Thermal inertia factor — larger = slower temperature changes."""
        return 0.8 + 0.2 * self.cpu_cores + 0.1 * self.ram_gb / 4.0
