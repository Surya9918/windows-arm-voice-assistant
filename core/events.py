"""Asynchronous event bus for decoupled component communication."""

import asyncio
import inspect
import time
from typing import Any, Callable, Dict, List

class Event:
    def __init__(self, event_type: str, data: Any = None):
        self.type = event_type
        self.data = data or {}
        self.timestamp = time.time()

    def __repr__(self):
        return f"<Event type={self.type} timestamp={self.timestamp}>"

class EventBus:
    """Central event distributor allowing decoupled pub/sub between subsystems."""
    _instance = None

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}
        self._lock = asyncio.Lock()

    @classmethod
    def get_instance(cls) -> "EventBus":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def subscribe(self, event_type: str, handler: Callable):
        """Register a callback handler for an event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: Callable):
        """Remove a previously registered handler."""
        if event_type in self._subscribers and handler in self._subscribers[event_type]:
            self._subscribers[event_type].remove(handler)

    async def publish(self, event: Event):
        """Asynchronously dispatch an event to all registered listeners."""
        handlers = self._subscribers.get(event.type, []).copy()
        wildcard_handlers = self._subscribers.get("*", []).copy()
        all_handlers = handlers + wildcard_handlers

        for handler in all_handlers:
            try:
                if inspect.iscoroutinefunction(handler):
                    await handler(event)
                else:
                    handler(event)
            except Exception as e:
                # Event dispatch should not crash publisher
                print(f"[EventBus] Error in handler for {event.type}: {e}")

    def emit(self, event_type: str, data: Any = None):
        """Fire and forget event dispatch."""
        event = Event(event_type, data)
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.publish(event))
        except RuntimeError:
            # No running event loop, execute sync handlers
            handlers = self._subscribers.get(event.type, []) + self._subscribers.get("*", [])
            for handler in handlers:
                if not inspect.iscoroutinefunction(handler):
                    try:
                        handler(event)
                    except Exception:
                        pass
