"""Public Blender marketplace trials. No account credentials on workers."""

import hashlib
import json
import re
import sqlite3
import sys
import time
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import requests
from blender_preflight import CatalogError, _count, _salad, _vast, credentials
from blender_provider import _positive


@dataclass(frozen=True)
class Quote:
    offer: dict
    address: str = field(repr=False)


def _offer(provider, now, rate, capacity, cpu, ram, vram, source, **terms):
    return dict(
        provider=provider,
        gpu="4090",
        backend="CUDA",
        region="ANY",
        gpu_usd_h=rate,
        extra_usd_h=0,
        currency="USD",
        source=source,
        retrieved=now.isoformat().replace("+00:00", "Z"),
        expires=(now + timedelta(seconds=120)).isoformat().replace("+00:00", "Z"),
        capacity=capacity,
        cpu_cores=cpu,
        ram_gib=ram,
        vram_gib=vram,
        **terms,
    )


class Transient(CatalogError):
    """Retry reads and teardown only. Never repeat a create."""


class CreateRejected(CatalogError):
    """The service explicitly rejected the group request before allocation."""


class Marketplace:
    def __init__(self, session, args):
        self.session = session
        self.args = args

    def _call(self, method, path, *, body=None, params=None, missing=False, listing=False):
        try:
            response = self.session.request(
                method,
                self.base + path,
                headers=self.headers,
                json=body,
                params=params,
                timeout=(4, 30 if method in ("PUT", "POST") else 10),
                allow_redirects=False,
            )
            if response.status_code in (408, 429) or response.status_code >= 500:
                raise Transient("Marketplace temporarily unavailable")
            if listing and (response.status_code != 200 or response.links.get("next")):
                raise CatalogError("Incomplete inventory response")
            if missing and response.status_code == 404:
                return None
            if (self.provider == "salad" and method == "POST" and path == ""
                    and response.status_code in (400, 401, 403, 404, 422)):
                raise CreateRejected(f"Salad rejected group creation with HTTP {response.status_code}")
            if response.status_code not in (200, 201, 202, 204):
                raise CatalogError(f"Marketplace {method} returned HTTP {response.status_code}")
            # Salad accepts stop asynchronously. The caller must still check the group.
            if (self.provider == "salad" and method == "POST" and path.endswith("/stop")
                    and response.status_code == 202 and not response.content):
                return {}
            if method == "DELETE":
                return {}
            data = response.json()
            if isinstance(data, dict):
                return data
        except requests.RequestException:
            raise Transient("Marketplace transport failed") from None
        except ValueError:
            pass
        raise CatalogError("Marketplace request failed or returned invalid data")

    def destroy(self, name, handle, *, sleep=time.sleep, acknowledged=False, on_delete=None):
        """Never delete by fuzzy label or after an ownership mismatch."""
        absent = 0
        deleted = acknowledged
        visible = 0
        failures = 0
        for _ in range(15):
            try:
                current = self.find(name, expected=handle)
                if current and current[0] != handle:
                    raise CatalogError("Worker identity changed")
                # Allow lag after an earlier acknowledgement. Retry only the exact
                # receipt after three consecutive sightings, once per recovery.
                visible = visible + 1 if current else 0
                retry_delete = acknowledged and visible >= 3
                if retry_delete or (not deleted and (current or self.provider == "vast")):
                    # Vast deletes by immutable receipt ID even on a lagging list.
                    # A Salad name is reusable and must first resolve to our receipt.
                    self._delete(name, handle)
                    acknowledged = False
                    if on_delete is not None:
                        on_delete()
                    deleted = True
                elif not current and deleted:
                    absent += 1
                    if absent >= 5:
                        return
                else:
                    absent = 0
            except Transient:
                visible = absent = 0
                failures += 1
                if failures >= 4:
                    raise
                sleep(max(20 if self.provider == "vast" else 0, 5 * 2**failures))
                continue
            sleep(10 if self.provider == "vast" else 3)
        raise CatalogError("Worker removal unconfirmed")


