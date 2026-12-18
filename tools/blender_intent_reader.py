"""Private subprocess for synthetic marketplace rehearsals. Standard library only."""

from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3


def acknowledge():
    path = Path("intent.sqlite")
    with closing(sqlite3.connect("file:intent.sqlite?mode=ro&immutable=1", uri=True)) as db:
        rows = db.execute(
            """SELECT w.id, w.state, w.handle, w.reserved, s.worker
               FROM workers w LEFT JOIN market_submissions s ON s.worker=w.id
               WHERE w.state!='CLOSED'"""
        ).fetchall()
        if len(rows) != 1:
            raise ValueError("Expected one outstanding reservation")
        worker, state, handle, reserved, marker = rows[0]
        if state != "INTENT" or handle is not None or reserved < 0 or marker is not None:
            raise ValueError("Expected an unsubmitted reservation")
    with path.open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return sha256((worker + digest.hexdigest()).encode("ascii")).hexdigest()


if __name__ == "__main__":
    print(acknowledge())
