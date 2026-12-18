"""Synthetic cross-host watchdog exercise. No account access or render assets."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, nullcontext
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from blender_budget import Budget, exposure
from blender_market import CatalogError, reconcile
from blender_recovery import _Marketplace
from blender_session import digest
from blender_state import Journal
from blender_watchdog import watch

PROVIDERS = ("salad", "vast")
NAME = "studio-0000000000000001"


def stage(folder, delay):
    """Run on the source. Keep just two checked exports and the separate digest record."""
    from blender_batch import recovery_snapshot
    from test_blender_job import RenderJob, fixture

    hashes = {}
    deadline = time.time() + delay
    with tempfile.TemporaryDirectory() as source:
        for provider in PROVIDERS:
            path = Path(source) / provider
            data = fixture()
            data["execution"].update(providers=[provider], regions=["ANY"], sensitivity="public")
            with closing(Journal(path)) as db:
                key = db.submit(RenderJob.resolve(**data, frames=[1]))
                now = time.time()
                db.db.execute(
                    """INSERT INTO workers(id,job,provider,state,started,deadline,seen,handle,reserved)
                    VALUES(?,?,?,'BUSY',?,?,?,'123456',250000)""",
                    (NAME, key, provider, now, deadline, now),
                )
                db.db.execute("INSERT INTO market_submissions VALUES(?)", (NAME,))
                hashes[provider] = recovery_snapshot(path, folder / f"{provider}.sqlite")["sha256"]
    return hashes


def _exercise(folder, provider, expected):
    path = folder / f"{provider}.sqlite"
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / "copy.sqlite"
        shutil.copyfile(path, copy)
        if digest(copy) != expected:
            raise ValueError("Snapshot mismatch")
        with closing(Journal(copy)) as db:
            row = db.db.execute("SELECT * FROM workers").fetchone()
            if row["provider"] != provider or row["id"] != NAME or row["handle"] != "123456":
                raise ValueError("Unexpected synthetic worker")
            remaining = row["deadline"] - time.time()
            if not 0 < remaining <= 120:
                raise ValueError("Expected a pending deadline within two minutes")
            api = _Marketplace(provider, [{"id": row["handle"], "name": NAME}], "success")
            # An open pipe rules out local EOF as the reason for cleanup.
            read, write = os.pipe()
            with os.fdopen(read) as pipe, os.fdopen(write, "w"):
                watch(db, NAME, pipe, lambda: None, connector=lambda _: nullcontext(api))
            closed = db.db.execute("SELECT * FROM workers").fetchone()
            if (api.resources or closed["state"] != "CLOSED" or closed["ended"] < row["deadline"]
                    or exposure(closed) != exposure(row)):
                raise RuntimeError("Deadline or hold check failed")

        # A stale receipt must never authorize removal of the replacement.
        shutil.copyfile(path, copy)
        if digest(copy) != expected:
            raise ValueError("Snapshot mismatch")
        with closing(Journal(copy)) as db:
            replacement = _Marketplace(provider, [{"id": "999", "name": NAME}], "success")
            with patch.object(replacement, "destroy", side_effect=AssertionError) as destroy:
                try:
                    reconcile(replacement, Budget(db), NAME, require_receipt=True)
                except CatalogError:
                    pass
                else:
                    raise RuntimeError("Changed identity accepted")
                destroy.assert_not_called()
            unresolved = db.db.execute("SELECT * FROM workers").fetchone()
            if unresolved["state"] != "CLEANUP_REQUIRED" or exposure(unresolved) != exposure(row):
                raise RuntimeError("Lost unresolved hold")
        if digest(path) != expected:
            raise RuntimeError("Original export changed")
        return dict(provider=provider, waited_s=round(remaining, 3),
                    late_s=round(closed["ended"] - row["deadline"], 3),
                    retained_micro_usd=exposure(unresolved), replacement_refused=True)


def receive(folder, hashes):
    """Run with only the test modules, synthetic exports and expected hashes."""
    with (patch("socket.socket", side_effect=AssertionError),
          patch("blender_market.credentials", side_effect=AssertionError),
          ThreadPoolExecutor(max_workers=2) as pool):
        futures = [pool.submit(_exercise, folder, p, hashes[p]) for p in PROVIDERS]
        return [task.result() for task in futures]


@unittest.skipUnless(os.name == "posix", "POSIX watchdog pipes required")
class HostHandoffTests(unittest.TestCase):
    def test_deadline_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            hashes = stage(folder, 6)
            results = receive(folder, hashes)
            self.assertEqual([r["provider"] for r in results], list(PROVIDERS))
            self.assertTrue(all(r["retained_micro_usd"] == 250000 for r in results))
            # Allow for the one-second polling interval and scheduling on shared CI.
            self.assertTrue(all(0 <= r["late_s"] <= 5 for r in results), results)
            with self.assertRaisesRegex(ValueError, "Snapshot mismatch"):
                receive(folder, dict.fromkeys(PROVIDERS, "0" * 64))
