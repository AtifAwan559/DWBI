"""
Unified Database Connector supporting PostgreSQL (primary target) and SQLite (local fallback).
Uses environment-based configuration with zero hardcoded credentials.
"""

from pathlib import Path
import sqlite3
from typing import Tuple, Dict, Any
import config

def get_connection(sqlite_path=None, read_only: bool = False):
    """
    Returns (connection, backend_name) where backend_name is 'postgresql' or 'sqlite'.
    Raises RuntimeError if PostgreSQL is explicitly requested via DATABASE_URL but driver/server fails.
    When read_only=True on SQLite, opens via URI mode=ro with query_only=ON without altering WAL state.
    """
    if config.is_postgres_configured() and sqlite_path is None:
        # Try psycopg2 first, then psycopg (v3)
        try:
            import psycopg2
            conn = psycopg2.connect(config.DATABASE_URL)
            if read_only:
                conn.set_session(readonly=True)
            return conn, "postgresql"
        except ImportError:
            try:
                import psycopg
                conn = psycopg.connect(config.DATABASE_URL)
                if read_only:
                    conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;")
                return conn, "postgresql"
            except ImportError as exc:
                raise RuntimeError(
                    "DATABASE_URL is set to PostgreSQL, but neither psycopg2 nor psycopg is installed."
                ) from exc

    db_file = Path(sqlite_path or config.SQLITE_DB_PATH).resolve()
    if read_only:
        if not db_file.exists():
            raise FileNotFoundError(f"SQLite database not found: {db_file}")
        conn = sqlite3.connect(
            f"file:{db_file.as_posix()}?mode=ro",
            uri=True,
            check_same_thread=False,
        )
        conn.execute("PRAGMA query_only = ON;")
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn, "sqlite"

    conn = sqlite3.connect(db_file, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA cache_size = 20000;")
    return conn, "sqlite"


def get_backend_status() -> Dict[str, Any]:
    """Reports active database backend and PostgreSQL availability without exposing credentials."""
    pg_configured = config.is_postgres_configured()
    driver_installed = False
    for mod in ("psycopg2", "psycopg"):
        try:
            __import__(mod)
            driver_installed = True
            break
        except ImportError:
            pass
    return {
        "active_backend": "postgresql" if (pg_configured and driver_installed) else "sqlite",
        "postgres_configured": pg_configured,
        "postgres_driver_installed": driver_installed,
        "sqlite_path": str(config.SQLITE_DB_PATH),
    }
