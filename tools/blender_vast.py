"""One supervised public Blender trial. Live preview is read-only at both providers."""

from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import math
import secrets
import time

from blender_batch import preflight, read
from blender_budget import Approval, Budget, worker_hold, units
from blender_channel import BOOT, Channel, IMAGE, WORKER
from blender_dispatch import report
from blender_job import RenderJob, _canonical
from blender_market import Vast, connect, _run_one
from blender_preflight import check_recovery, _request, _vast
from blender_provider import assess
from blender_session import digest, lock
from blender_state import Journal
from blender_storage import PrivateStore, verify_tree


CONTROL = Path(__file__).resolve().parents[1] / "scratch/vast-trials"


class Refused(ValueError):
    """Fixed messages only."""


class NoListing(Refused):
    """The sampled catalogue had no offer within the job limits."""


def require(condition, message):
    if not condition:
        raise Refused(message)


MAX_SEQUENCE = 48


def validate(job):
    doc = job.to_dict()
    opts = doc["execution"]
    require(opts["providers"] == ["vast"] and opts["regions"] == ["ANY"]
            and opts["sensitivity"] == "public" and opts["backends"] == ["CUDA"]
            and opts.get("gpu") == "4090" and opts["max_workers"] == 1
            and opts["max_retries"] == 0 and 1 <= len(doc["frames"]) <= MAX_SEQUENCE
            and 120 <= opts["provision_seconds"] < opts["max_seconds"] <= 600
            and IMAGE.endswith("@sha256:" + doc["inputs"]["image_sha256"]),
            "Use the supervised Vast configuration for public Cycles or EEVEE frames")
    return opts


def sequence_plan(doc, seconds):
    frames, opts = doc["frames"], doc["execution"]
    if len(frames) <= 3:
        require(seconds is None, "Use --frame-seconds only for sequences of four or more frames")
        return None
    require(type(seconds) is int and seconds > 0,
            "Supply --frame-seconds from a representative supervised run")
    require(frames[-1] - frames[0] + 1 == len(frames) and opts["batch_size"] == 1 and "deadline" not in opts,
            "Use consecutive frames with batch_size 1 and no separate deadline")
    picture = doc["picture"]
    require(picture["depth"] == 8 and math.prod(picture["resolution"]) <= 1920 * 1080
            and not picture["alpha"] and picture["scale"] == 100,
            "Use opaque 8-bit frames at full scale up to 1080p pixel count")
    available = opts["max_seconds"] - opts["provision_seconds"] - 15
    require(seconds * len(frames) <= available and seconds < opts["lease_seconds"],
            "Sequence exceeds the render window or frame lease. Prepare a shorter range")
    return dict(frame_seconds=seconds, projected_render_seconds=len(frames) * seconds,
                render_window_seconds=available)


def quotes(api, now, placements=None, *, machine_id=None):
    rows = _vast(api.session, *api.args, details=True, drill=placements is not None,
                 machine_id=machine_id)
    # Verify both clocks and on-demand status on every refresh.
    filtered = [r for r in rows if r.get("rentable") is True and r.get("rented") is False
                and r.get("is_bid") is False and type(r.get("end_date")) in (float, int)
                and math.isfinite(r["end_date"]) and r["end_date"] >= now.timestamp() + 1200]
    offers = Vast.quotes_from_rows(now, filtered)
    require(len({o.address for o in offers}) == len(offers), "Duplicate listing. Refresh the catalogue")
    if placements is not None:
        for row in filtered:
            placement = {k: row.get(k) for k in ("machine_id", "host_id")}
            if (all(type(v) is int and v > 0 for v in placement.values())
                    and type(row.get("gpu_ram")) in (int, float) and 24000 <= row["gpu_ram"] <= 25000):
                placements[str(row["id"])] = placement
        offers = [q for q in offers if q.address in placements]
    return offers


