from __future__ import annotations

from pathlib import Path


def ensure_file_exists(file_path: str) -> Path:
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    return path


def read_binary_file(file_path: str) -> bytes:
    path = ensure_file_exists(file_path)
    return path.read_bytes()
