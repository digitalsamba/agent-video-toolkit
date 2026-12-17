"""Supervised two-worker trial. One provider, one journal, no replacement starts."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from blender_budget import Budget
from blender_channel import Channel
from blender_market import _render_batches, allocation, connect
from blender_session import lock
from blender_state import Journal
from blender_storage import PrivateStore


def _check_pair(db, approval, offers, terms):
    """Replay both holds on a snapshot before risking a partial launch."""
    with closing(Journal(":memory:", db.clock)) as trial:
        db.db.backup(trial.db)
        budget = Budget(trial)
        for i, quote in enumerate(offers):
            name = budget.reserve(
                approval.job_id, {**terms, **quote.offer}, approval, address=quote.address
            )
            budget.record(name, "PROVISIONING", handle=str(i))


def run_pair(approval, job, offers, terms, channel, *, sleep=time.sleep):
    """Use one thread per outbound worker and reunite before finalisation."""
    db = channel.db
    path = db.db.execute("PRAGMA database_list").fetchone()[2]
    if not path:
        raise ValueError("A durable worker journal is required")

    with lock(Path(path + ".market.lock")):
        return _run(approval, job, offers, terms, channel, sleep, path)


def _run(approval, job, offers, terms, channel, sleep, path):
    db = channel.db
    doc = job.to_dict()
    key = doc["id"]
    opts = doc["execution"]
    if (
        db.load(key) != job
        or channel.job != job
        or approval.job_id != key
        or approval.provider not in ("vast", "salad")
        or len(offers) != 2
        or opts["max_workers"] != 2
        or opts["sensitivity"] != "public"
    ):
        raise ValueError("Expected two supervised public workers on one journal")
    if db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
        raise ValueError("Reconcile open workers before starting a pair")
    result = channel.queue.recover()
    if any(result[k] for k in ("pending", "cleanup_failed", "io_failed")):
        raise RuntimeError("Resolve pending uploads first")
    channel.queue.outputs.inspect(db)
    db.refresh(key)
    if db.row(key)["state"] == "FINALISING":
        db.complete(key)
    if db.row(key)["state"] not in ("QUEUED", "RENDERING"):
        return db.status(key)
    counts = db.status(key)["counts"]
    if counts.get("LEASED") or counts.get("PENDING", 0) + counts.get("RETRY_PENDING", 0) <= opts["batch_size"]:
        raise ValueError("Need two available batches")
    _check_pair(db, approval, offers, terms)
    stop = threading.Event()
    first_created = threading.Event()
    ready = threading.Barrier(2)
    claimed = threading.Barrier(2)

    def abort():
        stop.set()
        ready.abort()
        claimed.abort()
        first_created.set()

    def serve(index):
        try:
            if index and (not first_created.wait(120) or ready.broken):
                raise RuntimeError("First submission failed")
            with (
                closing(Journal(path, db.clock)) as local,
                connect(approval.provider) as api,
                TemporaryDirectory(dir=channel.folder) as temp,
            ):
                budget = Budget(local)
                store = PrivateStore(channel.client, channel.store.bucket, job, clock=local.clock, journal=local)
                launch = Channel(job, channel.root, Path(temp), store)
                with allocation(
                    api, budget, approval, job, offers[index], terms, launch,
                    sleep=sleep, stop=stop, provisioned=None if index else first_created,
                ) as worker:
                    ready.wait(timeout=max(0, min(opts["idle_seconds"], worker.end - local.clock())))
                    budget.record(worker.name, "BUSY")
                    batch = local.claim(key, worker.name)
                    try:
                        if not batch:
                            raise RuntimeError("No work available")
                        claimed.wait(timeout=min(15, opts["lease_seconds"] / 2))
                    except BaseException:
                        local.release(batch)
                        raise
                    _render_batches(worker, budget, key, sleep, first=batch)
        except BaseException:
            abort()
            raise

    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            futures = [pool.submit(serve, i) for i in range(2)]
            wait(futures)
        except BaseException:
            abort()
            db.cancel(key)
            raise
    errors = [future.exception() for future in futures if future.exception()]
    if db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
        raise RuntimeError("Reconcile paired rentals before retrying")
    db.refresh(key)
    if db.row(key)["state"] == "FINALISING" and not channel.queue.outputs.inspect(db):
        db.complete(key)
    if errors:
        # Keep a completed job even when one worker failed. Surface the failed call separately.
        secondary = (threading.BrokenBarrierError, InterruptedError)
        raise next((e for e in errors if not isinstance(e, secondary)), errors[0])
    return db.status(key)
