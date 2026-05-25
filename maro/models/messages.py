"""WebSocket message protocol definitions."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class MessageType(str, Enum):
    REGISTER = "register"
    HEARTBEAT = "heartbeat"
    STATUS_REPORT = "status_report"
    TASK_ASSIGN = "task_assign"
    TASK_RESULT = "task_result"
    TOKEN_UPDATE = "token_update"


@dataclass
class Message:
    """Base message with a type discriminator."""

    type: MessageType = MessageType.HEARTBEAT

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=str)

    @staticmethod
    def from_json(raw: str) -> Message:
        data = json.loads(raw)
        msg_type = MessageType(data["type"])
        cls = _TYPE_MAP[msg_type]
        return cls(**{k: v for k, v in data.items() if k != "type"})


@dataclass
class RegisterMessage(Message):
    """Worker -> Master: on connect, carries device profile."""

    type: MessageType = field(default=MessageType.REGISTER, init=False)
    name: str = ""
    cpu_cores: int = 0
    cpu_base_freq_ghz: float = 0.0
    ram_gb: int = 0
    thermal_capacity: float = 0.0
    base_token_balance: float = 0.0


@dataclass
class HeartbeatMessage(Message):
    """Bidirectional: keep-alive. Worker attaches brief status."""

    type: MessageType = field(default=MessageType.HEARTBEAT, init=False)
    name: str = ""
    cpu_percent: float = 0.0
    temperature: float = 0.0
    token_balance: float = 0.0
    current_task: str = ""


@dataclass
class StatusReportMessage(Message):
    """Worker -> Master: detailed status."""

    type: MessageType = field(default=MessageType.STATUS_REPORT, init=False)
    name: str = ""
    cpu_percent: float = 0.0
    cpu_cores_active: int = 0
    temperature: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    token_balance: float = 0.0
    current_task_id: str = ""
    current_task_type: str = ""
    current_task_progress: float = 0.0
    uptime_seconds: float = 0.0


@dataclass
class TaskAssignMessage(Message):
    """Master -> Worker: assign a task."""

    type: MessageType = field(default=MessageType.TASK_ASSIGN, init=False)
    task_id: str = ""
    task_type: str = ""
    duration: float = 0.0
    cpu_need: int = 1
    ram_need_gb: float = 1.0
    description: str = ""


@dataclass
class TaskResultMessage(Message):
    """Worker -> Master: task completion/failure report."""

    type: MessageType = field(default=MessageType.TASK_RESULT, init=False)
    task_id: str = ""
    task_type: str = ""
    success: bool = True
    elapsed: float = 0.0
    worker_name: str = ""
    error: str = ""


@dataclass
class TokenUpdateMessage(Message):
    """Master -> Worker: token reward/penalty notification."""

    type: MessageType = field(default=MessageType.TOKEN_UPDATE, init=False)
    amount: float = 0.0
    reason: str = ""
    new_balance: float = 0.0


_TYPE_MAP: dict[MessageType, type[Message]] = {
    MessageType.REGISTER: RegisterMessage,
    MessageType.HEARTBEAT: HeartbeatMessage,
    MessageType.STATUS_REPORT: StatusReportMessage,
    MessageType.TASK_ASSIGN: TaskAssignMessage,
    MessageType.TASK_RESULT: TaskResultMessage,
    MessageType.TOKEN_UPDATE: TokenUpdateMessage,
}