class Salad(Marketplace):
    provider = "salad"

    def __init__(self, session, args):
        super().__init__(session, args)
        key, org, project = args
        self.headers = {"Salad-Api-Key": key}
        self.base = f"https://api.salad.com/api/public/organizations/{org}/projects/{project}/containers"

    def audit_inventory(self):
        data = self._call("GET", "", listing=True)
        if set(data) != {"items"} or not isinstance(data["items"], list):
            raise CatalogError("Incomplete Salad inventory")
        return [{"id": item["id"], "name": item["name"]} for item in data["items"]]

    def quotes(self, now):
        gpu, tiers, quotas = _salad(self.session, *self.args, details=True)
        free = max(
            0,
            _count(quotas["container_replicas_quota"]) - _count(quotas["container_replicas_used"]),
        )
        tier = tiers["medium"]
        return [
            Quote(
                _offer(
                    "salad",
                    now,
                    tier["usd_h"],
                    min(tier["available"], free),
                    2,
                    16,
                    24,
                    "SaladCloud GPU classes medium",
                    reported_stock=tier["available"],
                ),
                gpu,
            )
        ]

    def _create(self, quote, name, image, command, env):
        resources = {"cpu": 2, "memory": 16384, "gpu_classes": [quote.address]}
        container = {
            "image": image,
            "command": command,
            "environment_variables": env,
            "resources": resources,
            "priority": "medium",
        }
        result = self._call(
            "POST",
            "",
            body={
                "name": name,
                "autostart_policy": True,
                "restart_policy": "never",
                "replicas": 1,
                "container": container,
            },
        )
        return result.get("id")

    def find(self, name, *, expected=None):
        data = self._call("GET", "/" + name, missing=True)
        if data is None:
            return None
        if data.get("name") != name or not data.get("id"):
            raise CatalogError("Invalid group identity")
        state = data["current_state"]
        ready = state["status"] == "running" and state["instance_status_counts"]["running_count"] == 1
        return data["id"], ready, None

    def _delete(self, name, handle):
        # Do not let a failed stop prevent the delete, but recheck name and ID.
        try:
            self._call("POST", "/" + name + "/stop", missing=True)
        except CatalogError:
            pass
        current = self.find(name)
        if current and current[0] == handle:
            self._call("DELETE", "/" + name, missing=True)
        elif current:
            raise CatalogError("Group identity changed")
        else:
            raise Transient("Group not visible after stop")


