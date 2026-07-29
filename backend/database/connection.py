"""
Async SQLite database connection manager.

Uses aiosqlite for non-blocking database operations.
Tables are created on application startup via the lifespan event.
"""

import asyncio
import aiosqlite
import logging
from typing import Optional

from backend.config.settings import get_settings

logger = logging.getLogger(__name__)

# Module-level connection reference for the application lifetime
_db_connection: Optional[aiosqlite.Connection] = None
_db_lock: Optional[asyncio.Lock] = None


async def get_db() -> aiosqlite.Connection:
    """Get the active database connection."""
    global _db_connection, _db_lock
    if _db_lock is None:
        _db_lock = asyncio.Lock()
        
    async with _db_lock:
        if _db_connection is None:
            _db_connection = await aiosqlite.connect(get_settings().db_path)
            _db_connection.row_factory = aiosqlite.Row
            # Enable foreign keys for SQLite (required for ON DELETE CASCADE)
            await _db_connection.execute("PRAGMA foreign_keys = ON;")
    return _db_connection


async def init_db() -> None:
    """Initialize database tables on startup."""
    db = await get_db()

    await db.executescript("""
        CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            file_path TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            row_count INTEGER,
            column_count INTEGER,
            file_size_bytes INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            preview_data TEXT,
            quality_result TEXT,
            eda_result TEXT,
            charts_result TEXT,
            ml_result TEXT,
            quality_insights TEXT,
            eda_insights TEXT,
            viz_insights TEXT,
            ml_insights TEXT,
            business_insights TEXT,
            report TEXT,
            error_message TEXT
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_chat_analysis_id
            ON chat_messages(analysis_id);

        CREATE INDEX IF NOT EXISTS idx_analyses_status
            ON analyses(status);
    """)

    await db.commit()
    logger.info("Database initialized successfully")


async def close_db() -> None:
    """Close the database connection on shutdown."""
    global _db_connection
    if _db_connection is not None:
        await _db_connection.close()
        _db_connection = None
        logger.info("Database connection closed")