def terms(offer, opts):
    # Same traffic scenario as the supervised probe, plus five minutes for cleanup.
    fixed = (30 * Decimal(str(offer["down_usd_gb"])) + Decimal(str(offer["up_usd_gb"]))
             + Decimal(str(opts["max_hourly_usd"])) / 12 + Decimal("0.002"))
    return dict(startup_s=120, load_s=0, transfer_s=0, idle_s=0, seconds_per_frame=1,
                retry_fraction=0, fixed_usd=units(fixed, reserve=True) / 1e6, bounded_extras=False)


class _TrialBudget(Budget):
    def check_extras(self, offer, approval):
        # The operator explicitly accepts a reservation model for this trial alone.
        opts = validate(self.journal.load(approval.job_id))
        require(approval.provider == "vast" and offer["extra_usd_h"] == 0
                and offer["fixed_usd"] == terms(offer, opts)["fixed_usd"],
                "Unexpected trial charge")


def select(job, candidates, now, address=None, *, sequence=None):
    opts = validate(job)
    choices = []
    for quote in candidates:
        if address is not None and quote.address != address:
            continue
        limits = terms(quote.offer, opts)
        if sequence:
            limits.update(seconds_per_frame=sequence["frame_seconds"], startup_s=opts["provision_seconds"])
        hold = worker_hold(opts["max_hourly_usd"], 0, opts["max_seconds"], limits["fixed_usd"])
        if hold <= units(opts["budget_usd"]) and not assess(job.to_dict(), {**quote.offer, **limits}, now):
            choices.append((quote, limits, hold))
    if not choices:
        raise NoListing("No matching Vast listing within the trial limits. Refresh the preview")
    return min(choices, key=lambda x: (x[1]["fixed_usd"] + x[0].offer["gpu_usd_h"]
                                       * opts["max_seconds"] / 3600, x[0].address))


def account(api, opts):
    info = _request(api.session, "Vast account", api.base + "/v0/users/current/", api.headers)
    require(type(info.get("id")) is int and info["id"] > 0 and not info["autobill_amount"]
            and not info["autobill_threshold"] and float(info["credit"]) >= opts["budget_usd"],
            "Check Vast account, available credit and disabled auto top-up")
    return info["id"]


class _Trial(Vast):
    """Separate capability from the default, disabled Vast client."""
    def __init__(self, client, approved, clock):
        super().__init__(client.session, client.args)
        self.approved, self.clock = approved, clock
        self.headers["User-Agent"] = "studio-v1/1 dispatch-" + approved["tag"]
        self.sent = False

    def check_start(self):
        require(not self.sent and self.clock() < self.approved["expires"], "Trial expired or used")

    def quotes(self, now):
        if "placement" not in self.approved:
            return quotes(self, now)
        placements = {}
        offers = quotes(self, now, placements, machine_id=self.approved["placement"]["machine_id"])
        require(placements.get(self.approved["address"]) == self.approved["placement"],
                "Machine or host changed before dispatch")
        return offers

    def before_submission(self):
        require(not self.audit_inventory(), "Account occupied before dispatch")
        self.check_start()

    def _call(self, method, path, **kwargs):
        # Vast._create calls check_start again immediately before the PUT.
        if method == "PUT":
            self.check_start()
            require(path == "/v0/asks/" + self.approved["address"] + "/"
                    and kwargs["body"]["image"] == IMAGE, "Changed listing or worker image")
            self.sent = True
        return super()._call(method, path, **kwargs)


def proof(job, folder, config, owner, quote, hold, tag, expires):
    scripts = {name: digest(WORKER / name) for name in ("session_worker.py", "frame_upload.py", "market_worker.py")}
    return dict(version="vast-supervised-1", job=job.json_text, directory=str(folder), account=owner,
                bucket=config["bucket_name"], endpoint=config["endpoint_url"], image=IMAGE,
                scripts=scripts, bootstrap=BOOT, tag=tag, expires=expires, address=quote.address,
                hourly=quote.offer["gpu_usd_h"], down=quote.offer["down_usd_gb"],
                up=quote.offer["up_usd_gb"], hold=hold)