class Vast(Marketplace):
    provider = "vast"
    base = "https://console.vast.ai/api"

    def __init__(self, session, args):
        super().__init__(session, args)
        self.headers = {"Authorization": "Bearer " + args[0]}

    def audit_inventory(self):
        return [dict(id=str(row["id"]), name=row["label"]) for row in self._inventory(["id", "label"])]

    def _inventory(self, columns):
        try:
            return self._pages(columns)
        except (KeyError, TypeError, ValueError):
            raise CatalogError("Malformed Vast inventory") from None

    def _pages(self, columns):
        params = {"select_cols": json.dumps(columns)}
        ids = set()
        result = []
        total = None
        seen = set()
        for _ in range(50):
            data = self._call("GET", "/v1/instances/", params=params, listing=True)
            page = data["instances"]
            if total is None:
                total = _count(data["total_instances"])
            if (
                data["success"] is not True or not isinstance(page, list)
                or _count(data["total_instances"]) != total
                or _count(data["instances_found"]) != len(page)
                or len(result) + len(page) > total
            ):
                raise Transient("Inconsistent Vast inventory")
            for row in page:
                handle = _count(row["id"])
                if not handle or handle in ids or not (row["label"] is None or isinstance(row["label"], str)):
                    raise CatalogError("Invalid or duplicate Vast instance")
                ids.add(handle)
                result.append(row)
            token = data["next_token"]
            if token is None:
                if len(result) != total:
                    raise Transient("Truncated Vast inventory")
                return result
            if not isinstance(token, str) or not token or token in seen or not page:
                raise CatalogError("Invalid Vast cursor")
            seen.add(token)
            params = {**params, "after_token": token}
        raise CatalogError("Incomplete Vast inventory")

    def review_absence(self, journal, name, *, reviewed_receipts, prior_receipt_files=()):
        """One-off operator review on the original account. Never release funds.

        Supply independently reviewed instance IDs for the whole UTC day.
        Only an idle account with a positively matched ledger qualifies.
        """
        from pathlib import Path

        from blender_session import lock

        path = journal.db.execute("PRAGMA database_list").fetchone()[2]
        if not path:
            raise ValueError("A durable worker journal is required")
        with lock(Path(path + ".market.lock")):
            self._review_locked(journal, name, reviewed_receipts, prior_receipt_files)

    def _review_locked(self, journal, name, reviewed_receipts, prior_receipt_files):
        row = journal.db.execute("SELECT * FROM workers WHERE id=?", (name,)).fetchone()
        now = journal.clock()
        if (
            not row or row["provider"] != "vast" or row["state"] != "CLEANUP_REQUIRED"
            or row["handle"] is not None or row["billed"] is not None or not row["reserved"]
            or now < row["deadline"] + 3 * 3600 or now // 86400 != row["started"] // 86400
            or not isinstance(reviewed_receipts, (set, frozenset)) or not reviewed_receipts
            or not all(isinstance(h, str) and re.fullmatch("[1-9][0-9]*", h) for h in reviewed_receipts)
        ):
            raise ValueError("Check expired Vast submission and same-day operator evidence")
        expected = {"instance-" + h for h in reviewed_receipts}
        known = {w[0] for w in journal.db.execute(
            "SELECT handle FROM workers WHERE provider='vast' AND handle IS NOT NULL AND started>=?",
            (int(now // 86400) * 86400,),
        )}
        # Earlier trial stages keep individual creation receipts outside this ledger.
        for path in prior_receipt_files:
            if not int(now // 86400) * 86400 <= path.stat().st_mtime < row["started"]:
                raise ValueError("Check prior receipt date")
            known.add(path.read_text().strip())
        if known != reviewed_receipts:
            raise ValueError("Missing previous Vast receipts")

        def empty_account():
            if self.audit_inventory():
                raise CatalogError("Require complete empty Vast inventory")

        empty_account()
        day = int(now // 86400) * 86400
        charges = self._call("GET", "/v0/charges/", params={
            "select_filters": json.dumps({"day": {"gte": day, "lte": day + 86399},
                                          "type": {"in": ["instance"]}}),
            "limit": 500,
        })
        rows = charges.get("results")
        if (
            charges.get("next_token") or not isinstance(rows, list) or len(rows) >= 500
            or len(rows) != len(expected) or {r.get("source") for r in rows} != expected
            or any((r.get("metadata") or {}).get("label") == name for r in rows)
        ):
            raise CatalogError("Require complete matching Vast charges")
        empty_account()
        with journal.transaction() as db:
            if (
                dict(db.execute("SELECT * FROM workers WHERE id=?", (name,)).fetchone()) != dict(row)
                or not db.execute("SELECT 1 FROM market_submissions WHERE worker=?", (name,)).fetchone()
                or db.execute("SELECT 1 FROM attempts WHERE job=?", (row["job"],)).fetchone()
                or db.execute("SELECT 1 FROM workers WHERE id!=? AND state!='CLOSED'", (name,)).fetchone()
                or not now <= journal.clock() < min(day + 86400, now + 60)
            ):
                raise ValueError("Stale or ambiguous Vast submission")
            db.execute("UPDATE workers SET state='CLOSED',seen=?,ended=? WHERE id=?",
                       (now, now, name))
            journal.event(row["job"], "VAST_ABSENCE_REVIEWED_HOLD_RETAINED")

    def quotes(self, now):
        return self.quotes_from_rows(now, _vast(self.session, *self.args, details=True))

    @staticmethod
    def quotes_from_rows(now, rows):
        result = []
        for row in rows:
            try:
                if not (
                    row["gpu_name"] == "RTX 4090"
                    and row["num_gpus"] == 1
                    and row["verification"] == "verified"
                    and row["gpu_frac"] == 1
                    and row["reliability"] >= 0.99
                    and row["gpu_max_power"] >= 400
                    and row["cuda_max_good"] >= 12.8
                    and row["gpu_ram"] >= 23000
                    and row["cpu_cores_effective"] >= 2
                    and row["cpu_ram"] >= 17000
                    and row["disk_space"] >= 30
                    and row["disk_bw"] > 300
                    and 0 <= row["storage_cost"] <= 1
                    and row["inet_down"] >= 300
                    and row["inet_up"] >= 100
                    and 0 <= row["inet_down_cost"] <= 0.02
                    and 0 <= row["inet_up_cost"] <= 0.02
                    and _positive(row["dph_total"])
                    and _count(row["id"])
                    and row["duration"] >= 1200
                ):
                    continue
                offer = _offer(
                    "vast",
                    now,
                    row["dph_total"],
                    1,
                    row["cpu_cores_effective"],
                    row["cpu_ram"] / 1024,
                    row["gpu_ram"] / 1024,
                    "Vast.ai on-demand 30 GB",
                    reliability=row["reliability"],
                    power_w=row["gpu_max_power"],
                    down_usd_gb=row["inet_down_cost"],
                    up_usd_gb=row["inet_up_cost"],
                    available_s=int(row["duration"]),
                )
                result.append(Quote(offer, str(row["id"])))
            except (TypeError, KeyError, ValueError, OverflowError):
                continue
        return result

    def check_start(self):
        raise ValueError("Vast starts are on hold pending supervised qualification")

    def before_submission(self):
        self.check_start()

    def _create(self, quote, name, image, command, env):
        self.check_start()
        flags = " ".join("-e " + k + "=" + v for k, v in env.items())
        data = self._call(
            "PUT",
            f"/v0/asks/{int(quote.address)}/",
            body={
                "image": image,
                "disk": 30,
                "label": name,
                "runtype": "args",
                "args": command,
                "env": flags,
                "cancel_unavail": True,
                "target_state": "running",
            },
        )
        if _count(data.get("new_contract")):
            return str(data["new_contract"])

    def find(self, name, *, expected=None):
        matches = []
        for item in self._inventory(["id", "label", "actual_status", "dph_total"]):
            if expected is not None and str(item["id"]) == expected and item["label"] != name:
                raise CatalogError("Worker identity changed")
            if item["label"] == name:
                matches.append(item)
        if not matches:
            return None
        if len(matches) != 1 or not _count(matches[0]["id"]):
            raise CatalogError("Ambiguous Vast instance")
        row = matches[0]
        return (
            str(row["id"]),
            row.get("actual_status") == "running",
            row.get("dph_total"),
        )

    def _delete(self, name, handle):
        self._call("DELETE", f"/v0/instances/{int(handle)}/", missing=True)


@contextmanager
def connect(provider):
    args, missing = credentials(provider)
    if missing:
        raise CatalogError("Provider not configured")
    with requests.Session() as session:
        session.trust_env = False
        yield {"vast": Vast, "salad": Salad}[provider](session, args)


def _market_event(journal, name, actor, phase, outcome):
    # Diagnostics must never delay recovery with a second exception on legacy snapshots.
    try:
        journal.db.execute(
            "INSERT INTO market_events(worker,at,actor,phase,outcome) VALUES(?,?,?,?,?)",
            (name, journal.clock(), actor, phase, outcome),
        )
    except sqlite3.Error:
        _warn_cleanup("Could not save worker diagnostics. Inspect the controller journal.")


def _warn_cleanup(message):
    try:
        print(message, file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass


class _CheckpointTimeout(ValueError):
    """Preserve the timeout category without exposing the transport exception."""


def _failure(error):
    if isinstance(error, _CheckpointTimeout):
        return "timeout"
    for kind, label in ((Transient, "transient"), (CatalogError, "provider"), (TimeoutError, "timeout"),
                        (KeyboardInterrupt, "interrupted"), (ValueError, "validation"), (OSError, "io")):
        if isinstance(error, kind):
            return label
    return "error"


_CLEANUP_WAIT_SECONDS = 90


@contextmanager
def _cleanup_owner(journal, name, actor):
    from pathlib import Path
    from blender_session import LockBusy, lock

    path = journal.db.execute("PRAGMA database_list").fetchone()[2]
    if not path or journal.db.in_transaction or not re.fullmatch("studio-[a-f0-9]{16}", name):
        raise ValueError("Expected durable idle journal and worker name")
    # Never steal a suspended owner's lock. It may resume inside a provider request.
    deadline = time.monotonic() + _CLEANUP_WAIT_SECONDS
    waiting = False
    with ExitStack() as stack:
        while True:
            try:
                stack.enter_context(lock(Path(path + "." + name + ".cleanup.lock")))
                break
            except LockBusy:
                if not waiting:
                    _market_event(journal, name, actor, "cleanup", "waiting")
                    waiting = True
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    _market_event(journal, name, actor, "cleanup", "lock_timeout")
                    _warn_cleanup("Worker cleanup busy. Check provider inventory and the local owner.")
                    raise TimeoutError("Worker cleanup still owned") from None
                time.sleep(min(0.25, remaining))
        yield


def reconcile(api, budget, name, *, sleep=time.sleep, require_receipt=False, watchdog=False):
    """Serialize local cleanup per worker. Never hold a SQLite transaction while waiting."""
    journal = budget.journal
    actor = "watchdog" if watchdog else "recovery" if require_receipt else "controller"
    with _cleanup_owner(journal, name, actor):
        row = journal.db.execute("SELECT * FROM workers WHERE id=?", (name,)).fetchone()
        if not row or row["provider"] != api.provider:
            raise ValueError("Unknown worker")
        if row["state"] == "CLOSED":
            return
        _market_event(journal, name, actor, "cleanup", "started")
        try:
            _reconcile_owned(api, budget, row, sleep, require_receipt)
        except BaseException as error:
            _market_event(journal, name, actor, "cleanup", _failure(error))
            raise
        _market_event(journal, name, actor, "cleanup", "closed")


def _reconcile_owned(api, budget, row, sleep, require_receipt):
    name = row["id"]
    budget.record(name, "CLEANUP_REQUIRED")
    if require_receipt:
        if not row["handle"]:
            raise CatalogError("Recovery snapshot lacks a receipt")
        current = api.find(name, expected=row["handle"])
        if not current or current[0] != row["handle"]:
            raise CatalogError("Recovery identity changed or unavailable")
    if not row["handle"]:
        # Only an intent armed after a successful absence check may recover by name.
        if not budget.journal.db.execute(
            "SELECT 1 FROM market_submissions WHERE worker=?", (name,)
        ).fetchone():
            raise CatalogError("Unconfirmed create without submission marker")
        if row["provider"] == "vast":
            # A user-supplied label alone cannot authorise adoption or destruction.
            raise CatalogError("Unconfirmed Vast create. Inspect the account before recovery")
        for _ in range(15):
            try:
                current = api.find(name)
                if current:
                    handle = current[0]
                    if not isinstance(handle, str) or not re.fullmatch("[a-zA-Z0-9-]{1,128}", handle):
                        raise CatalogError("Invalid recovered receipt")
                    budget.record(name, "CLEANUP_REQUIRED", handle=handle)
                    break
            except Transient:
                sleep(15)
                continue
            sleep(6 if api.provider == "vast" else 3)
        else:
            raise CatalogError("Unconfirmed create. Reconcile exact identity before retrying")
    else:
        handle = row["handle"]

    journal = budget.journal
    receipt = journal.db.execute("SELECT handle FROM market_deletions WHERE worker=?", (name,)).fetchone()
    if receipt and receipt["handle"] != handle:
        raise CatalogError("Deletion receipt changed")

    def mark_deleted():
        with journal.transaction() as db:
            db.execute("INSERT OR IGNORE INTO market_deletions(worker,handle) VALUES(?,?)", (name, handle))

    api.destroy(name, handle, sleep=sleep, acknowledged=bool(receipt), on_delete=mark_deleted)
    budget.record(name, "CLOSED")


class _WavePreflight:
    """One local Blender inspection per supervised group. Never cache across runs."""

    def __init__(self, job, root, folder):
        from blender_batch import preflight

        preflight(job, root, folder)
        self.job = job
        self.root = root.resolve(strict=True)

    def verify(self, job, root):
        from blender_storage import verify_tree

        if job != self.job or root.resolve(strict=True) != self.root:
            raise ValueError("Worker differs from inspected job")
        verify_tree(root, job.to_dict()["inputs"]["files"])


def _checkpoint(callback, row, handle=None):
    """Trusted, account-bound transport must enforce its own ten second timeout."""
    record = dict(format="marketplace-v1", worker=row["id"], provider=row["provider"],
                  binding=hashlib.sha256(json.dumps([row["id"], row["job"]]).encode()).hexdigest(),
                  deadline_us=int(row["deadline"] * 1_000_000), held_micro_usd=row["reserved"])
    if handle is not None:
        record["receipt"] = handle
    payload = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    started = time.monotonic()
    try:
        reply = callback("intent" if handle is None else "receipt", payload)
    except TimeoutError:
        raise _CheckpointTimeout("Recovery acknowledgement unavailable") from None
    except Exception:
        raise ValueError("Recovery acknowledgement unavailable") from None
    if time.monotonic() - started >= 10:
        raise _CheckpointTimeout("Invalid recovery acknowledgement")
    if type(reply) is not str or reply != hashlib.sha256(payload).hexdigest():
        raise ValueError("Invalid recovery acknowledgement")


def _check_reservation(db, row, handle=None):
    current = db.db.execute("SELECT * FROM workers WHERE id=?", (row["id"],)).fetchone()
    if (
        not current
        or any(current[k] != row[k] for k in ("job", "provider", "deadline", "reserved"))
        or current["state"] != ("INTENT" if handle is None else "PROVISIONING")
        or current["handle"] != handle
        or db.row(row["job"])["state"] not in ("QUEUED", "RENDERING")
    ):
        raise ValueError("Reservation changed during recovery acknowledgement")


@contextmanager
def allocation(
    api, budget, approval, job, quote, terms, launch, *, sleep=time.sleep, provisioned=None, stop=None,
    alternates=(), wave=None, require_work=False, checkpoint=None, cancel_check=None,
):
    """Controller only. launch supplies a trusted, scoped worker bootstrap after reservation."""
    from blender_batch import preflight
    from blender_watchdog import guard

    if isinstance(api, Vast):
        api.check_start()
    if checkpoint is not None and (not callable(checkpoint) or wave is not None):
        raise ValueError("Expected a single worker recovery callback")
    doc = job.to_dict()
    key = doc["id"]
    db = budget.journal
    if (
        api.provider != approval.provider
        or quote.offer["provider"] != api.provider
        or doc["execution"]["sensitivity"] != "public"
        or db.load(key) != job
    ):
        raise ValueError("Unapproved marketplace job")
    def check_peer():
        if cancel_check is not None:
            cancel_check()
        if stop is not None and stop.is_set():
            raise InterruptedError("Paired startup stopped")

    check_peer()
    if wave is None:
        preflight(job, launch.root, launch.folder)
    else:
        wave.verify(job, launch.root)
    check_peer()
    # Bind the actual reserved offer to a fresh authenticated lookup.
    now = datetime.fromtimestamp(db.clock(), timezone.utc)
    current = {q.address: q for q in api.quotes(now)}
    used = set()
    if alternates:
        if api.provider != "vast":
            raise ValueError("Alternate listings require Vast")
        used = {r[0] for r in db.db.execute(
            "SELECT address FROM worker_offers JOIN workers ON worker=id WHERE job=?", (key,)
        )}
    fields = ("provider", "gpu_usd_h", "down_usd_gb", "up_usd_gb", "backend", "gpu", "region")
    # Only switch before reserving. Never repeat a submitted create.
    for candidate in (quote, *alternates):
        fresh = current.get(candidate.address)
        if fresh and candidate.address not in used and all(
            fresh.offer.get(k) == candidate.offer.get(k) for k in fields
        ):
            break
    else:
        raise ValueError("Offer disappeared or changed")
    if fresh.offer.get("available_s", float("inf")) < doc["execution"]["max_seconds"]:
        raise ValueError("Host duration too short")
    offer = {**terms, **fresh.offer}
    if "worker_usd" in terms or "output_usd" in terms:
        raise ValueError("Supply a single bounded ancillary total for this worker")
    image = launch.image
    if (
        not image.endswith("@sha256:" + doc["inputs"]["image_sha256"])
        or doc["inputs"]["image_sha256"] == "0" * 64
    ):
        raise ValueError("Unpinned worker")
    check_peer()
    name = budget.reserve(key, offer, approval, address=fresh.address, require_work=require_work)
    if name is None:
        yield None
        return
    submitted = False
    try:
        if api.find(name) is not None:
            raise CatalogError("Worker name occupied")
        row = db.db.execute("SELECT * FROM workers WHERE id=?", (name,)).fetchone()
        with launch.prepare(job, row) as worker:
            if budget.due(row, db.clock()) or db.clock() >= now.timestamp() + 120:
                raise TimeoutError("Worker preparation expired")
            with guard(db, name) as child:
                try:
                    if checkpoint is not None:
                        _checkpoint(checkpoint, row)
                    if isinstance(api, Vast):
                        api.before_submission()
                    with db.transaction() as conn:
                        check_peer()
                        if checkpoint is not None:
                            _check_reservation(db, row)
                        if (
                            child.poll() is not None
                            or budget.due(row, db.clock())
                            or db.clock() >= now.timestamp() + 120
                            or db.clock() >= worker.end
                        ):
                            raise RuntimeError("Worker guard expired")
                        conn.execute("INSERT INTO market_submissions(worker) VALUES(?)", (name,))
                    phase = "create"
                    submitted = True
                    try:
                        handle = api._create(fresh, name, image, worker.command, worker.env)
                    except CatalogError as error:
                        # Keep a safe classification even if teardown raises a second error.
                        db.event(key, "CREATE_TRANSIENT" if isinstance(error, Transient) else "CREATE_ERROR")
                        raise
                    if not isinstance(handle, str) or not re.fullmatch("[a-zA-Z0-9-]{1,128}", handle):
                        raise CatalogError("Invalid creation receipt")
                    phase = "receipt"
                    budget.record(name, "PROVISIONING", handle=handle)
                    if checkpoint is not None:
                        _checkpoint(checkpoint, row, handle)
                        _check_reservation(db, row, handle)
                    phase = "startup"
                    if provisioned is not None:
                        provisioned.set()
                    while db.clock() < worker.end and not budget.due(row, db.clock()):
                        check_peer()
                        if child.poll() is not None:
                            raise RuntimeError("Cleanup watchdog exited")
                        try:
                            current = api.find(name)
                        except Transient:
                            sleep(15)
                            continue
                        if current:
                            if current[0] != handle:
                                raise CatalogError("Worker identity changed")
                            rate = current[2]
                            if (
                                api.provider == "vast"
                                and (current[1] or rate is not None)
                                and (not _positive(rate) or rate > offer["gpu_usd_h"])
                            ):
                                raise CatalogError("Allocated rate changed")
                            if current[1]:
                                budget.record(name, "READY")
                                if stop is None:
                                    budget.record(name, "BUSY")
                                worker.watchdog = child
                                phase = "render"
                                yield worker
                                return
                        sleep(14 if api.provider == "vast" else 6)
                    raise TimeoutError("Worker provisioning expired")
                except BaseException as error:
                    if stop is not None:
                        stop.set()
                    if submitted:
                        _market_event(db, name, "controller", phase, _failure(error))
                    raise
                finally:
                    if submitted:
                        reconcile(api, budget, name, sleep=sleep)
    finally:
        if not submitted:
            budget._release_unallocated(name, "NOT_SUBMITTED")


def run_worker(api, budget, approval, job, quote, terms, channel, *, sleep=time.sleep, checkpoint=None):
    """Run one bounded public worker. Replan for another start, never silently rent a replacement."""
    from pathlib import Path

    from blender_session import lock

    path = budget.journal.db.execute("PRAGMA database_list").fetchone()[2]
    if not path:
        raise ValueError("A durable worker journal is required")
    with lock(Path(path + ".market.lock")):
        return _run_one(api, budget, approval, job, quote, terms, channel, sleep, checkpoint)


def _run_one(api, budget, approval, job, quote, terms, channel, sleep, checkpoint):
    db = budget.journal
    key = job.to_dict()["id"]
    if channel.db is not db or channel.job != job:
        raise ValueError("Mismatched worker journal")
    if db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
        raise ValueError("Reconcile open workers before starting a rental")
    channel.recover(dispatch=True)
    channel.queue.outputs.inspect(db)
    db.refresh(key)
    if db.row(key)["state"] == "FINALISING":
        db.complete(key)
    if (
        db.row(key)["state"] not in ("QUEUED", "RENDERING")
        or not db.db.execute(
            "SELECT 1 FROM frames WHERE job=? AND state IN ('PENDING','RETRY_PENDING')",
            (key,),
        ).fetchone()
    ):
        return db.status(key)
    try:
        with allocation(api, budget, approval, job, quote, terms, channel, sleep=sleep, checkpoint=checkpoint) as worker:
            _render_batches(worker, budget, key, sleep)
    finally:
        # The last transfer may exhaust retries while unwinding the worker.
        db.refresh(key)
    if db.row(key)["state"] == "FINALISING" and not channel.queue.outputs.inspect(db):
        db.complete(key)
    return db.status(key)


def _render_batches(worker, budget, key, sleep, *, first=None, drain_seconds=0):
    from blender_state import StaleLease

    db = budget.journal
    paired = first is not None
    cutoff = worker.end - drain_seconds
    while first is not None or db.clock() < cutoff:
        batch = first if first is not None else db.claim(key, worker.name, finalise=not paired)
        first = None
        if not batch:
            break
        try:
            while batch:
                if db.clock() >= cutoff:
                    return  # The finally block releases all unstarted leases.
                if worker.watchdog.poll() is not None:
                    raise RuntimeError("Cleanup watchdog exited")
                lease = batch.pop(0)
                try:
                    result = worker.render(lease, batch, sleep=sleep)
                    if db.row(key)["state"] == "CANCELLED":
                        return db.status(key)
                    if result != "accepted":
                        raise RuntimeError("Invalid worker output")
                    budget.record(worker.name, "BUSY")
                except (Exception, KeyboardInterrupt) as exc:
                    if isinstance(exc, ValueError) and db.row(key)["state"] == "CANCELLED":
                        return db.status(key)
                    try:
                        db.finish(lease, error="TRANSFER")
                    except StaleLease:
                        pass
                    raise
        finally:
            db.release(batch)
