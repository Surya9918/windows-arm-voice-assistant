"""Optional persistent storage (SQLite with JSON file fallback) for preferences and long-term facts."""

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from config import MEMORY_DB_PATH, MEMORY_DIR
from core.logger import logger

class MemoryStore:
    """Provides structured local storage for user preferences and persistent knowledge (never credentials)."""

    def __init__(self, db_path: str = MEMORY_DB_PATH):
        self.db_path = db_path
        self.json_path = Path(MEMORY_DIR) / "memory.json"
        self._use_json_fallback = False
        self._json_cache: Dict[str, Any] = {"preferences": {}, "task_history": []}
        self._init_storage()

    def _init_storage(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS preferences (
                        key TEXT PRIMARY KEY,
                        value TEXT,
                        updated_at REAL
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS task_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_request TEXT,
                        outcome TEXT,
                        timestamp REAL
                    )
                """)
                conn.commit()
        except Exception as e:
            logger.warning(f"SQLite initialization failed ({e}), activating JSON file fallback.")
            self._use_json_fallback = True
            self._load_json()

    def _load_json(self):
        if self.json_path.exists():
            try:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    self._json_cache = json.load(f)
            except Exception:
                self._json_cache = {"preferences": {}, "task_history": []}

    def _save_json(self):
        try:
            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump(self._json_cache, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to write to JSON memory fallback: {e}")

    def set_preference(self, key: str, value: str):
        # Strict security rule: Never store credentials in memory
        sensitive_keywords = ["token", "password", "key", "secret", "auth", "credential"]
        if any(w in key.lower() for w in sensitive_keywords):
            logger.warning(f"Refusing to persist credential-like key '{key}' to persistent memory.")
            return

        if self._use_json_fallback:
            self._json_cache["preferences"][key] = {"value": value, "updated_at": time.time()}
            self._save_json()
            return

        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO preferences (key, value, updated_at) VALUES (?, ?, ?)",
                    (key, value, time.time())
                )
                conn.commit()
        except Exception:
            self._use_json_fallback = True
            self.set_preference(key, value)

    def get_preference(self, key: str, default: Optional[str] = None) -> Optional[str]:
        if self._use_json_fallback:
            item = self._json_cache.get("preferences", {}).get(key)
            return item["value"] if item else default

        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT value FROM preferences WHERE key = ?", (key,))
                row = cursor.fetchone()
                return row[0] if row else default
        except Exception:
            self._use_json_fallback = True
            return self.get_preference(key, default)

    def log_task(self, user_request: str, outcome: str):
        if self._use_json_fallback:
            self._json_cache.setdefault("task_history", []).append({
                "user_request": user_request,
                "outcome": outcome,
                "timestamp": time.time()
            })
            if len(self._json_cache["task_history"]) > 100:
                self._json_cache["task_history"].pop(0)
            self._save_json()
            return

        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO task_history (user_request, outcome, timestamp) VALUES (?, ?, ?)",
                    (user_request, outcome, time.time())
                )
                conn.commit()
        except Exception:
            self._use_json_fallback = True
            self.log_task(user_request, outcome)

memory_store = MemoryStore()
