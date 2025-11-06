from __future__ import annotations

import ctypes
import logging
import os
import sys
import tempfile
import threading
import sqlite3
from contextlib import AbstractContextManager, contextmanager
from ctypes import wintypes
from pathlib import Path
from typing import Callable, Iterator

ENCRYPTED_FILE_HEADER = b"DOCVAULT-DPAPI-FILE\x01"
_logger = logging.getLogger(__name__)
_MIGRATION_LOCK = threading.Lock()
_MIGRATED_DEFAULT_DATABASE: Path | None = None


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def protect_bytes(data: bytes, description: str) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("Windows DPAPI encryption is available only on Windows.")
    return _dpapi(data, description, protect=True)


def unprotect_bytes(data: bytes, description: str) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("Windows DPAPI encryption is available only on Windows.")
    return _dpapi(data, description, protect=False)


def encrypt_file_at_rest(path: Path) -> None:
    content = path.read_bytes()
    if content.startswith(ENCRYPTED_FILE_HEADER):
        return
    protected = ENCRYPTED_FILE_HEADER + protect_bytes(content, "DocVault managed document")
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(protected)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def migrate_managed_document_files(db_path: Path | None = None) -> int:
    global _MIGRATED_DEFAULT_DATABASE
    from docvault.agent.core.database import get_connection
    from docvault.agent.core.config import get_settings

    default_path = get_settings().database_path
    if db_path is None:
        with _MIGRATION_LOCK:
            if _MIGRATED_DEFAULT_DATABASE == default_path:
                return 0
            migrated = _migrate_document_files(get_connection)
            _MIGRATED_DEFAULT_DATABASE = default_path
            return migrated

    def connection():
        return get_connection(db_path)

    return _migrate_document_files(connection)


def _migrate_document_files(
    connection_factory: Callable[[], AbstractContextManager[sqlite3.Connection]],
) -> int:
    with connection_factory() as conn:
        rows = conn.execute(
            """
            SELECT current_path FROM documents
            WHERE status IN ('processed','approved','corrected','needs_review','review_recommended')
            """
        ).fetchall()
    migrated = 0
    for row in rows:
        path = Path(row["current_path"])
        if not path.is_file():
            continue
        was_encrypted = path.read_bytes().startswith(ENCRYPTED_FILE_HEADER)
        encrypt_file_at_rest(path)
        migrated += not was_encrypted
    if migrated:
        _logger.info("Encrypted %d existing managed document file(s) with Windows DPAPI", migrated)
    return migrated


def store_protected_file(path: Path, content: bytes, description: str) -> None:
    protected = ENCRYPTED_FILE_HEADER + protect_bytes(content, description)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(protected)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def read_protected_file(path: Path, description: str) -> bytes:
    raw = path.read_bytes()
    if raw.startswith(ENCRYPTED_FILE_HEADER):
        return read_file_bytes(path)
    store_protected_file(path, raw, description)
    return raw


def decrypt_file_from_storage(path: Path) -> None:
    content = path.read_bytes()
    if not content.startswith(ENCRYPTED_FILE_HEADER):
        return
    plaintext = unprotect_bytes(
        content[len(ENCRYPTED_FILE_HEADER):],
        "DocVault managed document",
    )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(plaintext)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def read_file_bytes(path: Path) -> bytes:
    content = path.read_bytes()
    if not content.startswith(ENCRYPTED_FILE_HEADER):
        return content
    return unprotect_bytes(
        content[len(ENCRYPTED_FILE_HEADER):],
        "DocVault managed document",
    )


def create_plaintext_temporary(path: Path) -> Path:
    content = read_file_bytes(path)
    with tempfile.NamedTemporaryFile(
        mode="wb",
        suffix=path.suffix,
        prefix="docvault_decrypted_",
        delete=False,
    ) as temporary:
        temporary.write(content)
        return Path(temporary.name)


@contextmanager
def materialize_file(path: Path) -> Iterator[Path]:
    content = path.read_bytes()
    if not content.startswith(ENCRYPTED_FILE_HEADER):
        yield path
        return
    plaintext = unprotect_bytes(
        content[len(ENCRYPTED_FILE_HEADER):],
        "DocVault managed document",
    )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=path.suffix,
            prefix="docvault_decrypted_",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(plaintext)
        yield temporary_path
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def schedule_temporary_cleanup(path: Path, delay_seconds: int = 600) -> None:
    timer = threading.Timer(delay_seconds, path.unlink, kwargs={"missing_ok": True})
    timer.daemon = True
    timer.start()


def _dpapi(data: bytes, description: str, *, protect: bool) -> bytes:
    if not data:
        raise ValueError("DPAPI cannot protect an empty payload.")
    source_buffer = ctypes.create_string_buffer(data)
    source = _DataBlob(len(data), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_byte)))
    destination = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    if protect:
        function = crypt32.CryptProtectData
        function.argtypes = [
            ctypes.POINTER(_DataBlob),
            wintypes.LPCWSTR,
            ctypes.POINTER(_DataBlob),
            wintypes.LPVOID,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(_DataBlob),
        ]
        function.restype = wintypes.BOOL
        succeeded = function(
            ctypes.byref(source),
            description,
            None,
            None,
            None,
            0x1,
            ctypes.byref(destination),
        )
    else:
        function = crypt32.CryptUnprotectData
        function.argtypes = [
            ctypes.POINTER(_DataBlob),
            ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(_DataBlob),
            wintypes.LPVOID,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(_DataBlob),
        ]
        function.restype = wintypes.BOOL
        succeeded = function(
            ctypes.byref(source),
            None,
            None,
            None,
            None,
            0x1,
            ctypes.byref(destination),
        )
    if not succeeded:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(destination.pbData, destination.cbData)
    finally:
        local_free = ctypes.WinDLL("kernel32", use_last_error=True).LocalFree
        local_free.argtypes = [wintypes.HLOCAL]
        local_free.restype = wintypes.HLOCAL
        local_free(destination.pbData)
