"""Cluster state monitor: aggregates worker status for display."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class WorkerStatus:
    """Snapshot of a worker's state for monitoring."""

    name: str
    status: str = "idle"  # idle, running, hot, danger
    cpu_percent: float = 0.0
    temperature: float = 25.0
    token_balance: float = 100.0
    current_task: str = ""
    cpu_cores: int = 4
    ram_gb: int = 8
    last_heartbeat: float = 0.0


@dataclass
class ClusterEvent:
    """An event in the cluster timeline."""

    timestamp: float
    message: str


class Monitor:
    """Aggregates and stores cluster state."""

    def __init__(self, max_events: int = 100) -> None:
        self.workers: dict[str, WorkerStatus] = {}
        self.events: list[ClusterEvent] = []
        self.max_events = max_events

    def update_worker(
        self,
        name: str,
        cpu_percent: float,
        temperature: float,
        token_balance: float,
        current_task: str = "",
        cpu_cores: int = 4,
        ram_gb: int = 8,
    ) -> None:
        """Update a worker's status snapshot."""
        if temperature >= 95:
            status = "danger"
        elif temperature >= 85:
            status = "hot"
        elif current_task:
            status = "running"
        else:
            status = "idle"

        self.workers[name] = WorkerStatus(
            name=name,
            status=status,
            cpu_percent=cpu_percent,
            temperature=temperature,
            token_balance=token_balance,
            current_task=current_task,
            cpu_cores=cpu_cores,
            ram_gb=ram_gb,
            last_heartbeat=time.time(),
        )

    def add_event(self, message: str) -> None:
        """Record a cluster event."""
        self.events.append(ClusterEvent(timestamp=time.time(), message=message))
        if len(self.events) > self.max_events:
            self.events = self.events[-self.max_events:]

    def remove_worker(self, name: str) -> None:
        self.workers.pop(name, None)

    def recent_events(self, n: int = 5) -> list[ClusterEvent]:
        return self.events[-n:]

    @property
    def online_count(self) -> int:
        now = time.time()
        return sum(1 for w in self.workers.values() if now - w.last_heartbeat < 10)
