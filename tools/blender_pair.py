"""Supervised two-worker trial. One provider, one journal, no replacement starts."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from blender_budget import Budget
from blender_channel import Channel
from blender_market import Marketplace, _render_batches, allocation, connect
from blender_session import lock
from blender_state import Journal
from blender_storage import PrivateStore


def _check_holds(db, approval, offers, terms):
    """Replay all holds on a snapshot before risking a partial launch."""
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

    offers = tuple(offers)
    if len(offers) != 2:
        raise ValueError("Live dispatch requires exactly two offers")
    with lock(Path(path + ".market.lock")):
        return _run(approval, job, offers, terms, channel, sleep, path, connector=connect)


def _run(approval, job, offers, terms, channel, sleep, path, *, connector):
    """Shared coordinator. Larger groups are exercised only with offline doubles."""
    count = len(offers)
    db = channel.db
    doc = job.to_dict()
    key = doc["id"]
    opts = doc["execution"]
    if (
        db.load(key) != job
        or channel.job != job
        or approval.job_id != key
        or approval.provider not in ("vast", "salad")
        or not 2 <= count <= 10
        or (count != 2 and connector is connect)
        or opts["max_workers"] != count
        or opts["sensitivity"] != "public"
    ):
        raise ValueError("Expected matching supervised public workers on one journal")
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
    pending = counts.get("PENDING", 0) + counts.get("RETRY_PENDING", 0)
    if counts.get("LEASED") or pending <= (count - 1) * opts["batch_size"]:
        raise ValueError("Need an available batch for every worker")
    _check_holds(db, approval, offers, terms)
    stop = threading.Event()
    # Each receipt permits exactly one successor. Keep the reservation/create
    # window serial while allowing readiness polling and rendering to overlap.
    receipts = [threading.Event() for _ in offers]
    ready = threading.Barrier(count)
    claimed = threading.Barrier(count)

    def abort():
        stop.set()
        ready.abort()
        claimed.abort()
        for receipt in receipts:
            receipt.set()

    def serve(index):
        try:
            if index and (not receipts[index - 1].wait(120) or stop.is_set()):
                raise InterruptedError("Earlier submission failed")
            with (
                closing(Journal(path, db.clock)) as local,
                connector(approval.provider) as api,
                TemporaryDirectory(dir=channel.folder) as temp,
            ):
                if count != 2 and isinstance(api, Marketplace):
                    raise ValueError("Larger rehearsals require simulated providers")
                budget = Budget(local)
                store = PrivateStore(channel.client, channel.store.bucket, job, clock=local.clock, journal=local)
                launch = Channel(job, channel.root, Path(temp), store)
                with allocation(
                    api, budget, approval, job, offers[index], terms, launch,
                    sleep=sleep, stop=stop, provisioned=receipts[index],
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

    with ThreadPoolExecutor(max_workers=count) as pool:
        try:
            futures = [pool.submit(serve, i) for i in range(count)]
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
