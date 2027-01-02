"""Read-only Vast audit evidence. Never adopt an instance, release funds or print identifiers."""

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import secrets
import sqlite3
import time

import requests

from blender_market import Vast
from blender_preflight import CatalogError, _credentials, _request


_AGENT = re.compile(r"studio-v1/1 dispatch-[0-9a-f]{32}")


def check(ok):
    if not ok:
        raise CatalogError("Incomplete or conflicting Vast audit evidence")


def positive(value):
    return type(value) is int and value > 0


@dataclass(frozen=True, repr=False)
class Event:
    seq: int
    account: int
    key: int | None
    at: float
    contract: int
    created: bool
    user_agent: str | None = None


def identity(api):
    account = _request(api.session, "Vast account", api.base + "/v0/users/current/", api.headers).get("id")
    check(positive(account))
    return account


def history(api, account):
    """Discard raw records promptly. The response includes unrelated private account fields."""
    check(positive(account) and identity(api) == account)
    params = {"order_by": json.dumps([{"col": "id", "dir": "desc"}]), "limit": 1000}
    seen = set()
    events = []
    total = previous = None
    count = 0
    for _ in range(10):
        data = api._call("GET", "/v1/audit_logs/", params=params, listing=True)
        page = data.get("audit_logs")
        if total is None:
            total = data.get("total_logs")
        check(type(total) is int and 0 <= total <= 10000 and data.get("success") is True
              and type(data.get("total_logs")) is int and data["total_logs"] == total
              and isinstance(page, list) and type(data.get("logs_found")) is int
              and data["logs_found"] == len(page) and "next_token" in data)
        for row in page:
            check(isinstance(row, dict) and positive(row.get("id")) and
                  (previous is None or row["id"] < previous) and isinstance(row.get("api_route"), str))
            previous = row["id"]
            count += 1
            check(positive(row.get("user_id")) and row["user_id"] == account)
            if row["api_route"] not in ("api.ask_PUT", "api.instance_DELETE"):
                # Only skip reviewed non-rental actions. Any new route requires classification.
                check(row["api_route"] in {"api_oauth_login_POST", "api.auth.apikeys_POST", "api.credit.pay_POST",
                                           "api.stripe.attach_payment_method"})
                continue
            created = row["api_route"] == "api.ask_PUT"
            args = row.get("args")
            check(isinstance(args, dict))
            contract = args.get("contract_id" if created else "instance_id")
            at = row.get("created_at")
            check(positive(contract) and positive(row.get("user_id")) and
                  (not created or positive(row.get("api_key_id"))) and
                  type(at) in (float, int) and math.isfinite(at) and at > 0)
            agent = args.get("user_agent")
            if not created or not isinstance(agent, str) or not _AGENT.fullmatch(agent):
                agent = None
            events.append(Event(previous, row["user_id"], row.get("api_key_id"), at, contract, created, agent))
        token = data["next_token"]
        if token is None:
            check(total == count)
            return events
        check(page and count < total and isinstance(token, str) and token and token not in seen)
        seen.add(token)
        params = {**params, "after_token": token}
    raise CatalogError("Audit history exceeds review limit")


@dataclass(frozen=True, repr=False)
class Intent:
    account: int
    launch_key: int
    label: str
    start: int
    end: int
    baseline: tuple
    user_agent: str


def before_dispatch(api, account, launch_key, label, start, end):
    """Snapshot an idle account before a single attempt. The caller pins account and launch key IDs."""
    check(positive(account) and positive(launch_key) and isinstance(label, str)
          and re.fullmatch(r"v1-[0-9a-f]{32}", label)
          and positive(start) and positive(end) and start < end <= start + 120)
    events = history(api, account)
    check(all(e.account == account and e.at < start for e in events))
    check(api.audit_inventory() == [])
    # Correlation only. The caller must durably bind this value before one create.
    agent = "studio-v1/1 dispatch-" + secrets.token_hex(16)
    check(all(e.user_agent != agent for e in events))
    return Intent(account, launch_key, label, start, end, tuple(events), agent)


def _match_creation(events, intent):
    check(isinstance(intent.user_agent, str) and _AGENT.fullmatch(intent.user_agent))
    check(len(events) == len(intent.baseline) + 1 and tuple(events[1:]) == intent.baseline)
    event = events[0]
    check(event.created and event.account == intent.account and event.key == intent.launch_key
          and intent.start <= event.at < intent.end
          and event.user_agent == intent.user_agent
          and all(e.contract != event.contract and e.user_agent != intent.user_agent for e in intent.baseline))
    return event


