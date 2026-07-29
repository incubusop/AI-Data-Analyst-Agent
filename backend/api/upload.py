"""
Upload API route.

POST /api/upload — accepts multipart file uploads, validates,
saves to disk, and returns a dataset preview.
"""

import json
import uuid
import logging

from fastapi import APIRouter, File, UploadFile, HTTPException

from backend.models.schemas import UploadResponse, ErrorResponse
from backend.services.file_service import (
    validate_upload,
    save_upload,
    load_dataset,
    get_column_info,
    get_preview_data,
    FileValidationError,
)
from backend.database.models import create_analysis

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/upload",
    response_model=UploadResponse,
    responses={400: {"model": ErrorResponse}, 413: {"model": ErrorResponse}},
    summary="Upload a CSV or Excel dataset",
)
async def upload_file(file: UploadFile = File(...)):
    """
    Upload a dataset file for analysis.

    Accepts CSV (.csv) and Excel (.xlsx, .xls) files up to 50 MB.
    Returns a preview of the first 20 rows and column metadata.
    """
    try:
        # Read file content
        content = await file.read()
        file_size = len(content)

        # Validate
        safe_filename = validate_upload(file.filename or "", file_size)

        # Save to disk
        file_path = await save_upload(content, safe_filename)

        # Load and preview
        df = load_dataset(file_path)
        column_info = get_column_info(df)
        preview = get_preview_data(df, max_rows=20)

        # Generate analysis ID
        analysis_id = uuid.uuid4().hex[:16]

        # Store in database
        await create_analysis(
            analysis_id=analysis_id,
            filename=safe_filename,
            original_filename=file.filename or "unknown",
            file_path=str(file_path),
            row_count=len(df),
            column_count=len(df.columns),
            file_size_bytes=file_size,
            preview_data=json.dumps(preview),
        )

        logger.info(
            "Upload complete: %s → %s (%d×%d)",
            file.filename, analysis_id, len(df), len(df.columns),
        )

        return UploadResponse(
            analysis_id=analysis_id,
            filename=file.filename or "unknown",
            rows=len(df),
            columns=len(df.columns),
            file_size_bytes=file_size,
            column_info=column_info,
            preview=preview,
        )

    except FileValidationError as e:
        logger.warning("Upload validation failed: %s", e)
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        logger.error("Upload failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)[:200]}")
