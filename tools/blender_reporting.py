"""Read-only cost and recovery views of a controller journal."""

import math

from blender_budget import Budget, exposure


def _lease_times(db, key, windows, now):
    # Batches share one GPU. Count the union of each type of interval per worker.
    previous = {}
    durations = {}
    failed_count = 0
    unknown_owner = expired = False
    for attempt in db.db.execute(
        "SELECT owner,started,ended,expires,outcome FROM attempts WHERE job=? ORDER BY started", (key,)
    ):
        owner = attempt["owner"]
        failed = attempt["outcome"] not in (None, "COMPLETED")
        failed_count += int(failed)
        if owner not in windows:
            unknown_owner = True
            continue
        start, end = windows[owner]
        end = min(end, attempt["expires"])
        if attempt["ended"] is None and attempt["expires"] <= now:
            expired = True
        if attempt["ended"] is not None:
            end = min(end, attempt["ended"])
        for kind in ("leased", "failed" if failed else "live_or_completed"):
            slot = (owner, kind)
            left = max(previous.get(slot, start), attempt["started"])
            durations[slot] = durations.get(slot, 0) + max(0, end - left)
            previous[slot] = max(left, end)
    return durations, failed_count, unknown_owner, expired


def _serial_timing(db, key, status, rows):
    """Measure controller wall time, including transfers. Overlapping leases have no serial sample."""
    if status["state"] != "COMPLETED" or len(rows) != 1 or rows[0]["state"] != "CLOSED":
        return None
    worker = rows[0]
    if worker["ended"] is None or worker["provider"] not in ("vast", "salad"):
        return None
    attempts = list(db.db.execute(
        "SELECT owner,started,ended,outcome FROM attempts WHERE job=? ORDER BY started", (key,)
    ))
    if not attempts or len(attempts) != status["frames"]:
        return None
    previous = worker["started"]
    durations = []
    for owner, start, end, outcome in attempts:
        if (owner != worker["id"] or outcome != "COMPLETED" or end is None
                or not previous <= start < end <= worker["ended"]):
            return None
        durations.append(end - start)
        previous = end
    first = attempts[0]["started"]
    return dict(samples=len(durations), before_first_lease_s=round(first - worker["started"], 3),
                sequence_s=round(previous - first, 3), after_last_frame_s=round(worker["ended"] - previous, 3),
                mean_frame_s=round((previous - first) / len(durations), 3),
                slowest_lease_s=round(max(durations), 3), slowest_lease_rounded_up_s=math.ceil(max(durations)))


