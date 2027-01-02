"""Read-only cost scenarios for the 30 GB Blender offer screen. Never a spending cap."""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
import json
import math

from blender_market import Vast, connect
from blender_preflight import _request, _vast


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Invalid catalogue amount")
    return Decimal(str(value))


def usd(amount):
    return str(amount.quantize(Decimal("0.000001"), rounding=ROUND_CEILING))


def scenario(row, now):
    remaining = number(row["end_date"]) - number(now)
    rate = number(row["dph_total"])
    disk = number(row["storage_total_cost"])
    traffic = number(row["inet_down_cost"]) + number(row["inet_up_cost"])
    if remaining < 1200 or rate <= 0 or disk > rate:
        raise ValueError("Inconsistent quote")
    # Running price already includes the requested disk. Do not double count it.
    return {
        "hours_to_listed_end": str((remaining / 3600).quantize(Decimal("0.01"))),
        "running_usd_h": usd(rate),
        "running_15min_usd": usd(rate / 4),
        "running_up_to_24h_usd": usd(rate * min(remaining, 86400) / 3600),
        "running_to_listed_end_usd": usd(rate * remaining / 3600),
        "extra_24h_stopped_disk_usd": usd(disk * 24),
        "extra_1gb_each_direction_usd": usd(traffic),
    }


def screen(rows, now):
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Invalid catalogue")
    current = datetime.fromtimestamp(now, timezone.utc)
    eligible = set()
    costs = []
    short = 0
    for row in rows:
        quotes = Vast.quotes_from_rows(current, [row])
        if not quotes:
            continue
        address = quotes[0].address
        if address in eligible:
            raise ValueError("Duplicate offer")
        eligible.add(address)
        try:
            costs.append(scenario(row, now))
        except (KeyError, ValueError):
            continue
        short += row["end_date"] - now <= 3600 and 1200 <= row["duration"] <= 3600
    return {
        "sampled": len(rows),
        "eligible_shape": len(eligible),
        "priced": len(costs),
        "within_20_to_60_minutes": short,
        "cheapest_hourly": min(costs, key=lambda x: Decimal(x["running_usd_h"]), default=None),
        "lowest_cost_to_listed_end": min(costs, key=lambda x: Decimal(x["running_to_listed_end_usd"]), default=None),
        "maximum_liability_usd": None,
        "blocked": ["no independent deadline", "residual storage unbounded", "traffic unbounded"],
        "provisioning_enabled": False,
    }


def loss_screen(rows, now):
    """Wider market than the Blender shape. Check returned prices even for filtered queries."""
    if not isinstance(rows, list):
        raise ValueError("Invalid catalogue")
    report = dict(sampled=len(rows), possibly_truncated=len(rows) >= 100, priced=0, short=0, zero_disk=0, zero_traffic=0,
                  short_and_zero_extras=0, maximum_liability_usd=None, provisioning_enabled=False)
    for row in rows:
        try:
            if not (row["rentable"] is True and row["rented"] is False and row["is_bid"] is False
                    and row["verification"] == "verified" and type(row["num_gpus"]) is int
                    and row["num_gpus"] == 1 and number(row["gpu_ram"]) >= 23000
                    and number(row["disk_space"]) >= 30 and number(row["duration"]) >= 1200):
                continue
            scenario(row, now)
            disk = number(row["storage_cost"]) == number(row["storage_total_cost"]) == 0
            traffic = number(row["inet_down_cost"]) == number(row["inet_up_cost"]) == 0
            short = row["end_date"] - now <= 3600 and row["duration"] <= 3600
        except (KeyError, TypeError, ValueError):
            continue
        report["priced"] += 1
        report["short"] += short
        report["zero_disk"] += disk
        report["zero_traffic"] += traffic
        report["short_and_zero_extras"] += short and disk and traffic
    return report


def loss_catalog(api):
    base = dict(verified={"eq": True}, rentable={"eq": True}, rented={"eq": False},
                num_gpus={"eq": 1}, gpu_ram={"gte": 23000}, disk_space={"gte": 30},
                allocated_storage=30, duration={"gte": 1200}, order=[["duration", "asc"]], limit=100, type="on-demand")
    queries = dict(short={"duration": {"gte": 1200, "lte": 3600}}, free_disk={"storage_cost": {"eq": 0}},
                   free_traffic={"inet_up_cost": {"eq": 0}, "inet_down_cost": {"eq": 0}})
    result = {}
    for name, filters in queries.items():
        rows = _request(api.session, "Offer search", api.base + "/v0/bundles/",
                        api.headers, {**base, **filters})["offers"]
        current = datetime.now(timezone.utc)
        result[name] = dict(utc=current.isoformat(), **loss_screen(rows, current.timestamp()))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-catalog", action="store_true", required=True)
    parser.add_argument("--loss-screen", action="store_true", help="Check wider single-GPU zero-cost filters")
    options = parser.parse_args()
    with connect("vast") as api:
        if options.loss_screen:
            print(json.dumps(loss_catalog(api), indent=2))
            raise SystemExit
        rows = _vast(api.session, *api.args, details=True)
        now = datetime.now(timezone.utc)
        print(json.dumps({"utc": now.isoformat(), **screen(rows, now.timestamp())}, indent=2))
