"""Private subprocess for synthetic marketplace rehearsals. Standard library only."""

from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def _reservation(path, phase):
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            """SELECT w.state, w.handle, s.worker, w.id, w.job, w.provider, w.gpu, w.reserved,
                      w.started, w.deadline, j.picture, j.document
               FROM workers w JOIN jobs j ON j.id=w.job
               LEFT JOIN market_submissions s ON s.worker=w.id WHERE w.state!='CLOSED'"""
        ).fetchall()
        if len(rows) != 1:
            raise ValueError("Expected one outstanding reservation")
        identity = dict(rows[0])
        state = identity.pop("state")
        handle = identity.pop("handle")
        marker = identity.pop("worker")
        if phase == "intent":
            valid = state == "INTENT" and handle is None and marker is None
        else:
            valid = state == "PROVISIONING" and handle == "simulation-" + identity["id"] and marker == identity["id"]
        if not valid or identity["reserved"] < 0:
            raise ValueError("Invalid simulation phase")
    return identity


def _digest(path):
    with path.open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def acknowledge():
    path = Path("intent.sqlite")
    worker = _reservation(path, "intent")["id"]
    return sha256((worker + _digest(path)).encode("ascii")).hexdigest()


def durable(phase, expected, stream=None):
    """One trusted synthetic reservation per private directory on a POSIX host."""
    if phase not in ("intent", "receipt") or Path.cwd().stat().st_mode & 0o077:
        raise ValueError("Expected a private rehearsal directory and known phase")
    destination = Path(phase + ".sqlite")

    def verify(path):
        if path.is_symlink() or _digest(path) != expected:
            raise ValueError("Snapshot mismatch")
        identity = _reservation(path, phase)
        if phase == "receipt" and identity != _reservation(Path("intent.sqlite"), "intent"):
            raise ValueError("Receipt does not match intent")
        return sha256((identity["id"] + expected).encode("ascii")).hexdigest()

    if stream is not None:
        if phase == "intent" and Path("receipt.sqlite").exists():
            raise ValueError("Already received a receipt")
        limit = 8 * 1024 * 1024
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Synthetic journal too large")
        with tempfile.NamedTemporaryFile(dir=".") as staged:
            staged.write(data)
            staged.flush()
            os.fsync(staged.fileno())
            verify(Path(staged.name))
            try:
                os.link(staged.name, destination)
            except FileExistsError:
                pass  # Only an exact replay can pass the committed copy check.
    reply = verify(destination)
    directory = os.open(".", os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return reply


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(acknowledge())
    else:
        try:
            action, phase, expected = sys.argv[1:]
            if action not in ("store", "check"):
                raise ValueError("Unknown action")
            print(durable(phase, expected, sys.stdin.buffer if action == "store" else None))
        except (OSError, sqlite3.Error, ValueError, TypeError):
            sys.exit("Synthetic handoff refused")
