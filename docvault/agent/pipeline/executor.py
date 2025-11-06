from __future__ import annotations

import shutil
from pathlib import Path

from docvault.agent.core.audit import write_audit
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.protection import decrypt_file_from_storage, encrypt_file_at_rest

from .naming import unique_path

SELF_WRITTEN_PATHS: set[str] = set()


def move_document(conn, document_id: int, source: Path, destination_dir: Path, filename: str, expected_hash: str) -> Path:
    if not source.exists():
        raise FileNotFoundError(f"Source disappeared before move: {source}")
    actual_hash = sha256_file(source)
    if actual_hash != expected_hash:
        raise ValueError("Source hash changed before move; preserving original file")
    destination_dir.mkdir(parents=True, exist_ok=True)
    intended_destination = destination_dir / filename
    if source.resolve() == intended_destination.resolve():
        resolved_source = str(source.resolve())
        SELF_WRITTEN_PATHS.add(resolved_source)
        try:
            encrypt_file_at_rest(source)
        except Exception:
            SELF_WRITTEN_PATHS.discard(resolved_source)
            raise
        SELF_WRITTEN_PATHS.add(resolved_source)
        return source
    destination = unique_path(destination_dir / filename)
    old_path = str(source)
    shutil.move(str(source), str(destination))
    if not destination.exists():
        raise RuntimeError(f"Move verification failed: {destination}")
    SELF_WRITTEN_PATHS.add(str(destination.resolve()))
    try:
        encrypt_file_at_rest(destination)
    except Exception:
        SELF_WRITTEN_PATHS.discard(str(destination.resolve()))
        shutil.move(str(destination), str(source))
        raise
    SELF_WRITTEN_PATHS.add(str(destination.resolve()))
    write_audit(
        conn,
        document_id=document_id,
        action="move",
        old_path=old_path,
        new_path=str(destination),
        old_filename=source.name,
        new_filename=destination.name,
        metadata={"sha256": expected_hash},
    )
    conn.execute(
        "UPDATE documents SET current_path=?, current_filename=?, modified_at=CURRENT_TIMESTAMP WHERE id=?",
        (str(destination), destination.name, document_id),
    )
    return destination


def revert_document(conn, document_id: int) -> Path:
    row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise ValueError(f"Document not found: {document_id}")
    audits = conn.execute(
        "SELECT * FROM audit_log WHERE document_id=? AND action IN ('move','correction_move') ORDER BY id ASC",
        (document_id,),
    ).fetchall()
    if not audits:
        raise ValueError("No move audit history exists for this document")
    original = Path(audits[0]["old_path"])
    current = Path(row["current_path"])
    if not current.exists():
        raise FileNotFoundError(f"Current file does not exist: {current}")
    original.parent.mkdir(parents=True, exist_ok=True)
    destination = unique_path(original)
    shutil.move(str(current), str(destination))
    try:
        decrypt_file_from_storage(destination)
    except Exception:
        shutil.move(str(destination), str(current))
        raise
    write_audit(
        conn,
        document_id=document_id,
        action="revert",
        old_path=str(current),
        new_path=str(destination),
        old_filename=current.name,
        new_filename=destination.name,
    )
    conn.execute(
        "UPDATE documents SET current_path=?, current_filename=?, status='reverted', modified_at=CURRENT_TIMESTAMP WHERE id=?",
        (str(destination), destination.name, document_id),
    )
    return destination
