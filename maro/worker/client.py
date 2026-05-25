"""Worker WebSocket client — connects to master and simulates work."""

from __future__ import annotations

import asyncio
import logging
import time

import websockets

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
from maro.models.task import Task, TaskType
from maro.simulation.device_simulator import DeviceSimulator
from maro.worker.executor import Executor
from maro.worker.sensor import Sensor

logger = logging.getLogger(__name__)


class WorkerClient:
    """WebSocket client that simulates a worker device."""

    def __init__(
        self,
        master_url: str,
        profile: DeviceProfile,
        report_interval: float = 1.0,
    ) -> None:
        self.master_url = master_url
        self.profile = profile
        self.report_interval = report_interval
        self.simulator = DeviceSimulator(profile)
        self.sensor = Sensor(self.simulator)
        self.executor = Executor(self.simulator)
        self.token_balance = profile.base_token_balance
        self._running = False
        self._start_time = 0.0

    async def run(self) -> None:
        """Connect to master and start the worker loop."""
        self._running = True
        self._start_time = time.monotonic()

        while self._running:
            try:
                async with websockets.connect(self.master_url) as ws:
                    # Register
                    reg = RegisterMessage(
                        name=self.profile.name,
                        cpu_cores=self.profile.cpu_cores,
                        cpu_base_freq_ghz=self.profile.cpu_base_freq_ghz,
                        ram_gb=self.profile.ram_gb,
                        thermal_capacity=self.profile.thermal_capacity,
                        base_token_balance=self.profile.base_token_balance,
                    )
                    await ws.send(reg.to_json())
                    logger.info("Registered as %s", self.profile.name)

                    # Run sensor + reporting + message handling concurrently
                    await asyncio.gather(
                        self._sensor_loop(ws),
                        self._receive_loop(ws),
                    )
            except (websockets.exceptions.ConnectionClosed, ConnectionError, OSError) as e:
                logger.warning("Connection lost: %s — reconnecting in 3s", e)
                await asyncio.sleep(3)

    async def stop(self) -> None:
        self._running = False

    async def _sensor_loop(self, ws: websockets.WebSocketClientProtocol) -> None:
        """Periodically read sensor and send status reports."""
        while self._running:
            # Read sensor (advances simulation)
            state = self.sensor.read(dt=self.report_interval)

            # Check task completion
            result = self.executor.tick()
            if result:
                result_msg = TaskResultMessage(
                    task_id=result.task_id,
                    task_type=result.task_type,
                    success=result.success,
                    elapsed=result.elapsed,
                    worker_name=self.profile.name,
                    error=result.error,
                )
                try:
                    await ws.send(result_msg.to_json())
                except websockets.exceptions.ConnectionClosed:
                    return

            # Send status report
            current_task_id = ""
            current_task_type = ""
            current_task_progress = 0.0
            if self.executor.current_task:
                current_task_id = self.executor.current_task.task_id
                current_task_type = self.executor.current_task.task_type.value
                current_task_progress = self.executor.progress

            uptime = time.monotonic() - self._start_time
            status = StatusReportMessage(
                name=self.profile.name,
                cpu_percent=round(state.cpu_percent, 1),
                cpu_cores_active=self.simulator.state.active_cores,
                temperature=round(state.temperature, 1),
                ram_used_gb=round(state.ram_used_gb, 1),
                ram_total_gb=float(self.profile.ram_gb),
                token_balance=self.token_balance,
                current_task_id=current_task_id,
                current_task_type=current_task_type,
                current_task_progress=round(current_task_progress, 2),
                uptime_seconds=round(uptime, 1),
            )
            try:
                await ws.send(status.to_json())
            except websockets.exceptions.ConnectionClosed:
                return

            await asyncio.sleep(self.report_interval)

    async def _receive_loop(self, ws: websockets.WebSocketClientProtocol) -> None:
        """Handle incoming messages from master."""
        try:
            async for raw in ws:
                msg = Message.from_json(raw)
                if msg.type == MessageType.TASK_ASSIGN:
                    await self._handle_task_assign(msg)
                elif msg.type == MessageType.TOKEN_UPDATE:
                    self._handle_token_update(msg)
                else:
                    logger.warning("Unexpected message: %s", msg.type)
        except websockets.exceptions.ConnectionClosed:
            return

    async def _handle_task_assign(self, msg: TaskAssignMessage) -> None:
        """Handle a task assignment from master."""
        task = Task(
            task_id=msg.task_id,
            task_type=TaskType(msg.task_type),
            duration=msg.duration,
            cpu_need=msg.cpu_need,
            ram_need_gb=msg.ram_need_gb,
            description=msg.description,
            timeout=msg.duration * 1.5,
        )
        self.executor.start(task)
        logger.info("Received task: %s (%s)", msg.description, msg.task_id)

    def _handle_token_update(self, msg: TokenUpdateMessage) -> None:
        """Handle a token update from master."""
        self.token_balance = msg.new_balance
        logger.info("Token update: %+.1f (%s) → %.1f",
                     msg.amount, msg.reason, msg.new_balance)
