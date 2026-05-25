"""Tests for the thermal model."""

import math
import pytest

from maro.simulation.thermal_model import ThermalModel, AMBIENT_TEMP


class TestThermalModel:
    def test_starts_at_ambient(self):
        model = ThermalModel()
        assert model.state.temperature == AMBIENT_TEMP

    def test_temperature_increases_under_load(self):
        model = ThermalModel()
        temp = model.state.temperature
        for _ in range(50):
            temp = model.update(dt=1.0, cpu_percent=100.0, cpu_freq_ghz=2.0)
        assert temp > AMBIENT_TEMP

    def test_temperature_decreases_when_idle(self):
        model = ThermalModel()
        # Heat up first
        for _ in range(100):
            model.update(dt=1.0, cpu_percent=100.0, cpu_freq_ghz=2.0)
        hot_temp = model.state.temperature
        # Then go idle
        for _ in range(200):
            model.update(dt=1.0, cpu_percent=0.0, cpu_freq_ghz=0.0)
        assert model.state.temperature < hot_temp

    def test_temperature_does_not_drop_below_ambient(self):
        model = ThermalModel()
        for _ in range(500):
            model.update(dt=1.0, cpu_percent=0.0, cpu_freq_ghz=0.0)
        # Should not go significantly below ambient
        assert model.state.temperature >= AMBIENT_TEMP - 5.0

    def test_higher_load_produces_higher_temp(self):
        model_low = ThermalModel(thermal_capacity=1.0)
        model_high = ThermalModel(thermal_capacity=1.0)
        for _ in range(100):
            model_low.update(dt=1.0, cpu_percent=20.0, cpu_freq_ghz=2.0)
            model_high.update(dt=1.0, cpu_percent=90.0, cpu_freq_ghz=2.0)
        assert model_high.state.temperature > model_low.state.temperature

    def test_better_cooling_keeps_temp_lower(self):
        model_good = ThermalModel(thermal_capacity=1.5)  # good cooling
        model_bad = ThermalModel(thermal_capacity=0.5)   # poor cooling
        for _ in range(100):
            model_good.update(dt=1.0, cpu_percent=80.0, cpu_freq_ghz=2.0)
            model_bad.update(dt=1.0, cpu_percent=80.0, cpu_freq_ghz=2.0)
        assert model_good.state.temperature < model_bad.state.temperature

    def test_reset(self):
        model = ThermalModel()
        for _ in range(50):
            model.update(dt=1.0, cpu_percent=100.0, cpu_freq_ghz=3.0)
        assert model.state.temperature > AMBIENT_TEMP
        model.reset()
        assert model.state.temperature == AMBIENT_TEMP