def _private_write(path, document):
    temporary = path.with_suffix("." + secrets.token_hex(16))
    temporary.touch(mode=0o600, exist_ok=False)
    temporary.write_text(_canonical(document))
    temporary.replace(path)


class _DrillChannel(Channel):
    cancel_after = None

    def render(self, lease, waiting, **kwargs):
        result = super().render(lease, waiting, **kwargs)
        if result == "accepted" and self.db.status(self.key)["counts"].get("COMPLETED") == self.cancel_after:
            self.db.cancel_marketplace(self.key)
        return result


def _prior_run(path, job):
    from blender_storage import collect_frames

    folder = Path(path).resolve(strict=True)
    prior = read(folder / "preview.json")
    first = RenderJob(prior["job"])
    key = first.to_dict()["id"]
    journal = folder / "state.sqlite"
    with closing(Journal(journal, readonly=True)) as db:
        approval = sha256(_canonical(prior).encode()).hexdigest()
        require(prior["directory"] == str(folder) and prior.get("cancel_after")
                and db.row(key)["state"] == "CANCELLED"
                and [row[0] for row in db.db.execute("SELECT approval FROM market_starts")] == [approval],
                "Expected the original cancelled drill and unchanged preview")
    partial = collect_frames(first, journal, [], None)
    doc = job.to_dict()
    require(job.picture_hash == first.picture_hash and doc["id"] != key
            and doc["project"] == first.to_dict()["project"] and doc["frames"] == partial["missing"]
            and len(partial["verified"]) == prior["cancel_after"], "Use only the original missing frames")
    return prior


