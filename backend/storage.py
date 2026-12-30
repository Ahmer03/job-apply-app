"""Safe local file storage: atomic writes, one shared lock, no silent data loss."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

# Hold this around every read-modify-write sequence. Re-entrant, so helpers that
# take the lock themselves can be called while it is already held.
LOCK = threading.RLock()


class StorageError(RuntimeError):
    """A local data file could not be read or written."""


def read_json(path: Path, expected_type: type) -> Any:
    """Return parsed JSON, or None if the file does not exist.

    Raises StorageError for unreadable or damaged files, so that callers never
    mistake them for empty ones and overwrite them.
    """
    with LOCK:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except ValueError as exc:  # invalid JSON or invalid UTF-8
            raise StorageError(
                f"data/{path.name} is damaged and could not be read. It has not been changed. "
                "Repair the file, or move it elsewhere to start fresh."
            ) from exc
        except OSError as exc:
            raise StorageError(f"Could not open data/{path.name}: {exc.strerror or exc}") from exc
    if not isinstance(data, expected_type):
        raise StorageError(
            f"data/{path.name} does not have the expected format. It has not been changed."
        )
    return data


def write_bytes(path: Path, content: bytes) -> None:
    """Write to a temporary file, then swap it in, so a crash never leaves a partial file."""
    tmp_name = ""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        for attempt in range(5):
            try:
                os.replace(tmp_name, path)
                return
            except PermissionError:
                # On Windows an editor or virus scanner may briefly hold the file open
                if attempt == 4:
                    raise
                time.sleep(0.05 * (attempt + 1))
    except OSError as exc:
        if tmp_name:
            Path(tmp_name).unlink(missing_ok=True)
        raise StorageError(f"Could not save {path.name}: {exc.strerror or exc}") from exc


def write_json(path: Path, data: Any) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with LOCK:
        write_bytes(path, text.encode("utf-8"))
