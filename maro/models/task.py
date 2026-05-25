"""Task definitions for the orchestrator."""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from enum import Enum


class TaskType(str, Enum):
    COMPILE = "compile"
    LLM_INFERENCE = "llm_inference"
    COMPUTE = "compute"
    IO_INTENSIVE = "io_intensive"


# Task characteristics per type
TASK_PROFILES: dict[TaskType, dict] = {
    TaskType.COMPILE: {
        "cpu_range": (80, 100),
        "duration_range": (30, 120),
        "cpu_need_range": (4, 8),
        "ram_need_range": (4.0, 8.0),
        "reward_range": (30, 50),
        "labels": [
            "编译: v8.2", "编译: kernel-5.15", "编译: llvm-17",
            "编译: chromium", "编译: rust-1.75",
        ],
    },
    TaskType.LLM_INFERENCE: {
        "cpu_range": (30, 50),
        "duration_range": (120, 600),
        "cpu_need_range": (2, 4),
        "ram_need_range": (8.0, 16.0),
        "reward_range": (40, 50),
        "labels": [
            "LLM推理: prompt-{}", "LLM推理: chat-{}", "LLM推理: embed-{}",
        ],
    },
    TaskType.COMPUTE: {
        "cpu_range": (40, 70),
        "duration_range": (10, 60),
        "cpu_need_range": (2, 4),
        "ram_need_range": (2.0, 4.0),
        "reward_range": (10, 30),
        "labels": [
            "计算: matrix-{}", "计算: sort-{}", "计算: render-{}",
        ],
    },
    TaskType.IO_INTENSIVE: {
        "cpu_range": (10, 30),
        "duration_range": (20, 90),
        "cpu_need_range": (1, 2),
        "ram_need_range": (1.0, 2.0),
        "reward_range": (10, 20),
        "labels": [
            "IO: backup-{}", "IO: sync-{}", "IO: migrate-{}",
        ],
    },
}


@dataclass
class Task:
    """A simulated task to be assigned to a worker."""

    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    task_type: TaskType = TaskType.COMPUTE
    duration: float = 30.0
    cpu_need: int = 2
    ram_need_gb: float = 2.0
    description: str = ""
    reward: float = 10.0
    timeout: float = 0.0

    @staticmethod
    def random() -> Task:
        """Generate a random task of a random type."""
        task_type = random.choice(list(TaskType))
        return Task.random_of_type(task_type)

    @staticmethod
    def random_of_type(task_type: TaskType) -> Task:
        """Generate a random task of a specific type."""
        profile = TASK_PROFILES[task_type]
        duration = random.uniform(*profile["duration_range"])
        label_template = random.choice(profile["labels"])
        return Task(
            task_type=task_type,
            duration=round(duration, 1),
            cpu_need=random.randint(*profile["cpu_need_range"]),
            ram_need_gb=round(random.uniform(*profile["ram_need_range"]), 1),
            description=label_template.format(random.randint(1, 99)),
            reward=round(random.uniform(*profile["reward_range"]), 1),
            timeout=round(duration * 1.5, 1),
        )
