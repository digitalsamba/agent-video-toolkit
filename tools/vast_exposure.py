"""Read-only cost scenarios for the 30 GB Blender offer screen. Never a spending cap."""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
import json
import math

from blender_market import Vast, connect
from blender_preflight import _vast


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
        short += row["end_date"] - now <= 3600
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-catalog", action="store_true", required=True)
    parser.parse_args()
    with connect("vast") as api:
        rows = _vast(api.session, *api.args, details=True)
        now = datetime.now(timezone.utc)
        print(json.dumps({"utc": now.isoformat(), **screen(rows, now.timestamp())}, indent=2))
