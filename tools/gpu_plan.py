"""Compare saved studio offers. No provider clients or execution in this module."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from blender_job import _utc
from blender_provider import _positive


# A saved quote cannot add a provider to an execution path.
ROUTES = {
    "cycles": {"local": "local", "runpod": "secure", "salad": "community"},
    "eevee": {"local": "local", "runpod": "secure"},
    "session": {"local": "local", "runpod": "secure"},
    "unreal": {"local": "local", "runpod": "secure"},
}
IDENTITY = ("provider", "class", "gpu", "driver", "image_digest", "command_version",
            "cleanup_version", "supervision", "workload")
STAGES = ("queue_s", "startup_s", "transfer_s", "frame_s", "assembly_s", "cleanup_s")
EXTRAS = ("storage_usd", "traffic_usd", "requests_usd")


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate key in GPU plan")
        return obj

    return json.loads(Path(path).read_text(), object_pairs_hook=unique)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def count(value):
    return type(value) is int and 0 < value <= 10**8


def validate(job):
    require(job["workload"] in ROUTES, "Expected cycles, eevee, session or unreal")
    require(job["provider"] in ("auto", "local", "runpod", "salad", "vast"), "Unknown provider")
    require(all(count(job[k]) for k in ("frames", "max_seconds", "deadline_s", "ram_gib", "vram_gib")),
            "Expected positive integer limits")
    require(_positive(job["budget_usd"]), "Expected a positive USD budget")
    require(isinstance(job["regions"], list) and all(isinstance(s, str) and s for s in job["regions"]),
            "List allowed regions")
    require(isinstance(job["files"], dict) and job["files"] and
            all(name and visibility in ("private", "public", "unknown") for name, visibility in job["files"].items()),
            "List each file and its visibility")
    require(type(job["independent"]) is bool, "Declare frame independence")


def qualified(offer, history, now):
    if not all(isinstance(offer.get(k), str) and offer[k].strip() for k in IDENTITY):
        return False
    if not re.fullmatch("[0-9a-f]{64}", offer["image_digest"]):
        return False
    # The latest test for this route supersedes old successes, including a failed repeat.
    require(all(all(isinstance(r.get(k), str) and r[k] for k in IDENTITY) for r in history),
            "Repair incomplete qualification records")
    rows = [r for r in history if all(r.get(k) == offer[k] for k in ("provider", "class", "workload", "gpu"))]
    if not rows:
        return False
    latest = max(_utc(r["tested"]) for r in rows)
    matches = [r for r in rows if _utc(r["tested"]) == latest]
    row = matches[0]
    return (len(matches) == 1 and latest <= now < _utc(row["expires"]) and row["outcome"] == "pass"
            and isinstance(row["evidence"], str) and bool(row["evidence"].strip())
            and all(row.get(k) == offer[k] for k in IDENTITY))


def exclusions(job, offer, history, now):
    provider, workload = offer["provider"], job["workload"]
    local = provider == "local"
    if job["provider"] not in ("auto", provider):
        yield "Different provider requested"
    if provider not in ROUTES[workload] or offer["class"] != ROUTES[workload].get(provider):
        yield "Unsupported route. Complete the provider trial before enabling this command"
    if offer["workload"] != workload or offer["supervision"] != "supervised":
        yield "Supply a supervised offer for this workload"
    if not qualified(offer, history, now):
        yield "Record a current passing test for this hardware, driver, image and command"
    retrieved, expires = _utc(offer["retrieved"]), _utc(offer["expires"])
    if not retrieved <= now < expires or (not local and (expires - retrieved).total_seconds() > 120):
        yield "Refresh the saved quote"
    if provider in ("salad", "vast"):
        if set(job["files"].values()) != {"public"}:
            yield "Marketplace requires public approval for every file"
        if not job["independent"]:
            yield "Bake simulations before distributing frames"
    if not local:
        if "unknown" in job["files"].values():
            yield "Classify each file before transfer"
        if "ANY" not in job["regions"] and offer["region"] not in job["regions"]:
            yield "Obtain an offer in an allowed location"
        if not isinstance(offer.get("region"), str) or not offer["region"].strip():
            yield "Identify the placement or specify ANY"
        if offer["gpu"] != "4090" or offer.get("provider_stop") is not True:
            yield "Verify the RTX 4090 and provider shutdown deadline"
    for key in ("ram_gib", "vram_gib"):
        if not count(offer.get(key)) or offer[key] < job[key]:
            yield "Verify sufficient " + key
    workers = offer["workers"]
    if not count(offer["capacity"]) or workers > offer["capacity"]:
        yield "Refresh capacity or reduce the worker count"
    if workers > (min(10, job["frames"]) if provider == "salad" else 1):
        yield "Unsupported worker count"


def estimate(job, offer):
    """Three measured scenarios. Charge every worker through cleanup, including queue time
    unless the saved billing measurement identifies a nonbillable interval."""
    workers, frames = offer["workers"], job["frames"]
    rate = offer["hourly_usd"]
    require(_positive(rate, zero=offer["provider"] == "local"), "Missing hourly USD price")
    require(_positive(offer["retry_fraction"], zero=True), "Missing retry allowance")
    timings = offer["timings"]
    for k in STAGES:
        values = timings[k]
        require(isinstance(values, list) and len(values) == 3 and
                all(_positive(v, zero=k != "frame_s") for v in values) and sorted(values) == values,
                "Supply low, typical and high measurements for " + k)
    require(isinstance(offer["source"], str) and offer["source"].strip(), "Missing measurement source")
    unknown = [k for k in EXTRAS if not _positive(offer.get(k), zero=True)]
    fixed = sum(offer[k] for k in EXTRAS if k not in unknown)
    cap = offer.get("extras_cap_usd")
    bounded = not unknown and _positive(cap, zero=True) and cap >= fixed
    hold = workers * rate * job["max_seconds"] / 3600 + cap if bounded else None
    samples = []
    for i in range(3):
        queue, startup, transfer, frame, assembly, cleanup = (timings[k][i] for k in STAGES)
        first = queue + startup + transfer + frame
        work = math.ceil(frames / workers) * frame * (1 + offer["retry_fraction"])
        lease = queue + startup + transfer + work + cleanup
        movie = lease + assembly
        free = offer.get("nonbillable_start_s", 0)
        require(_positive(free, zero=True) and free <= queue + startup, "Invalid nonbillable interval")
        billed = job["max_seconds"] if job["workload"] in ("session", "unreal") else lease - free
        expected = workers * rate * billed / 3600 + fixed
        samples.append(dict(first_frame_s=first, checked_movie_s=movie, lease_s=lease,
                            total_usd=None if unknown else expected))
    return dict(low=samples[0], typical=samples[1], high=samples[2], unknown=unknown,
                maximum_usd=hold, source=offer["source"])


def decide(document, now):
    """Pure selection. No implicit clock, filesystem access or fallback to a rejected provider."""
    job = document["job"]
    validate(job)
    metric = "first_frame_s" if job["workload"] in ("session", "unreal") else "checked_movie_s"
    choices, rejected, ids = [], [], set()
    for offer in document["offers"]:
        key = offer["id"]
        require(isinstance(key, str) and key and key not in ids, "Expected unique offer IDs")
        ids.add(key)
        row = dict(id=key, provider=offer["provider"], workers=offer["workers"], expires=offer["expires"])
        require(count(offer["workers"]), "Expected positive worker count")
        reasons = []
        try:
            reasons.extend(exclusions(job, offer, document["history"], now))
            cost = row["estimate"] = estimate(job, offer)
            if cost["maximum_usd"] is None:
                reasons.append("Bound storage, requests and traffic before spending")
            elif cost["maximum_usd"] > job["budget_usd"]:
                reasons.append("Maximum exposure exceeds the budget")
            if cost["typical"]["lease_s"] > job["max_seconds"]:
                reasons.append("Typical render and cleanup exceed the time limit")
            if cost["typical"][metric] > job["deadline_s"]:
                reasons.append("Typical delivery misses the deadline")
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            reasons.append(f"Correct missing or invalid evidence: {exc}")
        if reasons:
            rejected.append(dict(row, reasons=reasons))
        else:
            choices.append(row)
    choices.sort(key=lambda r: (r["estimate"]["typical"]["total_usd"],
                                r["estimate"]["typical"][metric], r["id"]))
    if job["provider"] != "auto" and not any(o["provider"] == job["provider"] for o in document["offers"]):
        rejected.append(dict(provider=job["provider"], reasons=["Supply a saved quote for the requested provider"]))
    return dict(job=job, selected=choices[0] if choices else None, alternatives=choices[1:],
                rejected=sorted(rejected, key=lambda r: r.get("id", "")),
                reason="Lowest typical total, then delivery time and offer ID" if choices else "No eligible offer")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--as-of", help="UTC time for historical replay only")
    args = parser.parse_args()
    try:
        now = _utc(args.as_of) if args.as_of else datetime.now(timezone.utc)
        document = read(args.plan)
        result = decide(document, now)
        result.update(as_of=now.isoformat(), replay=bool(args.as_of), fingerprint=fingerprint(document))
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0 if result["selected"] else 1
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
