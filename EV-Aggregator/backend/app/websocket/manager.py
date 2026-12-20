import asyncio
from collections import defaultdict
from typing import Any, Dict, Set

from fastapi import WebSocket


class ConnectionManager:
    """Manages authenticated WebSocket connections keyed by user_id and session_id."""

    def __init__(self) -> None:
        self.user_connections: Dict[int, Set[WebSocket]] = defaultdict(set)
        self.session_connections: Dict[int, Set[WebSocket]] = defaultdict(set)

    async def connect_user(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.user_connections[user_id].add(websocket)

    def disconnect_user(self, user_id: int, websocket: WebSocket) -> None:
        self.user_connections[user_id].discard(websocket)
        if not self.user_connections[user_id]:
            self.user_connections.pop(user_id, None)

    async def send_to_user(self, user_id: int, payload: Dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.user_connections.get(user_id, set())):
            try:
                await asyncio.wait_for(ws.send_json(payload), timeout=1.0)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect_user(user_id, ws)

    async def connect_session(self, session_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.session_connections[session_id].add(websocket)

    def disconnect_session(self, session_id: int, websocket: WebSocket) -> None:
        self.session_connections[session_id].discard(websocket)
        if not self.session_connections[session_id]:
            self.session_connections.pop(session_id, None)

    async def broadcast_session(self, session_id: int, payload: Dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.session_connections.get(session_id, set())):
            try:
                await asyncio.wait_for(ws.send_json(payload), timeout=1.0)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect_session(session_id, ws)


ws_manager = ConnectionManager()
