# -*- coding: utf-8 -*-
"""daemon scheduler: periodic follow-up clock tick (read-only; overdue state is derived)."""
import asyncio
import logging

from yslg.services.cards import tick

log = logging.getLogger("yslg.scheduler")


async def scheduler_loop(interval_seconds=60):
    while True:
        try:
            data = await asyncio.get_running_loop().run_in_executor(None, tick)
            log.info("tick date=%s due=%s overdue=%s", data.get("date"), data.get("count"), data.get("overdue_count"))
        except Exception as e:  # keep daemon alive
            log.warning("tick failed: %s", e)
        await asyncio.sleep(max(5, int(interval_seconds)))
