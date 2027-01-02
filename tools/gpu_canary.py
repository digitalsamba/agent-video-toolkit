"""Rehearse V1 with a fixed public command. Live transport stays disabled pending V1 expiry evidence."""

import argparse
import json
from pathlib import Path
import sqlite3
import time
import uuid

from blender_channel import IMAGE
from gpu_plan import fingerprint, require


def public_probe():
    return dict(provider="vast", trial="V1", image=IMAGE, command=["/bin/true"], files=[], workers=1)


def begin(db, name, request, approval, expires, create, *, clock=time.time):
    """Persist a single attempt before dispatch. A timeout consumes the slot."""
    require(request == public_probe() and fingerprint(request) == fingerprint(public_probe()), "Unexpected V1 payload")
    require(approval == fingerprint([name, request, expires]), "Review the exact V1 probe first")
    require(clock() < expires <= clock() + 120, "Refresh the canary preview")
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS v1 (
            slot INTEGER PRIMARY KEY CHECK(slot=1), name TEXT UNIQUE, approval TEXT, handle TEXT, state TEXT)""")
        db.execute("INSERT INTO v1 VALUES(1,?,?,NULL,'pending')", (name, approval))
    if clock() >= expires:
        with db:
            db.execute("UPDATE v1 SET state='expired_before_dispatch' WHERE slot=1")
        raise ValueError("Canary expired after reservation")
    handle = create(name, public_probe())
    if type(handle) is int:
        handle = str(handle)
    try:
        receipt(db, name, handle)
    except sqlite3.Error as error:
        raise RuntimeError(f"Keep private receipt {handle} for manual reconciliation. Do not retry") from error
    return handle


def receipt(db, name, handle):
    require(isinstance(handle, str) and handle.isdecimal() and int(handle) > 0, "Invalid receipt")
    with db:
        result = db.execute("UPDATE v1 SET handle=?,state='created' WHERE name=? AND state='pending'", (handle, name))
        require(result.rowcount == 1, "Duplicate or unknown receipt")


def recover(db, api, *, sleep=time.sleep, spacing=0):
    """Use complete inventory and immutable receipt. Absence alone never releases an intent."""
    name, handle, state = db.execute("SELECT name,handle,state FROM v1 WHERE slot=1").fetchone()
    if state == "closed":
        return
    require(state != "expired_before_dispatch", "Expired without dispatch. Keep the consumed slot")
    require(handle, "Unconfirmed creation. Obtain the exact receipt before cleanup")
    from blender_market import Transient

    def audit():
        for attempt in range(3):
            try:
                return api.audit_inventory()
            except Transient:
                if attempt == 2:
                    raise
                sleep(20)

    inventory = audit()
    matches = [r for r in inventory if r["name"] == name or r["id"] == handle]
    require(matches == [dict(name=name, id=handle)] or (state in ("deleting", "acknowledged") and not matches),
            "Ambiguous or missing canary")
    def acknowledge():
        with db:
            db.execute("UPDATE v1 SET state='acknowledged' WHERE slot=1")

    acknowledged = state == "acknowledged" and not matches
    if not acknowledged:
        with db:
            db.execute("UPDATE v1 SET state='deleting' WHERE slot=1")
    if spacing:
        sleep(spacing)
    api.destroy(name, handle, sleep=sleep, acknowledged=acknowledged, on_delete=acknowledge)
    if spacing:
        sleep(spacing)
    acknowledge()
    require(not any(r["name"] == name or r["id"] == handle for r in audit()),
            "Verify deletion before closing")
    with db:
        db.execute("UPDATE v1 SET state='closed' WHERE slot=1")


LOSS_KEYS = ("stopped_s", "compute_deleted_s", "storage_deleted_s", "final_bill_micros")


def check_loss(events):
    for key in LOSS_KEYS:
        require(type(events.get(key)) is int and events[key] >= 0, f"Unconfirmed {key}")
    require(events["stopped_s"] <= 900, "Provider deadline missed")
    require(events["stopped_s"] <= events["compute_deleted_s"] <= events["storage_deleted_s"] <= 960,
            "Unbounded compute or storage cleanup")
    require(events["final_bill_micros"] <= 100000, "Simulated charge exceeded reserve")


def loss_drill(path, *, boot_deadline=900, disk_delay=35, bill=85000):
    """Simulated remote journal, stalled boot and laptop loss before a creation reply."""
    from contextlib import closing

    with path.open("xb"):
        pass
    request = public_probe()
    name = "v1-" + uuid.uuid4().hex

    # A hypothetical provider has a hard deadline and an independent receipt log.
    # No Vast client or credentials are available to this simulation.
    with closing(sqlite3.connect(path)) as provider:
        provider.execute("CREATE TABLE simulated_events (event TEXT PRIMARY KEY, value INTEGER)")
        provider.execute("CREATE TABLE simulated_contract (name TEXT, handle TEXT, deadline INTEGER)")

        def record(key, value):
            with provider:
                provider.execute("INSERT INTO simulated_events VALUES (?,?)", (key, value))

        def create(label, payload):
            with provider:
                provider.execute("INSERT INTO simulated_contract VALUES (?,?,?)", (label, "1", boot_deadline))
            raise TimeoutError("Lost controller before receipt")

        with closing(sqlite3.connect(path)) as laptop:
            try:
                begin(laptop, name, request, fingerprint([name, request, 120]), 120, create, clock=lambda: 0)
            except TimeoutError:
                pass

        label, handle, deadline = provider.execute("SELECT * FROM simulated_contract").fetchone()
        record("stopped_s", deadline)

        class Cleaner:
            def audit_inventory(self):
                if provider.execute("SELECT 1 FROM simulated_events WHERE event='compute_deleted_s'").fetchone():
                    return []
                return [dict(name=label, id=handle)]

            def destroy(self, worker, resource, *, on_delete, **kwargs):
                require((worker, resource) == (label, handle), "Wrong simulated resource")
                record("compute_deleted_s", deadline + 5)
                on_delete()

        with closing(sqlite3.connect(path)) as cleaner:
            receipt(cleaner, label, handle)
            recover(cleaner, Cleaner())
        # Instance deletion is durable before closing compute. Disk and bill arrive later.
        deleted, = provider.execute("SELECT value FROM simulated_events WHERE event='compute_deleted_s'").fetchone()
        if disk_delay is not None:
            record("storage_deleted_s", deleted + disk_delay)
        if bill is not None:
            record("final_bill_micros", bill)
        evidence = dict(provider.execute("SELECT event,value FROM simulated_events"))
        check_loss(evidence)
    return dict(status="simulated_settled", simulated=True, live_enabled=False, evidence=evidence)


class PollWindow:
    """Share one monotonic read deadline between observation and cleanup."""
    def __init__(self, clock=time.monotonic, sleep=time.sleep):
        self.clock = clock
        self.sleep = sleep
        self.next_read = clock()

    def cleanup(self, db, api):
        remaining = self.next_read - self.clock()
        if remaining > 0:
            self.sleep(remaining)
        recover(db, api, sleep=self.sleep, spacing=10)


def monitor(api, name, handle, rate, deadline, healthy, collect, *, window):
    """Observe an existing receipt. Caller owns cleanup and supplies bounded, validated reads."""
    from blender_market import Transient
    from blender_provider import _positive

    require(_positive(rate) and _positive(deadline), "Invalid supervision limits")
    clock = window.clock
    failures = 0
    running = complete = False

    def check():
        if not healthy():
            raise RuntimeError("Supervision interrupted")
        if clock() >= deadline:
            raise TimeoutError("Supervision expired")

    while True:
        check()
        if clock() >= window.next_read:
            try:
                row = api.find(name, expected=handle)
            except Transient:
                running = False
                window.next_read = clock() + 20
                failures += 1
                if failures >= 3:
                    raise
            else:
                window.next_read = clock() + 14
                failures = 0
                running = False
                if row is not None:
                    actual, ready, price = row
                    require(actual == handle, "Worker identity changed")
                    if ready or price is not None:
                        require(_positive(price) and price <= rate, "Unverified worker rate")
                    running = ready is True
            check()
        if not complete:
            complete = collect() is True
            check()
        if complete and running:
            return
        window.sleep(max(0, min(2, deadline - clock())))


def poll_drill():
    """Replay the supervised trial timing with an injected throttle and no network."""
    from contextlib import closing
    from blender_market import Transient, Vast

    now = 0
    reads = []
    cleanup_reads = []

    def advance(seconds):
        nonlocal now
        now += seconds

    class Replay(Vast):
        active = False

        def create(self, name, payload):
            self.active = True
            return "1"

        def find(self, name, *, expected=None):
            if cleanup_reads:
                cleanup_reads.append(now)
                if len(cleanup_reads) == 2:
                    raise Transient("Simulated cleanup throttle")
            else:
                reads.append(now)
                if len(reads) == 2:
                    raise Transient("Simulated throttle")
            if self.active:
                return "1", now >= 82, 0.4

        def audit_inventory(self):
            cleanup_reads.append(now)
            return [dict(name="probe", id="1")] if self.active else []

        def _delete(self, name, handle):
            require((name, handle) == ("probe", "1"), "Wrong simulated receipt")
            self.active = False

    api = Replay(None, ["offline"])
    request = public_probe()
    with closing(sqlite3.connect(":memory:")) as db:
        handle = begin(db, "probe", request, fingerprint(["probe", request, 120]), 120,
                       api.create, clock=lambda: now)
        window = PollWindow(lambda: now, advance)
        try:
            monitor(api, "probe", handle, 0.4, 225, lambda: True, lambda: now >= 118,
                    window=window)
            returned = now
        finally:
            window.cleanup(db, api)
        state, = db.execute("SELECT state FROM v1").fetchone()
    return dict(simulated=True, live_enabled=False, inventory_s=reads, returned_s=returned,
                cleanup_reads_s=cleanup_reads, closed_s=now, status=state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--loss-drill", type=Path, help="new journal for simulated controller loss during boot")
    modes.add_argument("--drill", type=Path, help="new local SQLite journal for one simulated launch")
    modes.add_argument("--poll-drill", action="store_true", help="simulate throttled startup and frame collection")
    args = parser.parse_args()
    if args.poll_drill:
        print(json.dumps(poll_drill()))
        return
    if args.loss_drill:
        print(json.dumps(loss_drill(args.loss_drill)))
        return
    if not args.drill:
        parser.error("Live V1 disabled. Use --drill with a new journal")
    # Exclusive creation also prevents opening historical ledgers.
    with args.drill.open("xb"):
        pass
    from blender_market import Vast

    class Simulation(Vast):
        active = None

        def create(self, name, payload):
            self.active = name
            return "1"

        def audit_inventory(self):
            return [dict(name=self.active, id="1")] if self.active else []

        def find(self, name, *, expected=None):
            return ("1", True, None) if name == self.active else None

        def _delete(self, name, handle):
            self.active = None

    api = Simulation(None, ["offline"])
    name = "v1-" + uuid.uuid4().hex
    expires = int(time.time()) + 120
    request = public_probe()
    db = sqlite3.connect(args.drill)
    try:
        begin(db, name, request, fingerprint([name, request, expires]), expires, api.create)
        recover(db, api, sleep=lambda _: None)
    finally:
        db.close()
    print(json.dumps(dict(simulated=True, probe=request, status="closed")))


if __name__ == "__main__":
    main()
