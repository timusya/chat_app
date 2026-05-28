from typing import Dict
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, username: str):
        await websocket.accept()
        self.active_connections[username] = websocket
        # Системное сообщение больше не отправляем здесь

    def disconnect(self, username: str):
        self.active_connections.pop(username, None)

    async def broadcast_system(self, message: str):
        for ws in self.active_connections.values():
            await ws.send_json({"type": "system", "text": message})

    async def broadcast_message(self, sender: str, message: str):
        for user, ws in self.active_connections.items():
            await ws.send_json({
                "type": "message",
                "username": sender,
                "text": message
            })

    async def send_history(self, websocket: WebSocket, messages):
        """Отправляет историю сообщений одному клиенту"""
        await websocket.send_json({
            "type": "history",
            "data": [{"username": m.username, "text": m.text} for m in messages]
        })

manager = ConnectionManager()