"""A supervised interactive Cycles worker using the existing one-use Vast trial."""
from contextlib import contextmanager
import hashlib
import math
from pathlib import Path
import re
import secrets
import time
from types import SimpleNamespace

from blender_session import digest, validate
from blender_state import Lease
from blender_storage import _missing_object, validate_png
from blender_vast import require, trial

PROFILES = {"inspect": (640, 2), "draft": (960, 4), "preview": (1280, 12),
            "review": (1920, 32), "review-raw": (1920, 32)}
MAX_DRAWS = 48
MAX_BYTES = 16 * 1024**2
DEVICE = "CUDA configured: NVIDIA GeForce RTX 4090"


def start_session(args, folder, files, info, deadline, interact):
    require(args.public and args.vast_job and args.gpu == "4090", "Use --public --vast-job JOB with one 4090")
    require(not any(value is not None for value in (args.image, args.budget_usd, args.project_budget_usd,
                                                    args.max_hourly_usd)) and not args.temporary_key,
            "Set Vast image and cost limits in the prepared job")
    require(bool(args.approve_start) == args.supervised == args.authorize_spend,
            "Preview first. To start use --supervised --authorize-spend --approve-start DIGEST together")
    session = Session(args, folder, files, info, deadline, interact)
    return trial(args.vast_job, folder / "vast", args.approve_start, session=session)


