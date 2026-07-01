import asyncio
import json
from typing import List, Dict, Any, Callable
from fastapi import WebSocket

class MessageBus:
    def __init__(self):
        self._active_connections: List[WebSocket] = []
        self._listeners: List[Callable[[str, Dict[str, Any]], None]] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self._active_connections.append(websocket)
        print(f"WebSocket client connected. Total clients: {len(self._active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self._active_connections:
            self._active_connections.remove(websocket)
            print(f"WebSocket client disconnected. Total clients: {len(self._active_connections)}")

    def register_listener(self, callback: Callable[[str, Dict[str, Any]], None]):
        self._listeners.append(callback)

    async def broadcast(self, event_type: str, data: Dict[str, Any]):
        """
        Broadcasts an event to all connected WebSockets and python listeners.
        """
        message = {
            "event_type": event_type,
            "data": data
        }
        
        # 1. Print console log
        print(f"[EVENT BUS] Broadcasting {event_type}: {data}")

        # 2. Push to python listeners (e.g. log audits, triggers)
        for listener in self._listeners:
            try:
                listener(event_type, data)
            except Exception as e:
                print(f"[EVENT BUS ERROR] Listener failed: {e}")

        # 3. Send to all WebSocket clients
        dead_connections = []
        for connection in self._active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception as e:
                print(f"Failed to send to WebSocket, marking for removal: {e}")
                dead_connections.append(connection)

        for dead in dead_connections:
            self.disconnect(dead)

# Instantiate a global message bus
message_bus = MessageBus()
