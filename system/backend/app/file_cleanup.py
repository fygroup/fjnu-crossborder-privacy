"""后台任务:定期清理 tmpfs 上超过 TTL 的文件。"""
from __future__ import annotations
import asyncio
import os
import time
from typing import Iterable


async def cleanup_loop(directories: Iterable[str], ttl_seconds: int = 300, interval: int = 60):
    while True:
        try:
            now = time.time()
            for directory in directories:
                if not os.path.isdir(directory):
                    continue
                for name in os.listdir(directory):
                    path = os.path.join(directory, name)
                    try:
                        if os.path.isfile(path) and now - os.path.getmtime(path) > ttl_seconds:
                            os.remove(path)
                    except FileNotFoundError:
                        continue
        except Exception:
            pass
        await asyncio.sleep(interval)
