"""
database.py
===========
Central SQLite layer for Vehicle Break-Down Assistance.
All tables are created here; every other module imports `get_conn`.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "vba.db")


def get_conn() -> sqlite3.Connection:
    """Return a connection with row_factory so rows behave like dicts."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create all tables if they do not already exist."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_conn() as conn:
        conn.executescript("""
        -- ── Admin accounts ──────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS admins (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT    NOT NULL UNIQUE,
            password TEXT    NOT NULL          -- stored as plain text for simplicity
        );

        -- ── Mechanic profiles ───────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS mechanics (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT    NOT NULL,
            phone     TEXT    NOT NULL UNIQUE,
            password  TEXT    NOT NULL,
            latitude  REAL    NOT NULL DEFAULT 0.0,
            longitude REAL    NOT NULL DEFAULT 0.0,
            available INTEGER NOT NULL DEFAULT 1   -- 1 = yes, 0 = no
        );

        -- ── User accounts ───────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT    NOT NULL UNIQUE,
            password TEXT    NOT NULL,
            phone    TEXT
        );

        -- ── Breakdown requests ──────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS requests (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL REFERENCES users(id),
            issue_type   TEXT    NOT NULL,
            description  TEXT,
            latitude     REAL    NOT NULL,
            longitude    REAL    NOT NULL,
            status       TEXT    NOT NULL DEFAULT 'pending',
            mechanic_id  INTEGER REFERENCES mechanics(id),
            created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
            completed_at TEXT
        );

        -- ── Feedback left by users ──────────────────────────────────────
        CREATE TABLE IF NOT EXISTS feedback (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id INTEGER NOT NULL REFERENCES requests(id),
            rating     INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comment    TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        -- ── Seed a default admin if none exists ────────────────────────
        INSERT OR IGNORE INTO admins(username, password) VALUES ('admin', 'admin123');
        """)