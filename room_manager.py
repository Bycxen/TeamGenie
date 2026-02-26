"""
Room Manager — 房間狀態管理與 WebSocket 即時通訊
"""

import json
import string
import random
import secrets
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from fastapi import WebSocket


@dataclass
class Player:
    name: str
    tag: str = ""  # host-assigned label (e.g. "🔴", "🔵", "⭐")
    joined_at: float = field(default_factory=time.time)


@dataclass
class Room:
    room_id: str
    host_name: str
    players: List[Player] = field(default_factory=list)
    teams_data: Optional[List[dict]] = None
    match_data: Optional[List[dict]] = None
    status: str = "waiting"              # waiting | teams_ready | match_started
    created_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    ai_message: str = ""

    def player_names(self) -> List[str]:
        return [p.name for p in self.players]

    def to_dict(self) -> dict:
        return {
            "room_id": self.room_id,
            "host_name": self.host_name,
            "players": [{"name": p.name, "tag": p.tag} for p in self.players],
            "teams": self.teams_data or [],
            "match": self.match_data or [],
            "status": self.status,
            "ai_message": self.ai_message,
        }


class RoomConnectionManager:
    """管理每個房間的 WebSocket 連線"""

    def __init__(self):
        # room_id -> list of (player_name, websocket)
        self._connections: Dict[str, List[tuple[str, WebSocket]]] = {}

    async def connect(self, room_id: str, player_name: str, websocket: WebSocket):
        """Register an already-accepted WebSocket connection."""
        room_id = room_id.upper()
        if room_id not in self._connections:
            self._connections[room_id] = []
        self._connections[room_id].append((player_name, websocket))

    def disconnect(self, room_id: str, websocket: WebSocket):
        room_id = room_id.upper()
        if room_id in self._connections:
            self._connections[room_id] = [
                (name, ws) for name, ws in self._connections[room_id] if ws is not websocket
            ]
            if not self._connections[room_id]:
                del self._connections[room_id]

    async def close_room(self, room_id: str):
        """Remove all tracked connections for a room (used when a room is deleted)."""
        room_id = room_id.upper()
        if room_id in self._connections:
            for name, ws in self._connections[room_id]:
                try:
                    await ws.close()
                except Exception:
                    pass
            del self._connections[room_id]

    async def broadcast_json(self, room_id: str, data: dict):
        """向房間內所有人廣播 JSON 訊息"""
        room_id = room_id.upper()
        if room_id not in self._connections:
            return
        message = json.dumps(data, ensure_ascii=False)
        dead = []
        for name, ws in list(self._connections[room_id]):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        # 清理已斷線的連線
        if dead:
            self._connections[room_id] = [
                (n, ws) for n, ws in self._connections[room_id] if ws not in dead
            ]


class RoomManager:
    """房間生命週期管理"""

    def __init__(self):
        self.rooms: Dict[str, Room] = {}
        self.ws_manager = RoomConnectionManager()

    def _generate_room_id(self, length: int = 6) -> str:
        chars = string.ascii_uppercase + string.digits
        while True:
            code = "".join(secrets.choice(chars) for _ in range(length))
            if code not in self.rooms:
                return code

    def create_room(self, host_name: str) -> Room:
        room_id = self._generate_room_id()
        room = Room(room_id=room_id, host_name=host_name)
        # 主持人同時也是玩家
        room.players.append(Player(name=host_name))
        self.rooms[room_id] = room
        return room

    def get_room(self, room_id: str) -> Optional[Room]:
        return self.rooms.get(room_id.upper())

    def join_room(self, room_id: str, player_name: str) -> tuple[bool, str]:
        """加入房間。回傳 (success, error_message)"""
        room = self.get_room(room_id)
        if not room:
            return False, "房間不存在"
        
        player_name_lower = player_name.strip().lower()
        if not player_name_lower:
            return False, "名稱不能為空"
            
        # Case-insensitive check to prevent near-duplicate names
        if any(p.name.strip().lower() == player_name_lower for p in room.players):
            return False, "此名稱已被使用"
            
        room.players.append(Player(name=player_name.strip()))
        room.last_activity = time.time()
        return True, ""

    def set_player_tag(self, room_id: str, player_name: str, tag: str) -> bool:
        """主持人設定玩家標籤"""
        if room := self.get_room(room_id):
            target = player_name.strip().lower()
            for p in room.players:
                if p.name.strip().lower() == target:
                    p.tag = tag
                    return True
        return False

    def leave_room(self, room_id: str, player_name: str):
        room = self.get_room(room_id)
        if room:
            target = player_name.strip().lower()
            room.players = [p for p in room.players if p.name.strip().lower() != target]

    def update_teams(self, room_id: str, teams_data: list, ai_message: str = ""):
        room = self.get_room(room_id)
        if room:
            room.teams_data = teams_data
            room.status = "teams_ready"
            room.ai_message = ai_message
            room.last_activity = time.time()

    def update_match(self, room_id: str, match_data: list):
        room = self.get_room(room_id)
        if room:
            room.match_data = match_data
            room.status = "match_started"
            room.last_activity = time.time()

    async def cleanup_stale_rooms(self, max_age_seconds: int = 7200):
        """清理超過指定時間未活動的房間（依最後活動時間計算）"""
        now = time.time()
        to_delete = [
            rid for rid, room in self.rooms.items()
            if now - room.last_activity > max_age_seconds
        ]
        for rid in to_delete:
            del self.rooms[rid]
            await self.ws_manager.close_room(rid)
        if to_delete:
            print(f"[清理] 已清理 {len(to_delete)} 個過期房間: {to_delete}")

    async def broadcast_room_state(self, room_id: str):
        """廣播完整房間狀態給所有連線"""
        room = self.get_room(room_id)
        if room:
            await self.ws_manager.broadcast_json(room_id, {
                "type": "room_state",
                "data": room.to_dict(),
            })


# 全域單例
room_manager = RoomManager()
