from pathlib import Path

from docvault.agent.core.hashing import sha256_file


def test_hashing_same_and_different(tmp_path: Path):
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    c = tmp_path / "c.txt"
    a.write_text("same", encoding="utf-8")
    b.write_text("same", encoding="utf-8")
    c.write_text("different", encoding="utf-8")
    assert sha256_file(a) == sha256_file(b)
    assert sha256_file(a) != sha256_file(c)