def candidate(api, intent, *, now=time.time):
    """Return a review candidate only. No state changes, including on an absent receipt."""
    # A quiet interval reduces races but cannot prove complete provider retention.
    check(now() >= intent.end + 60)
    events = history(api, intent.account)
    event = _match_creation(events, intent)
    expected = [{"id": str(event.contract), "name": intent.label}]
    check(api.audit_inventory() == expected and history(api, intent.account) == events and api.audit_inventory() == expected)
    return event


def review_closed_trial(primary, recovery, intent, receipt, *, now=time.time):
    """Corroborate a single completed tagged trial. Never infer settlement or authorise cleanup."""
    check(now() >= intent.end + 60)
    keys = [api.headers.get("Authorization") for api in (primary, recovery)]
    check(all(isinstance(key, str) and re.fullmatch(r"Bearer \S+", key) for key in keys)
          and keys[0] != keys[1])
    events = history(recovery, intent.account)
    check(events and events == history(primary, intent.account))
    event = _match_creation(events[1:], intent)
    deletion = events[0]
    check(str(event.contract) == receipt and not deletion.created and deletion.contract == event.contract
          and deletion.seq > event.seq and deletion.at >= event.at)
    check(recovery.audit_inventory() == primary.audit_inventory() == [])
    check(history(recovery, intent.account) == events == history(primary, intent.account))
    return dict(exact_tag=True, matching_receipt=True, later_delete=True, inventories_empty=True,
                automatic_adoption=False, settlement_verified=False)


def summary(events, journal=None):
    check(len({e.account for e in events}) <= 1)
    created = {str(e.contract): e for e in events if e.created}
    check(len(created) == sum(e.created for e in events))
    deleted = {str(e.contract) for e in events if not e.created and str(e.contract) in created
               and e.seq > created[str(e.contract)].seq and e.at >= created[str(e.contract)].at}
    orphans = sum(not e.created and str(e.contract) not in created for e in events)
    result = dict(orphan_delete_events=orphans, creations=len(created), later_delete_events=len(deleted), retention_proven=False,
                  tagged_creations=sum(e.user_agent is not None for e in created.values()),
                  provisioning_enabled=False, automatic_adoption=False)
    if journal is not None:
        uri = Path(journal).resolve().as_uri() + "?mode=ro"
        db = sqlite3.connect(uri, uri=True)
        try:
            rows = db.execute("SELECT handle, started, deadline FROM workers WHERE provider='vast'").fetchall()
        finally:
            db.close()
        known = [str(h) for h, _, _ in rows if h is not None]
        check(len(known) == len(set(known)))
        # Exact journal receipts anchor the historical account comparison. A worker
        # lifetime is only a search window, never proof of a particular dispatch.
        check(known and created.keys() & set(known))
        unclaimed = created.keys() - set(known)
        keys = {created[key].key for key in known if key in created}
        windows = [(start, end) for h, start, end in rows if h is None]
        windows_all = [{key for key in unclaimed if start <= created[key].at < end} for start, end in windows]
        hits = [{key for key in group if created[key].key in keys} for group in windows_all]
        result.update(
            journal_receipts=len(known),
            matched_in_window=sum(str(h) in created and start <= created[str(h)].at < end
                                  for h, start, end in rows if h is not None),
            absent_receipts=sum(key not in created for key in known),
            outside_window=sum(str(h) in created and not start <= created[str(h)].at < end
                               for h, start, end in rows if h is not None),
            unjournaled_creations=len(unclaimed),
            unjournaled_without_delete_event=len(unclaimed - deleted),
            missing_receipts=len(windows),
            other_key_windows=sum(bool(all_hits - matched) for all_hits, matched in zip(windows_all, hits)),
            unresolved_windows_with_events=sum(bool(hit) for hit in hits),
            ambiguous_windows=sum(len(hit) > 1 or any(hit & other for j, other in enumerate(hits) if i != j)
                                  for i, hit in enumerate(hits)),
        )
    return result


def live_summary(journal):
    keys, missing = _credentials(("VAST_API_KEY", "VAST_RECOVERY_API_KEY"))
    check(not missing and len(set(keys)) == 2)
    with requests.Session() as primary, requests.Session() as recovery:
        primary.trust_env = recovery.trust_env = False
        main = Vast(primary, [keys[0]])
        independent = Vast(recovery, [keys[1]])
        account = identity(main)
        events = history(independent, account)
        check(events and history(main, account) == events)
        result = summary(events, journal)
        result["matching_rental_events_with_recovery_key"] = True
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-history", required=True, action="store_true")
    parser.add_argument("--journal", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(live_summary(args.journal)))
    except Exception:  # Never include account data or a pagination URL in CLI errors.
        parser.error("Cannot establish complete audit evidence. Keep all holds.")
