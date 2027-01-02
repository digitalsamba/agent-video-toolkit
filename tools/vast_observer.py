"""Private reader adapter. Supply a pinned Intent and an authenticated read client locally."""

from dataclasses import asdict
import hashlib
import json
import re
import time

from vast_receipts import _match_creation, check, history, positive


def fingerprint(intent):
    check(positive(intent.account) and positive(intent.launch_key)
          and positive(intent.start) and intent.start < intent.end <= intent.start + 120
          and positive(intent.end) and re.fullmatch(r"v1-[0-9a-f]{32}", intent.label)
          and all(e.account == intent.account and e.at < intent.start for e in intent.baseline))
    return hashlib.sha256(json.dumps(asdict(intent), sort_keys=True, allow_nan=False).encode()).hexdigest()


def snapshot(api, intent, challenge, *, now=time.time):
    """No receipt input. Never export the baseline, unrelated account data or credentials."""
    pin = fingerprint(intent)
    started = now()
    check(re.fullmatch(r"[a-f0-9]{32}", challenge) and started >= intent.end + 60)
    first = _view(api, intent, challenge, now=lambda: started)
    check(first == _view(api, intent, challenge, now=lambda: started))
    finished = now()
    check(started <= finished <= started + 30)
    return dict(pin=pin, challenge=challenge, started=int(started * 1000), finished=int(finished * 1000),
                evidence=dict(creation=first["creation"], deletion=first["deletion"],
                              label=None if first["deletion"] else intent.label))


def _read(intent, challenge, key, operation):
    """Keep the secret inside the trusted reader. Restrict the transport even for a broad key."""
    import requests
    from blender_market import Vast

    allowed = {Vast.base + path for path in ("/v0/users/current/", "/v1/audit_logs/", "/v1/instances/")}

    class Reader(requests.Session):
        def send(self, request, **kwargs):
            check(request.method == "GET" and request.url.partition("?")[0] in allowed)
            kwargs["allow_redirects"] = False
            return super().send(request, **kwargs)

    with Reader() as session:
        session.trust_env = False
        return operation(Vast(session, [key]), intent, challenge)


def read_vast(intent, challenge, key):
    return _read(intent, challenge, key, snapshot)


def scope(intent):
    return dict(pin=fingerprint(intent), account=intent.account, launch_key=intent.launch_key,
                label=intent.label, user_agent=intent.user_agent, start=intent.start, end=intent.end)


def _view(api, intent, challenge, *, now=time.time):
    """One bounded projection for the independent reader. Reject unrelated inventory locally."""
    pin = fingerprint(intent)
    started = now()
    check(re.fullmatch(r"[a-f0-9]{32}", challenge) and started >= intent.end + 60)
    events = history(api, intent.account)
    closed = len(events) == len(intent.baseline) + 2
    event = _match_creation(events[int(closed):], intent)
    deleted = None
    if closed:
        d = events[0]
        check(not d.created and d.contract == event.contract and d.seq > event.seq
              and d.user_agent is None and event.at <= d.at <= started and (d.key is None or positive(d.key)))
        deleted = asdict(d)
    inventory = api.audit_inventory()
    expected = [] if closed else [{"id": str(event.contract), "name": intent.label}]
    check(inventory == expected)
    return dict(pin=pin, challenge=challenge, creation=asdict(event), deletion=deleted, inventory=inventory)


def read_view(intent, challenge, key):
    return _read(intent, challenge, key, _view)
