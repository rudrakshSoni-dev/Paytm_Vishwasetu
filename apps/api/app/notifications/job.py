"""Reminder job for the Render cron: `python -m app.notifications.job`."""

import asyncio
import json


async def main() -> None:
    from app.core.db import SessionLocal
    from app.notifications.generate import generate_for_all

    async with SessionLocal() as db:
        print(json.dumps(await generate_for_all(db)))


if __name__ == "__main__":
    asyncio.run(main())