def trial(job_file, run, approval=None, *, frame_seconds=None, cancel_after=None,
          replace_run=None, avoid_run=None, pin_host=False, clock=time.time, sleep=time.sleep, session=None):
    from file_transfer import get_r2_client
    consumed = False
    closed_failure = False
    try:
        job_path = Path(job_file).resolve(strict=True)
        job = RenderJob(job_path.read_text())
        opts = validate(job)
        doc = job.to_dict()
        if session is not None:
            require(not (frame_seconds or cancel_after or replace_run or avoid_run), "Unexpected session options")
            session_scope = session.scope(job, job_path, folder=Path(run).resolve())
            pin_host = True
        sequence = None if session is not None else sequence_plan(doc, frame_seconds)
        if cancel_after is not None:
            require(type(cancel_after) is int and sequence and 0 < cancel_after < len(doc["frames"])
                    and replace_run is None, "Cancel within a new sequence before its last frame")
        prior = _prior_run(replace_run, job) if replace_run is not None else None
        avoid = None
        if avoid_run is not None:
            avoid = read(Path(avoid_run) / "preview.json")
            placement = avoid.get("placement")
            require(isinstance(placement, dict) and isinstance(avoid.get("address"), str)
                    and avoid["address"].isdigit() and all(
                        type(placement.get(k)) is int and placement[k] > 0 for k in ("machine_id", "host_id")
                    ), "Missing prior host evidence")
        verify_tree(job_path.parent, doc["inputs"]["files"])
        folder = Path(run).resolve()
        folder.mkdir(mode=0o700, exist_ok=True)
        require(not folder.stat().st_mode & 0o077, "Use a private trial directory")
        plan, journal = folder / "preview.json", folder / "state.sqlite"
        CONTROL.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not CONTROL.is_symlink() and not CONTROL.stat().st_mode & 0o077, "Use private trial storage")
        used = CONTROL / doc["id"]
        with (lock(CONTROL / "account.lock"), lock(folder / "trial.lock"),
              lock(folder / "state.sqlite.market.lock")):
            require(not used.exists(), "Job already attempted. Inspect the original trial")
            require(not (folder / "frames").exists(), "Use a fresh trial directory without frames")
            require(not journal.exists() and not journal.is_symlink(), "Trial already consumed. Inspect the journal")
            saved = read(plan) if approval is not None else None
            if approval is not None:
                require(saved and approval == sha256(_canonical(saved).encode()).hexdigest()
                        and clock() < saved["expires"], "Changed or expired approval")
            preflight(job, job_path.parent, folder)
            require(check_recovery("vast", live=True)["ok"], "Check both Vast keys and empty inventories")
            client, config = get_r2_client()
            require(client is not None, "Configure private R2 staging")
            with closing(client), connect("vast") as api:
                require(client.meta.endpoint_url == config["endpoint_url"] ==
                        "https://" + config["account_id"] + ".r2.cloudflarestorage.com", "Unexpected R2 endpoint")
                owner = account(api, opts)
                now = datetime.fromtimestamp(clock(), timezone.utc)
                drill = bool(prior or cancel_after)
                pinned = (doc["picture"]["engine"] == "BLENDER_EEVEE" or pin_host or drill
                          or avoid or (saved and "placement" in saved))
                placements = {} if pinned else None
                machine_id = None
                if saved and placements is not None:
                    machine_id = saved.get("placement", {}).get("machine_id")
                    require(type(machine_id) is int and machine_id > 0, "Missing approved machine")
                candidates = quotes(api, now, placements, machine_id=machine_id)
                if prior:
                    require(prior["account"] == owner and prior["endpoint"] == config["endpoint_url"]
                            and prior["bucket"] == config["bucket_name"], "Original account or staging changed")
                for excluded in (prior, avoid):
                    if excluded:
                        candidates = [q for q in candidates if q.address != excluded["address"] and all(
                            placements[q.address][k] != excluded["placement"][k] for k in ("machine_id", "host_id"))]
                try:
                    chosen, limits, hold = select(job, candidates, now,
                                                  saved["address"] if saved else None, sequence=sequence)
                except NoListing:
                    # The hourly-price page can omit every affordable transfer rate.
                    # Search once more only on an unapproved, ordinary preview.
                    if saved or placements is not None:
                        raise
                    placements = {}
                    now = datetime.fromtimestamp(clock(), timezone.utc)
                    candidates = quotes(api, now, placements)
                    chosen, limits, hold = select(job, candidates, now, sequence=sequence)
                record = proof(job, folder, config, owner, chosen, hold,
                               saved["tag"] if saved else secrets.token_hex(16),
                               saved["expires"] if saved else int(clock()) + 600)
                if session is not None:
                    record.update(version="vast-interactive-1", session=session_scope)
                if sequence:
                    record.update(version="vast-sequence-1", sequence=sequence)
                if placements is not None:
                    record["placement"] = placements[chosen.address]
                if drill:
                    record.update(version="vast-drill-1", cancel_after=cancel_after,
                                  replaces=sha256(_canonical(prior).encode()).hexdigest() if prior else None)
                if avoid:
                    record.update(avoided=sha256(_canonical(avoid).encode()).hexdigest())
                token = sha256(_canonical(record).encode()).hexdigest()
                if approval is None:
                    _private_write(plan, record)
                    _private_write(folder / "scope.json", dict(job=doc["id"], account_id=config["account_id"],
                                                              bucket_name=config["bucket_name"]))
                    # Informational only. The approval already binds the job and sequence timing.
                    timing = {} if session is None else dict(session=session_scope)
                    if sequence:
                        remaining = opts["max_seconds"] - opts["provision_seconds"] - sequence["projected_render_seconds"]
                        timing = dict(planned_closure_seconds=remaining,
                                      closure_warning=("Less than a minute for closure. Recent supervised runs took about "
                                                       "52 seconds after the last frame. Consider a shorter range."
                                                       if remaining < 60 else None))
                    return dict(preview=True, host_pinned=placements is not None, sequence=sequence, cancel_after=cancel_after, **timing,
                                distinct_replacement=bool(prior), excluded_prior_host=bool(avoid),
                                provider="vast", job=doc["id"], frames=doc["frames"], engine=doc["picture"]["engine"],
                                picture_hash=job.picture_hash, approval=token, expires_unix=record["expires"],
                                hourly_usd=record["hourly"], hold_usd=hold/1e6, budget_usd=opts["budget_usd"],
                                max_seconds=opts["max_seconds"], maximum_liability_usd=None,
                                transfer_allowance_gb=dict(inbound=30, outbound=1),
                                notice="Public files. One supervised attempt. No provider deadline or hard bill limit.")
                require(token == approval and clock() < record["expires"], "Listing or trial inputs changed. Preview again")
                # Creating this file consumes the attempt before any upload, including on interruption.
                used.touch(mode=0o600, exist_ok=False)
                consumed = True
                journal.touch(mode=0o600, exist_ok=False)
                with closing(Journal(journal, clock)) as db:
                    key = db.submit(job)
                    db.db.execute("INSERT INTO market_starts(scope_hash,approval) VALUES(?,?)",
                                  (sha256(record["tag"].encode()).hexdigest(), token))
                    store = PrivateStore(client, record["bucket"], job, clock=clock, journal=db)
                    channel_cls = _DrillChannel if cancel_after else Channel
                    channel = channel_cls(job, job_path.parent, folder, store, output_root=folder)
                    if cancel_after:
                        channel.cancel_after = cancel_after
                    end = datetime.fromtimestamp(record["expires"] + opts["max_seconds"], timezone.utc)
                    consent = Approval(key, job.picture_hash, "vast", "ANY", opts["budget_usd"],
                                       end.strftime("%Y-%m-%dT%H:%M:%SZ"))
                    try:
                        client_api = _Trial(api, record, clock)
                        budget = _TrialBudget(db)
                        if session is None:
                            _run_one(client_api, budget, consent, job, chosen, limits, channel, sleep, None)
                        else:
                            from blender_market import allocation

                            channel.recover(dispatch=True)
                            with allocation(client_api, budget, consent, job, chosen, limits, channel,
                                            sleep=sleep, cancel_check=session.check_cancel) as live:
                                session.interact(live, record["hourly"])
                            require(db.db.execute("SELECT state FROM workers").fetchone()[0] == "CLOSED",
                                    "Session closure unconfirmed")
                            db.cancel(key)  # Reservation only. Interactive previews never finish batch frames.
                    except BaseException:
                        if session is None:
                            closed_failure = db.fail_closed_trial(key)
                        else:
                            db.cancel(key)
                            closed_failure = db.db.execute(
                                "SELECT count(*) FROM workers WHERE state='CLOSED' AND handle IS NOT NULL"
                            ).fetchone()[0] == 1
                        raise
                    if db.row(key)["state"] == "COMPLETED":
                        channel.queue.outputs.sequence(db, folder / "frames")
                    result = report(db, key)
                    if session is not None:
                        result.update(session_closed=True, session_images=session.count,
                                      reservation_state=result["state"], state="CLOSED")
                    result.update(preview=False, pending_storage_buckets=len(db.outstanding_buckets(key)))
                    return result
    except (Exception, KeyboardInterrupt) as error:
        if closed_failure:
            raise Refused("Render failed after a recorded worker closure. Check inventory, "
                          "report, transfers and charges before any new plan.") from None
        if consumed:
            raise Refused("Attempt consumed. Check Vast inventory now, then state.sqlite and R2. "
                          "A lost reply can leave a billing instance. Do not retry.") from None
        if isinstance(error, Refused):
            raise
        raise Refused("Vast trial stopped before dispatch. Check inputs, both accounts and R2 configuration") from None
