"""Tests for the token manager."""

import pytest

from maro.master.token_manager import TokenManager


class TestTokenManager:
    def test_register_and_balance(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        assert tm.get_balance("w1") == 100.0

    def test_reward_task_success(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        ev = tm.reward_task_success("w1", reward=30.0)
        assert ev is not None
        assert ev.new_balance == 130.0

    def test_reward_with_speed_bonus(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        ev = tm.reward_task_success("w1", reward=30.0, speed_bonus=5.0)
        assert ev is not None
        assert ev.new_balance == 135.0

    def test_penalty_timeout(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        ev = tm.penalty_timeout("w1")
        assert ev is not None
        assert ev.new_balance == 80.0

    def test_temperature_over_threshold(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        events = tm.check_temperature("w1", 87.0)
        assert len(events) == 1
        assert events[0].amount == -5.0
        assert events[0].new_balance == 95.0

    def test_temperature_over_danger(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        events = tm.check_temperature("w1", 96.0)
        assert len(events) == 1
        assert events[0].amount == -20.0

    def test_cool_reward(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        events = tm.check_temperature("w1", 55.0)
        assert len(events) == 1
        assert events[0].amount == +5.0

    def test_normal_temp_no_change(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        events = tm.check_temperature("w1", 70.0)
        assert len(events) == 0

    def test_high_cpu_sustained(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        # Accumulate 30 seconds of high CPU
        for _ in range(30):
            ev = tm.check_cpu("w1", 95.0, dt=1.0)
        assert ev is not None
        assert ev.amount == -2.0

    def test_idle_reward(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        ev = tm.reward_idle("w1")
        assert ev is not None
        assert ev.new_balance == 101.0

    def test_suspended_at_danger_temp(self):
        tm = TokenManager()
        assert tm.is_suspended("w1", 96.0) is True
        assert tm.is_suspended("w1", 85.0) is False
        assert tm.is_suspended("w1", 70.0) is False

    def test_recent_events(self):
        tm = TokenManager()
        tm.register("w1", 100.0)
        for _ in range(15):
            tm.reward_idle("w1")
        recent = tm.recent_events(5)
        assert len(recent) == 5

    def test_unknown_worker_returns_none(self):
        tm = TokenManager()
        assert tm.get_balance("unknown") == 0.0
        assert tm.reward_task_success("unknown", 10.0) is None
