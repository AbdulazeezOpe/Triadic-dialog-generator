from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass(slots=True)
class UiEvent:
    event: str
    data: dict


class EventBus:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[UiEvent]] = set()

    async def publish(self, event: str, data: dict) -> None:
        payload = UiEvent(event=event, data=data)
        for subscriber in list(self._subscribers):
            await subscriber.put(payload)

    async def subscribe(self) -> AsyncIterator[str]:
        queue: asyncio.Queue[UiEvent] = asyncio.Queue()
        self._subscribers.add(queue)
        try:
            while True:
                item = await queue.get()
                yield f"event: {item.event}\ndata: {json.dumps(item.data)}\n\n"
        finally:
            self._subscribers.discard(queue)
