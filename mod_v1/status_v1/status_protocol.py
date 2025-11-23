"""
Status Protocol - Message definitions for status server/client communication

Protocol is JSON-based, newline-delimited messages over TCP socket.
"""

from typing import Dict, Any, Literal
from dataclasses import dataclass, asdict
import json


# Message Types
MESSAGE_REGISTER = "register"
MESSAGE_REGISTERED = "registered"
MESSAGE_UPDATE = "update"
MESSAGE_PING = "ping"
MESSAGE_PONG = "pong"
MESSAGE_DISCONNECT = "disconnect"
MESSAGE_ERROR = "error"


@dataclass
class RegisterMessage:
    """Client -> Server: Register new project"""
    type: Literal["register"] = MESSAGE_REGISTER
    project_folder: str = ""
    workflow_name: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class RegisteredMessage:
    """Server -> Client: Registration successful"""
    type: Literal["registered"] = MESSAGE_REGISTERED
    project_id: str = ""
    ping_interval_seconds: int = 10
    ping_timeout_count: int = 3

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'RegisteredMessage':
        return RegisteredMessage(
            project_id=data.get('project_id', ''),
            ping_interval_seconds=data.get('ping_interval_seconds', 10),
            ping_timeout_count=data.get('ping_timeout_count', 3)
        )


@dataclass
class UpdateMessage:
    """Client -> Server: Status update"""
    type: Literal["update"] = MESSAGE_UPDATE
    project_id: str = ""
    updates: Dict[str, Any] = None

    def __post_init__(self):
        if self.updates is None:
            self.updates = {}

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class PingMessage:
    """Client -> Server: Heartbeat ping"""
    type: Literal["ping"] = MESSAGE_PING
    project_id: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class PongMessage:
    """Server -> Client: Heartbeat acknowledgment"""
    type: Literal["pong"] = MESSAGE_PONG

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class DisconnectMessage:
    """Client -> Server: Clean disconnect"""
    type: Literal["disconnect"] = MESSAGE_DISCONNECT
    project_id: str = ""
    reason: str = "completed"  # "completed" | "failed" | "cancelled"

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class ErrorMessage:
    """Server -> Client: Error response"""
    type: Literal["error"] = MESSAGE_ERROR
    error: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self))


def parse_message(json_str: str) -> Dict[str, Any]:
    """Parse JSON message string to dict"""
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON message: {e}")


def get_message_type(message: Dict[str, Any]) -> str:
    """Extract message type from parsed message"""
    return message.get('type', '')
