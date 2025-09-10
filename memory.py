# memory.py
from typing import Dict, Any
import threading

_sessions: Dict[str, Dict[str, Any]] = {}
_lock = threading.Lock()

def get_session(session_id: str):
    with _lock:
        if session_id not in _sessions:
            _sessions[session_id] = {"username": None, "asset_id": None, "last_ticket": None, "conversation": []}
        return _sessions[session_id]

def update_session(session_id: str, key: str, value):
    sess = get_session(session_id)
    sess[key] = value

def append_message(session_id: str, role: str, content: str):
    sess = get_session(session_id)
    sess["conversation"].append({"role": role, "content": content})
