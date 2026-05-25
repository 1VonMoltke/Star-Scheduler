"""Tests for the task scheduler."""

import pytest

from maro.master.scheduler import Scheduler, WorkerInfo
from maro.models.device_profile import DeviceProfile
from maro.models.task import Task, TaskType


def _make_worker(name: str, **overrides) -> WorkerInfo:
    defaults = dict(
        name=name,
        profile=DeviceProfile(
            name=name,
            cpu_cores=4,
            cpu_base_freq_ghz=2.5,
            ram_gb=8,
            thermal_capacity=1.0,
        ),
    )
    defaults.update(overrides)
    return WorkerInfo(**defaults)


class TestScheduler:
    def test_selects_idle_worker(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)

        busy = _make_worker("busy", current_task_id="t1")
        idle = _make_worker("idle")

        result = scheduler.select_worker(task, {"busy": busy, "idle": idle})
        assert result == "idle"

    def test_prefers_higher_token(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)

        rich = _make_worker("rich", token_balance=200.0)
        poor = _make_worker("poor", token_balance=10.0)

        result = scheduler.select_worker(task, {"rich": rich, "poor": poor})
        assert result == "rich"

    def test_prefers_lower_cpu(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)

        loaded = _make_worker("loaded", cpu_percent=90.0)
        free = _make_worker("free", cpu_percent=10.0)

        result = scheduler.select_worker(task, {"loaded": loaded, "free": free})
        assert result == "free"

    def test_prefers_cooler_worker(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)

        hot = _make_worker("hot", temperature=90.0)
        cool = _make_worker("cool", temperature=40.0)

        result = scheduler.select_worker(task, {"hot": hot, "cool": cool})
        assert result == "cool"

    def test_skips_suspended_worker(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)

        suspended = _make_worker("suspended", suspended=True)
        available = _make_worker("available")

        result = scheduler.select_worker(task, {"suspended": suspended, "available": available})
        assert result == "available"

    def test_returns_none_if_no_available(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)

        busy = _make_worker("busy", current_task_id="t1")
        suspended = _make_worker("suspended", suspended=True)

        result = scheduler.select_worker(task, {"busy": busy, "suspended": suspended})
        assert result is None

    def test_returns_none_if_no_workers(self):
        scheduler = Scheduler()
        task = Task(task_type=TaskType.COMPUTE, cpu_need=2, ram_need_gb=2.0)
        result = scheduler.select_worker(task, {})
        assert result is None

    def test_prefers_capable_worker(self):
        scheduler = Scheduler()
        # Heavy task
        task = Task(task_type=TaskType.COMPILE, cpu_need=8, ram_need_gb=16.0)

        weak = _make_worker("weak")
        weak.profile.cpu_cores = 2
        weak.profile.ram_gb = 4

        strong = _make_worker("strong")
        strong.profile.cpu_cores = 8
        strong.profile.ram_gb = 16

        result = scheduler.select_worker(task, {"weak": weak, "strong": strong})
        assert result == "strong"
