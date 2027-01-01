# -*- coding: utf-8 -*-
"""locked atomic JSONL storage primitives (moved verbatim from v3.1)."""
from pathlib import Path
import contextlib
import json
import os
import time
import uuid

from yslg.config import DATA
from yslg.output import fail


def _load_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                fail({"error": "corrupt_jsonl", "file": str(path), "line": lineno, "detail": str(e)})
    return out


def _atomic_write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / (path.name + ".tmp-" + uuid.uuid4().hex[:8])
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(str(tmp), str(path))
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _write_jsonl(path, rows):
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    _atomic_write_text(path, text)


def _atomic_write_json(path, obj):
    _atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


@contextlib.contextmanager
def data_lock(timeout=20.0):
    """跨进程排他锁（Windows msvcrt / POSIX fcntl），保护所有 read-modify-write 事务。"""
    DATA.mkdir(parents=True, exist_ok=True)
    lock_path = DATA / ".crm.lock"
    f = open(lock_path, "a+b")
    try:
        f.seek(0)
        deadline = time.time() + timeout
        if os.name == "nt":
            import msvcrt
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.time() > deadline:
                        fail({"error": "crm_lock_timeout", "timeout_sec": timeout})
                    time.sleep(0.05)
        else:
            import fcntl
            while True:
                try:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.time() > deadline:
                        fail({"error": "crm_lock_timeout", "timeout_sec": timeout})
                    time.sleep(0.05)
        yield
    finally:
        try:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        f.close()