class Session:
    def __init__(self, args, folder, files, info, deadline, interact):
        self.args, self.folder, self.files = args, folder, files
        self.local, self.deadline, self.loop = info, deadline, interact
        self.count = 0

    def scope(self, job, path, folder):
        doc = job.to_dict()
        opts, inputs, picture = doc["execution"], doc["inputs"], doc["picture"]
        require(self.args.scene.resolve() == (path.parent / inputs["blend"]).resolve()
                and self.files == inputs["files"], "Session scene and files must match the prepared job")
        require(picture["engine"] == "CYCLES" and picture["depth"] == 8 and not picture["alpha"]
                and picture["scale"] == 100, "Use an opaque 8-bit Cycles job at full scale")
        require(self.args.max_seconds == opts["max_seconds"] and 0 < self.args.idle_timeout <= opts["max_seconds"],
                "Match --max-seconds to the job and keep --idle-timeout within that limit")
        self.doc = doc
        return dict(kind="interactive-cycles", idle_seconds=self.args.idle_timeout,
                    modes=list(PROFILES), max_draws=MAX_DRAWS, max_bytes_per_draw=MAX_BYTES,
                    controller=digest(Path(__file__)), client=digest(Path(__file__).with_name("blender_session.py")))

    def interact(self, channel, hourly):
        self.channel = channel
        self.provider = SimpleNamespace(hourly=hourly)
        self.hello()
        self.loop(self)

    def check_cancel(self):
        if (self.folder / "cancel").exists() or time.monotonic() >= self.deadline:
            raise InterruptedError("Vast session cancelled or deadline reached")

    def check(self):
        self.check_cancel()
        if self.channel.watchdog.poll() is not None or self.channel.db.clock() >= self.channel.end - 10:
            raise InterruptedError("Vast session cancelled, guard stopped or deadline reached")

    def restart(self):
        raise ValueError("Restore without --restart. A new Vast worker needs a new approval")

    def validate_request(self, interval, mode):
        if mode not in PROFILES or any(n not in self.doc["frames"] for n in interval):
            raise ValueError("Use a preview profile and only approved session frames")
        if self.count + len(interval) > MAX_DRAWS:
            raise ValueError("Session draw limit reached")

    @contextmanager
    def slot(self, frame):
        ch = self.channel
        lease = Lease(ch.key, frame, "studio", secrets.token_hex(16))
        ch.store.revoke(lease)  # Durable expiry record before signing a conditional PUT.
        try:
            yield ch.store._attempt_key(lease.token)
        finally:
            ch.store.revoke(lease)

    def send(self, request, token, stop, **options):
        ch = self.channel
        self.check()
        with self.slot(request["frame"]) as key:
            ch._write(ch.task, dict(request=request, token=token, **options,
                                    reply=ch._sign("put_object", key, ContentLength=512, IfNoneMatch="*")))
            while True:
                self.check()
                if time.monotonic() >= stop:
                    raise TimeoutError("Missing worker declaration")
                meta = ch._read(key)
                if meta is not None:
                    return meta
                time.sleep(0.5)

    def hello(self):
        start = time.monotonic()
        token = secrets.token_hex(16)
        msg = self.send(dict(frame=self.doc["frames"][0]), token, start + 120, studio="hello")
        if (msg.get("token") != token or msg.get("device") != DEVICE or msg.get("blender") != self.local["blender"]
                or msg.get("build") != self.local["build"] or type(msg.get("pid")) is not int or msg["pid"] <= 0
                or not re.fullmatch("[a-f0-9]{32}", msg.get("session", ""))):
            raise ValueError("Unexpected remote device or build")
        self.identity = msg["session"], msg["pid"]
        self.info = dict(self.local, device=DEVICE, pid=msg["pid"], startup_s=time.monotonic() - start,
                         allowed_frames=self.doc["frames"], modes=list(PROFILES), max_draws=MAX_DRAWS)
        for field in ("machine", "thread_limit", "peak_mib"):
            self.info.pop(field, None)

    def render(self, request):
        self.validate_request([request["frame"]], request["mode"])
        validate(request["edits"])
        self.stage = "request"
        try:
            return self._render(request)
        except Exception as exc:
            code = "timeout" if isinstance(exc, TimeoutError) else (
                "invalid reply" if isinstance(exc, (ValueError, KeyError, TypeError)) else
                "interrupted" if isinstance(exc, InterruptedError) else "transfer error")
            raise InterruptedError(f"Vast render stopped during {self.stage} ({code}). Verify cleanup") from None

    def _render(self, request):
        ch = self.channel
        start = time.monotonic()
        stop = start + self.doc["execution"]["lease_seconds"]
        frame = request["frame"]
        picture = self.doc["picture"]
        camera = next(s["camera"] for s in picture["shots"] if s["frames"][0] <= frame <= s["frames"][1])
        token = secrets.token_hex(16)
        meta = self.send(request, token, stop, studio="draw", camera=camera)
        width, samples = PROFILES[request["mode"]]
        x, y = picture["resolution"]
        size = [width, round(width * y / x)]
        self.stage = "device and frame checks"
        self.validate_result(meta, frame, size, samples)
        self.stage = "PNG transfer"
        with self.slot(frame) as key:
            self.check()
            ch._write(ch.task, dict(token=token, output=ch._sign(
                "put_object", key, ContentLength=meta["size"], IfNoneMatch="*")))
            while True:
                self.check()
                if time.monotonic() >= stop:
                    raise TimeoutError("Missing PNG")
                try:
                    body = ch.client.get_object(**ch._target(key))["Body"]
                    break
                except Exception as exc:
                    if not _missing_object(exc):
                        raise
                    time.sleep(0.5)
            try:
                raw = body.read(meta["size"] + 1)
            finally:
                body.close()
        if len(raw) != meta["size"] or hashlib.sha256(raw).hexdigest() != meta["sha"]:
            raise ValueError("Transfer mismatch")
        path = self.folder / (token + ".png")
        pending = path.with_suffix(".part")
        with pending.open("xb") as stream:
            try:
                stream.write(raw)
                stream.flush()
                validate_png(pending, dict(picture, resolution=size))
                self.check()
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)
        self.count += 1
        elapsed = time.monotonic() - start
        return dict(**request, path=str(path), camera=camera, engine="CYCLES", resolution=meta["resolution"],
                    samples=samples, peak_mib=meta["peak_mib"], render_s=meta["render_s"], pid=meta["pid"],
                    latency_s=elapsed, overhead_s=elapsed - meta["render_s"], retries=0,
                    estimated_usd=elapsed * self.provider.hourly / 3600, ordinal=self.count,
                    gpu_contexts=["Blender"] if meta["context"] else [], monitor=meta["monitor"],
                    observation=meta["observation"], peak_sm=meta["peak_sm"], card_sm=meta["card_sm"])

    def validate_result(self, meta, frame, size, samples):
        if (type(meta["frame"]) is not int or meta["frame"] != frame
                or (meta["session"], meta["pid"]) != self.identity or type(meta["pid"]) is not int
                or type(meta["ordinal"]) is not int or meta["ordinal"] != self.count + 1
                or meta["resolution"] != [*size, 100] or meta["samples"] != samples
                or type(meta["size"]) is not int or not 1 <= meta["size"] <= MAX_BYTES
                or not re.fullmatch("[0-9a-f]{64}", meta["sha"]) or type(meta["context"]) is not bool):
            raise ValueError("Unexpected session result")
        for value in (meta["render_s"], meta["peak_mib"]):
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError("Invalid metrics")
        for value in (meta["peak_sm"], meta["card_sm"]):
            if value is not None and (type(value) is not int or not 0 <= value <= 100):
                raise ValueError("Invalid GPU activity")
        if (meta["monitor"] not in ("unavailable", "partial", "complete")
                or meta["observation"] not in ("sampled", "no_percentage", "no_blender", "pid_mismatch", "unavailable")
                or (meta["observation"] == "sampled") != (meta["peak_sm"] is not None)
                or (meta["monitor"] == "unavailable") != (meta["observation"] == "unavailable")):
            raise ValueError("Invalid monitor result")
