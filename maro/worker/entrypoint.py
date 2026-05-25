"""Worker entry point: `python -m maro.worker.entrypoint`."""

from __future__ import annotations

import argparse
import asyncio
import logging

from maro.models.device_profile import DeviceProfile
from maro.worker.client import WorkerClient


def main() -> None:
    parser = argparse.ArgumentParser(description="MARO Worker Agent")
    parser.add_argument("--master", type=str, required=True, help="Master WebSocket URL")
    parser.add_argument("--name", type=str, required=True, help="Worker name")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    profile = DeviceProfile.random(args.name)
    client = WorkerClient(
        master_url=args.master,
        profile=profile,
    )

    try:
        asyncio.run(client.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
