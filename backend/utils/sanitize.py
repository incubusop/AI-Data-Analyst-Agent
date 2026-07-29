"""
Filename sanitization and security utilities.

Prevents path traversal, strips dangerous characters, and generates
safe filenames with UUID prefixes for upload storage.
"""

import os
import re
import uuid
from pathlib import Path


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a user-provided filename to prevent path traversal
    and remove dangerous characters.

    Returns a safe filename with UUID prefix for uniqueness.
    """
    # Strip any directory components (path traversal prevention)
    filename = os.path.basename(filename)

    # Remove null bytes
    filename = filename.replace("\x00", "")

    # Keep only safe characters: alphanumeric, hyphens, underscores, dots
    name, ext = os.path.splitext(filename)
    name = re.sub(r"[^\w\-.]", "_", name)
    ext = re.sub(r"[^\w.]", "", ext)

    # Prevent hidden files
    name = name.lstrip(".")

    # Truncate excessively long names
    if len(name) > 100:
        name = name[:100]

    # Default if name is empty after sanitization
    if not name:
        name = "unnamed_file"

    # Add UUID prefix for uniqueness
    unique_prefix = uuid.uuid4().hex[:12]
    safe_name = f"{unique_prefix}_{name}{ext}"

    return safe_name


def validate_extension(filename: str, allowed: list[str]) -> bool:
    """Check if the file extension is in the allowed list."""
    ext = os.path.splitext(filename)[1].lower()
    return ext in [e.lower() for e in allowed]


def ensure_within_directory(file_path: Path, directory: Path) -> bool:
    """
    Verify that a resolved file path is within the expected directory.
    Prevents symlink-based path traversal.
    """
    try:
        file_path.resolve().relative_to(directory.resolve())
        return True
    except ValueError:
        return False
