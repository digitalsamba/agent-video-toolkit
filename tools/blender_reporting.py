"""Read-only cost and recovery views of a controller journal."""

from blender_budget import Budget, exposure


def enrich(db, key, status, rows):
    now = db.clock()
    budget = Budget(db)
    prices = {}
    if db.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='worker_prices'").fetchone():
        prices = {p["worker"]: dict(p) for p in db.db.execute(
            "SELECT p.* FROM worker_prices p JOIN workers w ON p.worker=w.id WHERE w.job=?", (key,)
        )}
    failed = list(db.db.execute(
        """SELECT owner,started,ended FROM attempts
           WHERE job=? AND outcome IS NOT NULL AND outcome!='COMPLETED' ORDER BY started""", (key,)
    ))
    failures = {}
    previous_end = {}
    for attempt in failed:
        owner = attempt["owner"]
        # Do not charge the same interval twice for overlapping leases.
        start = max(attempt["started"], previous_end.get(owner, attempt["started"]))
        failures[owner] = failures.get(owner, 0) + max(0, attempt["ended"] - start)
        previous_end[owner] = max(start, attempt["ended"])
    estimates, settled, wasted = [], [], []
    for row, view in zip(rows, status["workers"], strict=True):
        price = prices.get(row["id"], {})
        rate = price.get("hourly")
        seconds = max(0, (row["ended"] or now) - row["started"])
        closed = row["state"] == "CLOSED"
        cleanup = not closed and (row["state"] == "CLEANUP_REQUIRED" or budget.due(row, now))
        released = closed and row["reserved"] == 0 and row["billed"] == 0
        if released:
            rate = 0
        if closed and not released and not row["handle"]:
            # Operator review time is not a rental duration.
            rate = None
        if rate is not None:
            estimates.append(seconds * rate / 3600)
            lost = failures.pop(row["id"], 0)
            # Concurrent leases in one batch can overlap.
            wasted.append(min(seconds, lost) * rate / 3600)
        if released or (price.get("settled") is not None and price["settled"] == row["billed"]):
            settled.append(row["billed"] / 1e6)
        view.update(
            cleanup_required=cleanup, age_s=max(0, now - row["seen"]), hourly_usd=rate,
            quoted_at=price.get("retrieved"), elapsed_s=seconds,
            posted_usd=None if row["billed"] is None else row["billed"] / 1e6,
        )

    def total(values):
        return round(sum(values), 8) if rows and len(values) == len(rows) else None

    actual = total(settled)
    status.update(
        active_workers=sum(w["state"] != "CLOSED" for w in rows),
        cleanup_required=sum(w["cleanup_required"] for w in status["workers"]),
        committed_usd=sum(map(exposure, rows)) / 1e6,
        estimated_compute_usd=total(estimates),
        failed_attempts=len(failed),
        estimated_failed_lease_usd=None if failures else total(wasted),
        settled_usd=actual,
        settled_per_frame_usd=actual / status["valid"] if actual is not None and status["valid"] else None,
    )
    if status["state"] in ("CANCELLED", "FAILED"):
        status["eta_s"] = None


def display(data):
    if isinstance(data, list):
        return "\n".join(f"{e['seq']} {e['at']} {e['kind']} {e['number'] or ''}".rstrip() for e in data)

    def number(field):
        value = data[field]
        return "unknown" if value is None else f"{value:.6f}"

    lines = [
        f"{data['id']}  {data['state']}  {data['valid']}/{data['frames']} frames",
        f"ETA seconds {number('eta_s')}  retries {data['retries']}  failed attempts {data['failed_attempts']}",
        f"Workers open {data['active_workers']}  cleanup required {data['cleanup_required']}",
        f"USD committed {number('committed_usd')}  job limit {number('budget_usd')}",
        f"USD compute estimate {number('estimated_compute_usd')}  failed leases {number('estimated_failed_lease_usd')}",
        f"USD posted {number('posted_usd')}  settled {number('settled_usd')}  per frame {number('settled_per_frame_usd')}",
    ]
    for worker in data["workers"]:
        lines.append(f"{worker['provider']} {worker['gpu']} {worker['state']}  last update {worker['age_s']:.0f}s ago")
    return "\n".join(lines)
