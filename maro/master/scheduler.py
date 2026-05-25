"""Task scheduler: assigns tasks to workers using weighted scoring."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from maro.models.device_profile import DeviceProfile
from maro.models.task import Task

logger = logging.getLogger(__name__)


@dataclass
class WorkerInfo:
    """Tracks a connected worker's current state for scheduling decisions."""

    name: str
    profile: DeviceProfile
    token_balance: float = 100.0
    cpu_percent: float = 0.0
    temperature: float = 25.0
    ram_used_gb: float = 0.0
    current_task_id: str = ""
    current_task_type: str = ""
    suspended: bool = False  # True if overheating — no task assignment


class Scheduler:
    """Weighted-score task scheduler."""

    def __init__(
        self,
        w_token: float = 0.3,
        w_cpu: float = 0.25,
        w_thermal: float = 0.25,
        w_capability: float = 0.2,
        temp_threshold: float = 85.0,
        temp_danger: float = 95.0,
    ) -> None:
        self.w_token = w_token
        self.w_cpu = w_cpu
        self.w_thermal = w_thermal
        self.w_capability = w_capability
        self.temp_threshold = temp_threshold
        self.temp_danger = temp_danger

    def select_worker(self, task: Task, workers: dict[str, WorkerInfo]) -> str | None:
        """Select the best worker for a task.

        Returns worker name or None if no suitable worker found.
        """
        candidates = {
            name: w for name, w in workers.items()
            if not w.suspended and not w.current_task_id
        }

        if not candidates:
            return None

        scores: dict[str, float] = {}
        for name, w in candidates.items():
            scores[name] = self._score(task, w)

        best = max(scores, key=scores.get)  # type: ignore[arg-type]
        logger.debug(
            "Scheduling scores for task %s: %s → best: %s",
            task.task_id,
            {n: f"{s:.2f}" for n, s in scores.items()},
            best,
        )
        return best

    def _score(self, task: Task, worker: WorkerInfo) -> float:
        """Compute weighted score for a worker-task pair."""
        # Token score: normalized 0-1
        token_score = min(worker.token_balance / 200.0, 1.0)

        # Available CPU: inverse of current utilization
        available_cpu = max(0, 100 - worker.cpu_percent) / 100.0

        # Thermal headroom: how far from threshold
        if worker.temperature >= self.temp_danger:
            thermal_headroom = 0.0
        elif worker.temperature >= self.temp_threshold:
            thermal_headroom = 0.2
        else:
            thermal_headroom = (self.temp_threshold - worker.temperature) / self.temp_threshold

        # Device capability: does the device meet the task requirements?
        cpu_ok = worker.profile.cpu_cores >= task.cpu_need
        ram_ok = worker.profile.ram_gb >= task.ram_need_gb
        capability = 1.0 if (cpu_ok and ram_ok) else 0.3 if (cpu_ok or ram_ok) else 0.0

        return (
            token_score * self.w_token
            + available_cpu * self.w_cpu
            + thermal_headroom * self.w_thermal
            + capability * self.w_capability
        )
