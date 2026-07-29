"""
Database operation helpers.

Provides async CRUD functions for analyses and chat messages.
Keeps SQL out of the route handlers for clean separation.
"""
import numpy as np
import pandas as pd
import json
import logging
from typing import Optional, Dict, Any, List

import numpy as np
import pandas as pd

from backend.database.connection import get_db

logger = logging.getLogger(__name__)



# ---------------- JSON Serializer ---------------- #

def json_serializer(obj):
    if isinstance(obj, np.ndarray):
        return obj.tolist()

    if isinstance(obj, np.integer):
        return int(obj)

    if isinstance(obj, np.floating):
        return float(obj)

    if isinstance(obj, np.bool_):
        return bool(obj)

    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()

    if isinstance(obj, pd.Series):
        return obj.tolist()

    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")

    if hasattr(obj, "to_plotly_json"):
        return obj.to_plotly_json()

    raise TypeError(f"{type(obj)} is not JSON serializable")

# ---------------- Analysis Operations ---------------- #

async def create_analysis(
    analysis_id: str,
    filename: str,
    original_filename: str,
    file_path: str,
    row_count: int,
    column_count: int,
    file_size_bytes: int,
    preview_data: str,
) -> None:
    db = await get_db()

    await db.execute(
        """
        INSERT INTO analyses
        (
            id,
            filename,
            original_filename,
            file_path,
            status,
            row_count,
            column_count,
            file_size_bytes,
            preview_data
        )
        VALUES (?, ?, ?, ?, 'uploaded', ?, ?, ?, ?)
        """,
        (
            analysis_id,
            filename,
            original_filename,
            file_path,
            row_count,
            column_count,
            file_size_bytes,
            preview_data,
        ),
    )

    await db.commit()


async def update_analysis_status(
    analysis_id: str,
    status: str,
    error_message: Optional[str] = None,
) -> None:

    db = await get_db()

    await db.execute(
        """
        UPDATE analyses
        SET
            status = ?,
            error_message = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            status,
            error_message,
            analysis_id,
        ),
    )

    await db.commit()


async def update_analysis_results(
    analysis_id: str,
    field: str,
    data: Any,
) -> None:

    db = await get_db()

    allowed_fields = {
        "quality_result",
        "eda_result",
        "charts_result",
        "ml_result",
        "quality_insights",
        "eda_insights",
        "viz_insights",
        "ml_insights",
        "business_insights",
        "report",
    }

    if field not in allowed_fields:
        raise ValueError(f"Invalid field: {field}")

    if isinstance(data, str):
        serialized = data
    else:
        serialized = json.dumps(
            data,
            default=json_serializer,
            ensure_ascii=False,
        )

    await db.execute(
        f"""
        UPDATE analyses
        SET
            {field} = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            serialized,
            analysis_id,
        ),
    )

    await db.commit()


async def get_analysis(
    analysis_id: str,
) -> Optional[Dict[str, Any]]:

    db = await get_db()

    cursor = await db.execute(
        "SELECT * FROM analyses WHERE id = ?",
        (analysis_id,),
    )

    row = await cursor.fetchone()

    if row is None:
        return None

    return dict(row)


async def get_all_analyses() -> List[Dict[str, Any]]:

    db = await get_db()

    cursor = await db.execute(
        """
        SELECT
            id,
            original_filename,
            status,
            row_count,
            column_count,
            created_at
        FROM analyses
        ORDER BY created_at DESC
        """
    )

    rows = await cursor.fetchall()

    return [dict(row) for row in rows]


# ---------------- Chat Operations ---------------- #

async def save_chat_message(
    analysis_id: str,
    role: str,
    content: str,
) -> int:

    db = await get_db()

    cursor = await db.execute(
        """
        INSERT INTO chat_messages
        (analysis_id, role, content)
        VALUES (?, ?, ?)
        """,
        (
            analysis_id,
            role,
            content,
        ),
    )

    await db.commit()

    return cursor.lastrowid


async def get_chat_history(
    analysis_id: str,
    limit: int = 50,
) -> List[Dict[str, Any]]:

    db = await get_db()

    cursor = await db.execute(
        """
        SELECT
            role,
            content,
            created_at
        FROM chat_messages
        WHERE analysis_id = ?
        ORDER BY created_at ASC
        LIMIT ?
        """,
        (
            analysis_id,
            limit,
        ),
    )

    rows = await cursor.fetchall()

    return [dict(row) for row in rows]