def enrich(db, key, status, rows):
    now = db.clock()
    budget = Budget(db)
    history = {}
    if db.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_events'").fetchone():
        for worker, actor, phase, outcome in db.db.execute(
            """SELECT e.worker,e.actor,e.phase,e.outcome FROM market_events e
               JOIN workers w ON w.id=e.worker WHERE w.job=? ORDER BY e.seq""", (key,)
        ):
            if (actor in ("controller", "watchdog", "recovery")
                    and phase in ("create", "receipt", "startup", "render", "cleanup")
                    and outcome in ("waiting", "lock_timeout", "started", "closed", "transient", "provider",
                                    "timeout", "interrupted", "validation", "io", "error")):
                history.setdefault(worker, []).append(dict(actor=actor, phase=phase, outcome=outcome))
    prices = {}
    if db.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='worker_prices'").fetchone():
        prices = {p["worker"]: dict(p) for p in db.db.execute(
            "SELECT p.* FROM worker_prices p JOIN workers w ON p.worker=w.id WHERE w.job=?", (key,)
        )}
    windows = {w["id"]: (w["started"], w["ended"] if w["ended"] is not None else now) for w in rows}
    durations, failed_count, unknown_owner, expired = _lease_times(db, key, windows, now)
    estimates, settled, wasted = [], [], []
    hours, gaps, failed_only = [], [], []
    active_rate = 0
    can_project = (status["state"] == "RENDERING" and status["valid"] > 0 and status["elapsed_s"] > 0
                   and status["outstanding"] > 0 and status["eta_s"] is not None
                   and not status["counts"].get("FAILED") and not expired)
    for row, view in zip(rows, status["workers"], strict=True):
        if row["id"] in history:
            view["market_events"] = history[row["id"]]
        price = prices.get(row["id"], {})
        rate = price.get("hourly")
        seconds = max(0, windows[row["id"]][1] - row["started"])
        closed = row["state"] == "CLOSED"
        cleanup = not closed and (row["state"] == "CLEANUP_REQUIRED" or budget.due(row, now))
        released = closed and row["reserved"] == 0 and row["billed"] == 0
        if released:
            rate = 0
        if closed and not released and not row["handle"]:
            # Operator review time is not a rental duration.
            rate = None
        # Whole-job throughput cannot predict a smaller replacement wave.
        if closed and (row["id"], "leased") in durations:
            can_project = False
        if not closed:
            if (cleanup or not row["handle"] or row["state"] not in ("READY", "BUSY") or rate is None
                    or now + (status["eta_s"] or 0) > row["deadline"]):
                can_project = False
            else:
                active_rate += rate
        gpu_hours = gap = loss = None
        if released or row["handle"]:
            duration = 0 if released else seconds
            gpu_hours = duration / 3600
            hours.append(gpu_hours)
            if not unknown_owner:
                leased = min(duration, durations.get((row["id"], "leased"), 0))
                gap = duration - leased
                loss = max(0, leased - durations.get((row["id"], "live_or_completed"), 0))
                gaps.append(gap)
                failed_only.append(loss)
        if rate is not None:
            estimates.append(seconds * rate / 3600)
            lost = durations.get((row["id"], "failed"), 0)
            # Concurrent leases in one batch can overlap.
            wasted.append(min(seconds, lost) * rate / 3600)
        if released or (price.get("settled") is not None and price["settled"] == row["billed"]):
            settled.append(row["billed"] / 1e6)
        view.update(
            estimated_gpu_hours=gpu_hours, unleased_s=gap, failed_only_s=loss,
            cleanup_required=cleanup, age_s=max(0, now - row["seen"]), hourly_usd=rate,
            quoted_at=price.get("retrieved"), elapsed_s=seconds,
            posted_usd=None if row["billed"] is None else row["billed"] / 1e6,
        )

    def total(values):
        return round(sum(values), 8) if rows and len(values) == len(rows) else None

    actual = total(settled)
    compute = total(estimates)
    projected = None
    if compute is not None and not unknown_owner:
        if status["state"] == "COMPLETED" and all(w["state"] == "CLOSED" for w in rows):
            projected = compute
        elif can_project and active_rate and now + status["eta_s"] <= db.cutoff(key):
            projected = round(sum(estimates) + active_rate * status["eta_s"] / 3600, 8)
    status.update(
        estimated_gpu_hours=total(hours),
        unleased_s=total(gaps),
        failed_only_s=total(failed_only),
        projected_compute_usd=projected,
        estimated_compute_per_frame_usd=(
            sum(estimates) / status["valid"] if compute is not None and status["valid"] and len(hours) == len(rows)
            and not unknown_owner else None
        ),
        active_workers=sum(w["state"] != "CLOSED" for w in rows),
        cleanup_required=sum(w["cleanup_required"] for w in status["workers"]),
        committed_usd=sum(map(exposure, rows)) / 1e6,
        estimated_compute_usd=compute,
        failed_attempts=failed_count,
        estimated_failed_lease_usd=None if unknown_owner else total(wasted),
        settled_usd=actual,
        settled_per_frame_usd=actual / status["valid"] if actual is not None and status["valid"] else None,
    )
    graphics = db.db.execute(
        """SELECT e.kind, count(DISTINCT e.number) FROM events e
           JOIN frames f ON f.job=e.job AND f.number=e.number
           WHERE e.job=? AND e.kind IN ('EEVEE_VULKAN','EEVEE_OPENGL') AND f.state='COMPLETED'
           GROUP BY e.kind ORDER BY e.kind""", (key,)
    )
    counts = {kind.removeprefix("EEVEE_"): count for kind, count in graphics}
    if counts:
        status["eevee_reported_backends"] = counts
    failure = db.db.execute(
        "SELECT kind,number FROM events WHERE job=? AND kind IN "
        "('WORKER_INPUTS','WORKER_STARTUP','WORKER_DEVICE','WORKER_RENDER','DECLARATION_TIMEOUT','OUTPUT_TIMEOUT') "
        "ORDER BY seq DESC LIMIT 1", (key,)
    ).fetchone()
    if failure:
        status["last_frame_failure"] = dict(kind=failure[0], frame=failure[1])
    timing = _serial_timing(db, key, status, rows)
    if timing:
        status["serial_timing"] = timing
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
        f"Estimated GPU hours {number('estimated_gpu_hours')}  unleased seconds {number('unleased_s')}  "
        f"failed-only seconds {number('failed_only_s')}",
        f"USD committed {number('committed_usd')}  job limit {number('budget_usd')}",
        f"USD compute estimate {number('estimated_compute_usd')}  failed leases {number('estimated_failed_lease_usd')}",
        f"USD compute per frame {number('estimated_compute_per_frame_usd')}  projected compute {number('projected_compute_usd')}",
        f"USD posted {number('posted_usd')}  settled {number('settled_usd')}  per frame {number('settled_per_frame_usd')}",
    ]
    if backends := data.get("eevee_reported_backends"):
        lines.append("EEVEE reported for completed frames " + ", ".join(f"{k} {v}" for k, v in backends.items()))
    if failure := data.get("last_frame_failure"):
        lines.append(f"Last frame failure {failure['frame']}  {failure['kind']}")
    if timing := data.get("serial_timing"):
        lines.append(f"Seconds before first lease {timing['before_first_lease_s']}  sequence {timing['sequence_s']}  "
                     f"after last frame {timing['after_last_frame_s']}")
        lines.append(f"Seconds per frame including transfers {timing['mean_frame_s']} mean  "
                     f"{timing['slowest_lease_s']} slowest lease across {timing['samples']} frames")
    for worker in data["workers"]:
        lines.append(f"{worker['provider']} {worker['gpu']} {worker['state']}  last update {worker['age_s']:.0f}s ago")
        for event in worker.get("market_events", []):
            lines.append(f"  {event['actor']} {event['phase']} {event['outcome']}")
    return "\n".join(lines)
