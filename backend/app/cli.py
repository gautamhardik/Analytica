"""Maintenance commands: ``python -m app.cli refresh``."""

import argparse
import asyncio
import sys

from app.core.config import settings
from app.core.database import engine
from app.core.logging import configure_logging
from app.core.warehouse import refresh_if_changed


async def _refresh() -> None:
    try:
        rebuilt = await refresh_if_changed()
        print("Derived tables rebuilt" if rebuilt else "Already up to date")
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["refresh"])
    parser.parse_args()
    configure_logging(settings.log_level)
    asyncio.run(_refresh())
    return 0


if __name__ == "__main__":
    sys.exit(main())
