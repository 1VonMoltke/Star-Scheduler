"""Master WebSocket server — manages worker connections and orchestration."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

import websockets

from maro.master.monitor import Monitor
from maro.master.scheduler import Scheduler, WorkerInfo
from maro.master.token_manager import TokenManager, TokenEvent
from maro.models.device_profile import DeviceProfile
from maro.models.messages import (
    Message,
    MessageType,
    RegisterMessage,
    StatusReportMessage,
    TaskAssignMessage,
    TaskResultMessage,
    TokenUpdateMessage,
)
from maro.models.task import Task

logger = logging.getLogger(__name__)


class MasterServer:
    """WebSocket server that orchestrates worker agents."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8765,
        task_interval: float = 5.0,
    ) -> None:
        self.host = host
        self.port = port
        self.task_interval = task_interval
        self.scheduler = Scheduler()
        self.token_manager = TokenManager()
        self.monitor = Monitor()
        self.workers: dict[str, WorkerInfo] = {}
        self.connections: dict[str, Any] = {}  # name -> websocket
        self._pending_results: asyncio.Queue[TaskResultMessage] = asyncio.Queue()
        self._running = False
        self._task_counter = 0

    async def start(self) -> None:
        """Start the master server."""
        self._running = True
        logger.info("Master server starting on ws://%s:%d", self.host, self.port)

        async with websockets.serve(self._handler, self.host, self.port):
            # Run orchestration loop concurrently
            await asyncio.gather(
                self._task_generation_loop(),
                self._result_processing_loop(),
            )

    async def stop(self) -> None:
        self._running = False

    async def _handler(self, websocket: websockets.WebSocketServerProtocol) -> None:
        """Handle a single worker connection."""
        worker_name = None
        try:
            async for raw in websocket:
                msg = Message.from_json(raw)
                if msg.type == MessageType.REGISTER:
                    worker_name = await self._handle_register(websocket, msg)
                elif msg.type == MessageType.HEARTBEAT:
                    await self._handle_heartbeat(msg)
                elif msg.type == MessageType.STATUS_REPORT:
                    await self._handle_status_report(msg)
                elif msg.type == MessageType.TASK_RESULT:
                    await self._pending_results.put(msg)
                else:
                    logger.warning("Unexpected message type: %s", msg.type)
        except websockets.exceptions.ConnectionClosed:
            logger.info("Worker %s disconnected", worker_name)
        finally:
            if worker_name:
                self._remove_worker(worker_name)

    async def _handle_register(self, websocket: Any, msg: RegisterMessage) -> str:
        """Handle worker registration."""
        name = msg.name
        profile = DeviceProfile(
            name=name,
            cpu_cores=msg.cpu_cores,
            cpu_base_freq_ghz=msg.cpu_base_freq_ghz,
            ram_gb=msg.ram_gb,
            thermal_capacity=msg.thermal_capacity,
            base_token_balance=msg.base_token_balance,
        )
        self.workers[name] = WorkerInfo(name=name, profile=profile, token_balance=msg.base_token_balance)
        self.connections[name] = websocket
        self.token_manager.register(name, msg.base_token_balance)
        self.monitor.add_event(f"{name} 已上线 ({profile.cpu_cores}核/{profile.ram_gb}GB)")
        logger.info("Worker registered: %s", name)
        return name

    async def _handle_heartbeat(self, msg: StatusReportMessage | Any) -> None:
        """Handle heartbeat from worker."""
        name = getattr(msg, "name", None)
        if name and name in self.workers:
            w = self.workers[name]
            w.cpu_percent = getattr(msg, "cpu_percent", 0)
            w.temperature = getattr(msg, "temperature", 25)
            w.token_balance = getattr(msg, "token_balance", w.token_balance)

    async def _handle_status_report(self, msg: StatusReportMessage) -> None:
        """Handle detailed status report from worker."""
        name = msg.name
        if name not in self.workers:
            return

        w = self.workers[name]
        w.cpu_percent = msg.cpu_percent
        w.temperature = msg.temperature
        w.token_balance = msg.token_balance
        w.current_task_id = msg.current_task_id
        w.current_task_type = msg.current_task_type
        w.suspended = self.token_manager.is_suspended(name, msg.temperature)

        # Check token rules
        temp_events = self.token_manager.check_temperature(name, msg.temperature)
        for ev in temp_events:
            self.monitor.add_event(f"{name} {ev.reason}，{ev.amount:+.0f} token")
            await self._send_token_update(name, ev)

        cpu_event = self.token_manager.check_cpu(name, msg.cpu_percent, dt=1.0)
        if cpu_event:
            self.monitor.add_event(f"{name} {cpu_event.reason}，{cpu_event.amount:+.0f} token")
            await self._send_token_update(name, cpu_event)

        # Update token balance in worker info
        w.token_balance = self.token_manager.get_balance(name)

        # Update monitor
        self.monitor.update_worker(
            name=name,
            cpu_percent=msg.cpu_percent,
            temperature=msg.temperature,
            token_balance=w.token_balance,
            current_task=f"{msg.current_task_type}: {msg.current_task_id}" if msg.current_task_id else "",
            cpu_cores=w.profile.cpu_cores,
            ram_gb=w.profile.ram_gb,
        )

    async def _send_token_update(self, worker_name: str, event: TokenEvent) -> None:
        """Send a token update notification to a worker."""
        ws = self.connections.get(worker_name)
        if ws:
            msg = TokenUpdateMessage(
                amount=event.amount,
                reason=event.reason,
                new_balance=event.new_balance,
            )
            try:
                await ws.send(msg.to_json())
            except websockets.exceptions.ConnectionClosed:
                pass

    async def _task_generation_loop(self) -> None:
        """Periodically generate and assign tasks."""
        import random
        while self._running:
            interval = random.uniform(self.task_interval * 0.5, self.task_interval * 1.5)
            await asyncio.sleep(interval)
            if not self.workers:
                continue

            task = Task.random()
            worker_name = self.scheduler.select_worker(task, self.workers)
            if worker_name is None:
                # No available workers — try idle reward
                for name, w in self.workers.items():
                    if not w.current_task_id and not w.suspended:
                        ev = self.token_manager.reward_idle(name)
                        if ev:
                            w.token_balance = ev.new_balance
                continue

            w = self.workers[worker_name]
            assign_msg = TaskAssignMessage(
                task_id=task.task_id,
                task_type=task.task_type.value,
                duration=task.duration,
                cpu_need=task.cpu_need,
                ram_need_gb=task.ram_need_gb,
                description=task.description,
            )
            ws = self.connections.get(worker_name)
            if ws:
                try:
                    await ws.send(assign_msg.to_json())
                    w.current_task_id = task.task_id
                    w.current_task_type = task.task_type.value
                    self.monitor.add_event(f"分配 {task.description} → {worker_name}")
                    logger.info("Assigned task %s to %s", task.task_id, worker_name)
                except websockets.exceptions.ConnectionClosed:
                    self._remove_worker(worker_name)

    async def _result_processing_loop(self) -> None:
        """Process task results and apply token rewards/penalties."""
        while self._running:
            try:
                msg = await asyncio.wait_for(self._pending_results.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            name = msg.worker_name
            if name not in self.workers:
                continue

            w = self.workers[name]
            w.current_task_id = ""
            w.current_task_type = ""

            if msg.success:
                # Find the task reward (use default based on type)
                from maro.models.task import TASK_PROFILES, TaskType
                try:
                    task_type = TaskType(msg.task_type)
                    profile = TASK_PROFILES[task_type]
                    base_reward = profile["reward_range"][1]
                except (ValueError, KeyError):
                    base_reward = 10.0

                # Speed bonus: reward faster completion
                speed_bonus = max(0, 5.0 - msg.elapsed / 30.0)
                ev = self.token_manager.reward_task_success(name, base_reward, speed_bonus)
                if ev:
                    w.token_balance = ev.new_balance
                    self.monitor.add_event(
                        f"{name} 完成任务 {msg.task_id}，+{ev.amount:.0f} token"
                    )
            else:
                ev = self.token_manager.penalty_timeout(name)
                if ev:
                    w.token_balance = ev.new_balance
                    self.monitor.add_event(
                        f"{name} 任务失败 {msg.task_id}，{ev.amount:+.0f} token"
                    )

            # Send token update
            if ev:
                await self._send_token_update(name, ev)

    def _remove_worker(self, name: str) -> None:
        """Clean up a disconnected worker."""
        self.workers.pop(name, None)
        self.connections.pop(name, None)
        self.monitor.remove_worker(name)
        self.monitor.add_event(f"{name} 已离线")
