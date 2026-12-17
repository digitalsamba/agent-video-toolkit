"""Read-only marketplace inventory check. Never expose labels, handles or raw responses."""

import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from blender_budget import Budget
from blender_job import _unique, _utc
from blender_market import CatalogError, connect
from blender_state import Journal

NAME = re.compile(r"studio-[a-f0-9]{16}")
HANDLE = {"vast": re.compile(r"[1-9][0-9]*"), "salad": re.compile(r"[A-Za-z0-9-]{1,128}")}


def _snapshot(path, provider):
    data = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (
        data["provider"] != provider or data["complete"] is not True
        or type(data["total"]) is not int or data["total"] != len(data["resources"])
    ):
        raise ValueError("Invalid inventory")
    captured = _utc(data["captured"])
    if captured > datetime.now(timezone.utc):
        raise ValueError("Future inventory")
    return data["resources"], data["captured"]


def _compare(journal, provider, resources, captured):
    if not isinstance(resources, list):
        raise TypeError("Invalid inventory")
    by_id, by_name = {}, {}
    for item in resources:
        handle, name = item["id"], item["name"]
        if not HANDLE[provider].fullmatch(handle) or handle in by_id:
            raise ValueError("Invalid or duplicate resource")
        if not isinstance(name, str) and not (provider == "vast" and name is None):
            raise ValueError("Invalid name")
        if provider == "salad" and not name:
            raise ValueError("Missing name")
        by_id[handle] = name
        by_name.setdefault(name, []).append(handle)

    rows = journal.db.execute("SELECT rowid AS ordinal,* FROM workers ORDER BY rowid").fetchall()
    if any(w["provider"] != provider for w in rows):
        raise ValueError("Use a single matching provider journal")
    if any(w["seen"] is None or w["seen"] > captured for w in rows):
        raise ValueError("Inventory predates journal updates")
    known = Counter(w["handle"] for w in rows if w["handle"])
    names = {w["id"] for w in rows}
    states = Counter()
    findings = []
    budget = Budget(journal)
    now = journal.clock()
    for row in rows:
        name, handle = row["id"], row["handle"]
        matches = by_name.get(name, [])
        closed = row["state"] == "CLOSED"
        if not NAME.fullmatch(name) or (handle is not None and not HANDLE[provider].fullmatch(handle)):
            raise ValueError("Invalid journal identity")
        if row["state"] not in ("INTENT", "PROVISIONING", "READY", "BUSY", "CLEANUP_REQUIRED", "CLOSED"):
            raise ValueError("Unknown worker state")
        if len(matches) > 1 or (handle and known[handle] > 1):
            status = "AMBIGUOUS"
        elif not handle:
            if not matches and closed and row["reserved"] == 0:
                continue
            status = "UNCONFIRMED"
        elif not matches and handle not in by_id:
            if closed:
                continue
            status = "MISSING"
        elif matches != [handle]:
            status = "MISMATCH"
        elif closed:
            status = "CLOSED_VISIBLE"
        elif row["state"] in ("CLEANUP_REQUIRED", "INTENT") or budget.due(row, now):
            status = "DUE"
        else:
            status = "ACTIVE"
        states[status] += 1
        findings.append({"worker_row": row["ordinal"], "status": status})

    unrelated = [name for handle, name in by_id.items() if handle not in known and name not in names]
    return {
        "ok": not findings and not unrelated,
        "workers": len(rows),
        "visible": len(resources),
        "untracked": len(unrelated),
        "untracked_studio": sum(bool(NAME.fullmatch(name or "")) for name in unrelated),
        "counts": dict(states),
        "findings": findings,
    }


def audit(provider, path, inventory):
    """The journal is opened in SQLite read-only mode. No provider changes are possible."""
    result = {"provider": provider, "source": "live" if inventory is None else "snapshot", "ok": False}
    try:
        with closing(Journal(path, readonly=True)) as journal:
            if inventory is None:
                # Check the selection first. Never pin a journal read lock over HTTP.
                if journal.db.execute("SELECT 1 FROM workers WHERE provider IS NOT ?", (provider,)).fetchone():
                    raise ValueError("Wrong provider journal")
                journal.db.rollback()
                captured = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                with connect(provider) as api:
                    resources = api.audit_inventory()
            else:
                resources, captured = _snapshot(inventory, provider)
            result.update(_compare(journal, provider, resources, _utc(captured).timestamp()), captured=captured)
    except CatalogError:
        result["error"] = "Check provider configuration, access and inventory completeness"
    except (OSError, sqlite3.Error, TypeError, ValueError, KeyError, OverflowError):
        result["error"] = "Invalid journal or incomplete inventory"
    return result
