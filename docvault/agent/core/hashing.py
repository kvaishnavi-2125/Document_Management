from __future__ import annotations

import hashlib
from pathlib import Path

from .protection import read_file_bytes


def sha256_file(path: Path | str, chunk_size: int = 1024 * 1024) -> str:
    file_path = Path(path)
    digest = hashlib.sha256()
    content = read_file_bytes(file_path)
    for offset in range(0, len(content), chunk_size):
        digest.update(content[offset:offset + chunk_size])
    return digest.hexdigest()
