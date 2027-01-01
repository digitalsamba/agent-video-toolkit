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
    require(clock() < expires, "Canary expired after reservation")
    handle = create(name, public_probe())
    receipt(db, name, handle)
    return handle


def receipt(db, name, handle):
    require(isinstance(handle, str) and handle.isdecimal() and int(handle) > 0, "Invalid receipt")
    with db:
        result = db.execute("UPDATE v1 SET handle=?,state='created' WHERE name=? AND state='pending'", (handle, name))
        require(result.rowcount == 1, "Duplicate or unknown receipt")


def recover(db, api, *, sleep=time.sleep):
    """Use complete inventory and immutable receipt. Absence alone never releases an intent."""
    name, handle, state = db.execute("SELECT name,handle,state FROM v1 WHERE slot=1").fetchone()
    if state == "closed":
        return
    require(handle, "Unconfirmed creation. Obtain the exact receipt before cleanup")
    inventory = api.audit_inventory()
    matches = [r for r in inventory if r["name"] == name or r["id"] == handle]
    require(matches == [dict(name=name, id=handle)] or (state == "deleting" and not matches),
            "Ambiguous or missing canary")
    with db:
        db.execute("UPDATE v1 SET state='deleting' WHERE slot=1")
    api.destroy(name, handle, sleep=sleep, acknowledged=state == "deleting" and not matches)
    require(not any(r["name"] == name or r["id"] == handle for r in api.audit_inventory()),
            "Verify deletion before closing")
    with db:
        db.execute("UPDATE v1 SET state='closed' WHERE slot=1")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drill", type=Path, help="new local SQLite journal for one simulated launch")
    args = parser.parse_args()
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
