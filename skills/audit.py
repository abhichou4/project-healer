import sqlite3
import json
import os
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "audit.db")

def _get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            incident_id TEXT,
            agent TEXT,
            action TEXT,
            input_summary TEXT,
            output_summary TEXT,
            mode TEXT,
            duration_ms INTEGER,
            success INTEGER
        )
    """)
    conn.commit()
    return conn

def log_entry(incident_id: str, agent: str, action: str, input_summary: str,
              output_summary: str, mode: str, duration_ms: int = 0, success: bool = True):
    conn = _get_conn()
    conn.execute(
        "INSERT INTO audit_log (timestamp, incident_id, agent, action, input_summary, output_summary, mode, duration_ms, success) VALUES (?,?,?,?,?,?,?,?,?)",
        (datetime.now(timezone.utc).isoformat(), incident_id, agent, action,
         str(input_summary)[:500], str(output_summary)[:500], mode, duration_ms, int(success))
    )
    conn.commit()
    conn.close()

def get_trail(incident_id: str) -> list:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM audit_log WHERE incident_id = ? ORDER BY timestamp ASC",
        (incident_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_incidents() -> list:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT DISTINCT incident_id, MIN(timestamp) as first_seen, MAX(timestamp) as last_seen, COUNT(*) as steps FROM audit_log GROUP BY incident_id ORDER BY first_seen DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
