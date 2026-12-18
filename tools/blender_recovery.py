"""Rehearse receipt-only recovery on an isolated copy with a simulated marketplace."""

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import time

from blender_audit import _compare, _snapshot
from blender_budget import Budget, exposure
from blender_job import _unique, _utc
from blender_market import CatalogError, reconcile
from blender_session import digest
from blender_state import Journal


class _Marketplace:
    def __init__(self, provider, resources, outcome):
        self.provider = provider
        self.resources = resources
        self.outcome = outcome

    def find(self, name, *, expected):
        for item in self.resources:
            if item == {"id": expected, "name": name}:
                return expected, None
        return None

    def destroy(self, name, handle, *, sleep, acknowledged, on_delete):
        if acknowledged or not self.find(name, expected=handle):
            raise CatalogError("Review previous deletion")
        if self.outcome == "failed":
            raise CatalogError("Deletion refused")
        if self.outcome == "unknown":
            on_delete()
            raise CatalogError("Unable to confirm absence")
        self.resources.remove({"id": handle, "name": name})
        on_delete()


def _verify(path, provider, fence, observed, now):
    data = json.loads(Path(fence).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (
        set(data) != {"provider", "sha256", "snapshot_at", "fenced_at", "restart_disabled", "account_verified"}
        or data["provider"] != provider
        or data["restart_disabled"] is not True
        or data["account_verified"] is not True
        or data["sha256"] != digest(path)
    ):
        raise ValueError("Invalid fence")
    captured = _utc(data["snapshot_at"]).timestamp()
    fenced = _utc(data["fenced_at"]).timestamp()
    if not now - 300 <= captured <= fenced <= observed <= now:
        raise ValueError("Stale evidence")
    return captured


def drill(provider, snapshot, inventory, fence, deletion):
    result = dict(simulation=True, provider=provider, ok=False, attempted=0)
    try:
        if deletion not in ("success", "failed", "unknown"):
            raise ValueError("Invalid scenario")
        resources, timestamp = _snapshot(inventory, provider)
        observed = _utc(timestamp).timestamp()
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "drill.sqlite"
            if any(os.path.lexists(str(snapshot) + suffix) for suffix in ("-wal", "-shm", "-journal")):
                raise ValueError("Expected standalone snapshot")
            shutil.copyfile(snapshot, copy)
            captured = _verify(copy, provider, fence, observed, time.time())
            # Check receipt tables before writable Journal can create missing ones.
            with closing(Journal(copy, readonly=True)) as reader:
                reader.db.execute("SELECT worker,handle FROM market_deletions LIMIT 0")
                if reader.db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or reader.db.execute(
                    "PRAGMA foreign_key_check"
                ).fetchone():
                    raise ValueError("Invalid snapshot")
            with closing(Journal(copy, clock=lambda: observed)) as db:
                rows = list(db.db.execute("SELECT * FROM workers"))
                if any(max(w["started"], w["seen"], w["ended"] or 0) > captured for w in rows):
                    raise ValueError("Snapshot predates worker")
                latest = db.db.execute("SELECT MAX(at) FROM events").fetchone()[0]
                if latest is not None and latest > captured:
                    raise ValueError("Snapshot predates event")
                before = _compare(db, provider, resources, observed)
                held = sum(map(exposure, rows))
                result.update(before=before, retained_micro_usd=held)
                if before["untracked"] or set(before["counts"]) - {"DUE"}:
                    result["error"] = "Review inventory and ownership before simulated cleanup"
                    return result

                if db.db.execute(
                    "SELECT 1 FROM workers w JOIN market_deletions d ON d.worker=w.id WHERE w.state!='CLOSED'"
                ).fetchone():
                    result["error"] = "Review previous deletion acknowledgement"
                    return result

                api = _Marketplace(provider, resources, deletion)
                budget = Budget(db)
                for row in rows:
                    if row["state"] == "CLOSED":
                        continue
                    result["attempted"] += 1
                    try:
                        reconcile(api, budget, row["id"], require_receipt=True)
                    except CatalogError:
                        result["error"] = "Deletion failed" if deletion == "failed" else "Absence unconfirmed"
                        break
                after = _compare(db, provider, resources, observed)
                remaining = sum(map(exposure, db.db.execute("SELECT * FROM workers")))
                result.update(after=after, scenario=deletion, retained_micro_usd=remaining)
                result["ok"] = after["ok"] and held == remaining and "error" not in result
    except (OSError, sqlite3.Error, TypeError, ValueError, KeyError, OverflowError, RecursionError):
        result["error"] = "Check standalone snapshot, digest, fencing evidence and recent complete inventory"
    return result
