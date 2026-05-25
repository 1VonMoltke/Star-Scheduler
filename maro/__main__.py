"""MARO entry point: `python -m maro`."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import signal
import subprocess
import sys

import yaml

from maro import __version__
from maro.cli.dashboard import build_dashboard
from maro.master.server import MasterServer
from maro.models.device_profile import DeviceProfile

logger = logging.getLogger("maro")

# Worker entry point module
_WORKER_MODULE = "maro.worker.entrypoint"


def load_config(path: str | None) -> dict:
    """Load YAML config or return defaults."""
    defaults = {
        "server": {"host": "localhost", "port": 8765, "task_generation_interval": 5.0},
        "workers": {"count": 3, "report_interval": 1.0},
        "dashboard": {"refresh_rate": 1.0},
    }
    if path and os.path.isfile(path):
        with open(path) as f:
            user = yaml.safe_load(f) or {}
        _deep_merge(defaults, user)
    return defaults


def _deep_merge(base: dict, override: dict) -> dict:
    for k, v in override.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict):
            _deep_merge(base[k], v)
        else:
            base[k] = v
    return base


def spawn_workers(n: int, master_url: str) -> list[subprocess.Popen]:
    """Spawn N worker subprocesses."""
    procs = []
    for i in range(1, n + 1):
        name = f"worker-{i:02d}"
        cmd = [
            sys.executable, "-m", _WORKER_MODULE,
            "--master", master_url,
            "--name", name,
        ]
        logger.info("Spawning worker: %s", name)
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        procs.append(proc)
    return procs


async def run_master(config: dict, workers: int | None) -> None:
    """Run the master server with dashboard and optional worker spawning."""
    from rich.console import Console
    from rich.live import Live

    host = config["server"]["host"]
    port = config["server"]["port"]
    interval = config["server"]["task_generation_interval"]
    n_workers = workers or config["workers"].get("count", 3)
    refresh = config["dashboard"]["refresh_rate"]

    server = MasterServer(host=host, port=port, task_interval=interval)

    console = Console()

    # Start server as a task (runs concurrently in the event loop)
    server_task = asyncio.create_task(server.start())
    await asyncio.sleep(0.5)  # let server bind

    # Spawn workers (subprocesses, non-blocking)
    master_url = f"ws://{host}:{port}"
    procs = spawn_workers(n_workers, master_url)

    # Dashboard loop — update display while event loop serves WebSocket
    with Live(
        build_dashboard(server.monitor),
        console=console,
        refresh_per_second=1.0 / refresh,
        screen=True,
    ) as live:
        try:
            while True:
                live.update(build_dashboard(server.monitor))
                await asyncio.sleep(refresh)
        except KeyboardInterrupt:
            pass

    # Cleanup
    await server.stop()
    for proc in procs:
        proc.terminate()
        proc.wait(timeout=5)
    server_task.cancel()
    try:
        await server_task
    except asyncio.CancelledError:
        pass
    console.print("[dim]Goodbye.[/dim]")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="maro",
        description="MARO - Multi-Agent Resource Orchestrator",
    )
    parser.add_argument("--version", action="version", version=f"maro {__version__}")
    parser.add_argument("--workers", type=int, default=None, help="Number of simulated workers")
    parser.add_argument("--config", type=str, default=None, help="Path to YAML config file")
    parser.add_argument("--host", type=str, default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    config = load_config(args.config)
    if args.host:
        config["server"]["host"] = args.host
    if args.port:
        config["server"]["port"] = args.port

    try:
        asyncio.run(run_master(config, args.workers))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
