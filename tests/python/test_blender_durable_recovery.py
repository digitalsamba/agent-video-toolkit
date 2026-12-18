"""Synthetic reservations only. Each transfer runs a fresh standard-library reader."""

from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from test_blender_job import fixture, RenderJob
from test_blender_plan import quote
from blender_batch import recovery_snapshot
from blender_budget import Approval, Budget
from blender_operator import _handoff
from blender_state import Journal

READER = Path(__file__).resolve().parents[2] / "tools/blender_intent_reader.py"


def _reserve(db, provider):
    data = fixture()
    data["execution"].update(providers=[provider], sensitivity="public", regions=["ANY"])
    job = RenderJob.resolve(**data, frames=[1])
    offer = quote(provider=provider, backend="CUDA", region="ANY", bounded_extras=True)
    key = db.submit(job)
    budget = Budget(db)
    approval = Approval(key, job.picture_hash, provider, "ANY", 1, offer["expires"])
    worker = budget.reserve(key, offer, approval)
    return key, budget, worker


def exercise(provider, transfer):
    """Use a fresh private destination. transfer(phase, digest, bytes or None) returns bytes."""
    def refused(phase, digest, data):
        try:
            transfer(phase, digest, data)
        except subprocess.CalledProcessError as exc:
            if exc.returncode == 1 and b"Synthetic handoff refused" in exc.stderr:
                return
            raise
        raise AssertionError("Invalid transfer accepted")

    with tempfile.TemporaryDirectory() as source:
        path = Path(source) / "controller.sqlite"
        with closing(Journal(path, clock=lambda: 1797466800)) as db:
            key, budget, worker = _reserve(db, provider)
            saved = {}

            def reader(folder, digest):
                body = (folder / "intent.sqlite").read_bytes()
                if not saved:
                    refused("intent", digest, body[:100])
                    transfer("intent", digest, body)
                    saved["intent"] = (digest, body)
                    raise TimeoutError("Simulated lost reply")
                if saved["intent"] != (digest, body):
                    raise AssertionError("Changed reservation on retry")
                return transfer("intent", digest, body)

            try:
                _handoff(db, path, worker, reader=reader)
            except ValueError as exc:
                if "reader unavailable" not in str(exc):
                    raise
            else:
                raise AssertionError("Submitted without acknowledgement")
            if db.db.execute("SELECT COUNT(*) FROM market_submissions").fetchone()[0]:
                raise AssertionError("Unexpected submission marker")
            _handoff(db, path, worker, reader=reader)
            budget.record(worker, "PROVISIONING", handle="simulation-" + worker)
            receipt = Path(source) / "receipt.sqlite"
            digest = recovery_snapshot(path, receipt)["sha256"]
            body = receipt.read_bytes()
            saved["receipt"] = (digest, body)
            refused("receipt", digest, body[:-1])
            with closing(sqlite3.connect(receipt)) as altered, altered:
                altered.execute("UPDATE workers SET reserved=reserved+1")
            other = receipt.read_bytes()
            refused("receipt", sha256(other).hexdigest(), other)
            ack = transfer("receipt", digest, body)
            if ack.strip() != sha256((worker + digest).encode("ascii")).hexdigest().encode("ascii"):
                raise AssertionError("Wrong receipt acknowledgement")
            if ack != transfer("receipt", digest, body):
                raise AssertionError("Receipt replay changed")
            refused("intent", *saved["intent"])
            db.event(key, "LATER")
            changed = Path(source) / "changed.sqlite"
            refused("receipt", recovery_snapshot(path, changed)["sha256"], changed.read_bytes())

    # The source and its journal have gone. Reopen each remote copy in another process.
    for phase, (digest, _) in saved.items():
        expected = sha256((worker + digest).encode("ascii")).hexdigest().encode("ascii")
        if transfer(phase, digest, None).strip() != expected:
            raise AssertionError("Stored phase changed")
    return dict(provider=provider, simulation=True, lost_reply_blocked=True, phases_verified=len(saved))


@unittest.skipUnless(os.name == "posix", "Directory sync requires POSIX")
class HandoffTests(unittest.TestCase):
    def test_sync_failures_withhold_acknowledgement(self):
        from io import BytesIO
        from unittest.mock import patch
        from blender_intent_reader import durable

        with tempfile.TemporaryDirectory() as target:
            source = Path(target) / "controller.sqlite"
            export = source.with_name("export.sqlite")
            with closing(Journal(source, clock=lambda: 1797466800)) as db:
                _reserve(db, "salad")
                digest = recovery_snapshot(source, export)["sha256"]
            data = export.read_bytes()
            previous = Path.cwd()
            try:
                os.chdir(target)
                with patch("os.fsync", side_effect=OSError("file sync failed")):
                    with self.assertRaises(OSError):
                        durable("intent", digest, BytesIO(data))
                self.assertFalse(Path("intent.sqlite").exists())
                with patch("os.fsync", side_effect=[None, OSError("directory sync failed")]):
                    with self.assertRaises(OSError):
                        durable("intent", digest, BytesIO(data))
                self.assertEqual(Path("intent.sqlite").read_bytes(), data)
                self.assertEqual(durable("intent", digest, BytesIO(data)), durable("intent", digest))
            finally:
                os.chdir(previous)

    def test_two_phase_restart(self):
        for provider in ("salad", "vast"):
            with self.subTest(provider=provider), tempfile.TemporaryDirectory() as target:
                def transfer(phase, digest, data):
                    action = "check" if data is None else "store"
                    return subprocess.run(
                        [sys.executable, "-ISB", READER, action, phase, digest],
                        cwd=target, input=data, capture_output=True, timeout=10, check=True, env={},
                    ).stdout

                self.assertEqual(exercise(provider, transfer)["phases_verified"], 2)
                self.assertEqual(sorted(os.listdir(target)), ["intent.sqlite", "receipt.sqlite"])
