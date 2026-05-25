"""Token reward/penalty engine."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class TokenEvent:
    """Record of a token change."""

    worker_name: str
    amount: float
    reason: str
    new_balance: float


class TokenManager:
    """Manages token balances and applies reward/penalty rules."""

    def __init__(
        self,
        temp_threshold: float = 85.0,
        temp_danger: float = 95.0,
        high_cpu_threshold: float = 90.0,
        cool_temp: float = 60.0,
    ) -> None:
        self.balances: dict[str, float] = {}
        self.temp_threshold = temp_threshold
        self.temp_danger = temp_danger
        self.high_cpu_threshold = high_cpu_threshold
        self.cool_temp = cool_temp
        self.events: list[TokenEvent] = []
        # Track high-CPU duration per worker
        self._high_cpu_since: dict[str, float] = {}

    def register(self, worker_name: str, initial_balance: float) -> None:
        """Register a new worker with starting balance."""
        self.balances[worker_name] = initial_balance
        self._high_cpu_since[worker_name] = 0.0

    def get_balance(self, worker_name: str) -> float:
        return self.balances.get(worker_name, 0.0)

    def _apply(self, worker_name: str, amount: float, reason: str) -> TokenEvent | None:
        if worker_name not in self.balances:
            return None
        self.balances[worker_name] += amount
        event = TokenEvent(
            worker_name=worker_name,
            amount=amount,
            reason=reason,
            new_balance=self.balances[worker_name],
        )
        self.events.append(event)
        logger.info("Token %s: %s %+.1f → %.1f (%s)",
                     worker_name, "reward" if amount > 0 else "penalty",
                     amount, event.new_balance, reason)
        return event

    def reward_task_success(self, worker_name: str, reward: float, speed_bonus: float = 0.0) -> TokenEvent | None:
        """Reward for successful task completion."""
        total = reward + speed_bonus
        return self._apply(worker_name, total, f"完成任务 +{reward:.0f}" + (f" 速度奖励 +{speed_bonus:.0f}" if speed_bonus else ""))

    def penalty_timeout(self, worker_name: str) -> TokenEvent | None:
        """Penalty for task timeout."""
        return self._apply(worker_name, -20.0, "任务超时")

    def check_temperature(self, worker_name: str, temperature: float) -> list[TokenEvent]:
        """Check temperature and apply penalties/rewards. Returns list of events."""
        events = []
        if temperature >= self.temp_danger:
            ev = self._apply(worker_name, -20.0, f"温度超过危险线({temperature:.0f}°C)")
            if ev:
                events.append(ev)
        elif temperature >= self.temp_threshold:
            ev = self._apply(worker_name, -5.0, f"温度超阈值({temperature:.0f}°C)")
            if ev:
                events.append(ev)
        elif temperature < self.cool_temp:
            ev = self._apply(worker_name, +5.0, "主动降温奖励")
            if ev:
                events.append(ev)
        return events

    def check_cpu(self, worker_name: str, cpu_percent: float, dt: float) -> TokenEvent | None:
        """Check sustained high CPU. Call each tick."""
        if cpu_percent > self.high_cpu_threshold:
            self._high_cpu_since[worker_name] = self._high_cpu_since.get(worker_name, 0.0) + dt
            if self._high_cpu_since[worker_name] >= 30.0:
                self._high_cpu_since[worker_name] = 0.0
                return self._apply(worker_name, -2.0, "CPU持续高占用")
        else:
            self._high_cpu_since[worker_name] = 0.0
        return None

    def reward_idle(self, worker_name: str) -> TokenEvent | None:
        """Reward for staying idle and ready."""
        return self._apply(worker_name, +1.0, "空闲待命奖励")

    def is_suspended(self, worker_name: str, temperature: float) -> bool:
        """Whether the worker should be suspended from receiving tasks."""
        return temperature >= self.temp_danger

    def recent_events(self, n: int = 10) -> list[TokenEvent]:
        """Get the N most recent events."""
        return self.events[-n:]
