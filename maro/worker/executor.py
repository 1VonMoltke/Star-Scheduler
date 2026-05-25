"""Worker-side task executor — simulates task execution."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from maro.models.task import Task
from maro.simulation.device_simulator import DeviceSimulator

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """Result of a simulated task execution."""

    task_id: str
    task_type: str
    success: bool
    elapsed: float
    error: str = ""


class Executor:
    """Executes simulated tasks on a device."""

    def __init__(self, simulator: DeviceSimulator) -> None:
        self.simulator = simulator
        self.current_task: Task | None = None
        self._start_time: float = 0.0
        self._progress: float = 0.0

    @property
    def is_busy(self) -> bool:
        return self.current_task is not None

    @property
    def progress(self) -> float:
        if self.current_task is None:
            return 0.0
        elapsed = time.monotonic() - self._start_time
        return min(1.0, elapsed / self.current_task.duration)

    def start(self, task: Task) -> None:
        """Begin executing a task."""
        if self.is_busy:
            logger.warning("Executor busy, cannot start task %s", task.task_id)
            return
        self.current_task = task
        self._start_time = time.monotonic()
        self._progress = 0.0
        self.simulator.start_task(task)
        logger.info("Started task %s (%s) duration=%.1fs", task.task_id, task.task_type, task.duration)

    def tick(self) -> ExecutionResult | None:
        """Call every tick to check completion.

        Returns ExecutionResult if a task just completed, else None.
        """
        if self.current_task is None:
            return None

        elapsed = time.monotonic() - self._start_time
        self._progress = min(1.0, elapsed / self.current_task.duration)

        if not self.simulator.is_executing:
            # Load curve exhausted — task done
            task = self.current_task
            self.current_task = None
            success = elapsed < task.timeout
            result = ExecutionResult(
                task_id=task.task_id,
                task_type=task.task_type.value,
                success=success,
                elapsed=round(elapsed, 1),
                error="" if success else "Timeout",
            )
            logger.info("Task %s %s in %.1fs", task.task_id,
                        "completed" if success else "FAILED", elapsed)
            return result

        if elapsed >= self.current_task.timeout:
            task = self.current_task
            self.current_task = None
            result = ExecutionResult(
                task_id=task.task_id,
                task_type=task.task_type.value,
                success=False,
                elapsed=round(elapsed, 1),
                error="Timeout",
            )
            logger.info("Task %s TIMED OUT after %.1fs", task.task_id, elapsed)
            return result

        return None
