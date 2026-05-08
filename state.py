import threading

_lock = threading.Lock()
_mode = "ASK"  # "ASK", "EDIT", or "KILLED"
_loop_counters: dict = {}  # (service, error_type) -> count

def get_mode() -> str:
    with _lock:
        return _mode

def set_mode(mode: str):
    with _lock:
        global _mode
        _mode = mode

def check_loop(service: str, error_type: str, max_attempts: int = 3) -> dict:
    """Returns {"allowed": bool, "attempts": int}"""
    with _lock:
        key = f"{service}:{error_type}"
        _loop_counters[key] = _loop_counters.get(key, 0) + 1
        count = _loop_counters[key]
        return {"allowed": count <= max_attempts, "attempts": count}

def reset_loop(service: str, error_type: str):
    with _lock:
        key = f"{service}:{error_type}"
        _loop_counters.pop(key, None)
