"""Outbound-only Blender process for the pinned Linux marketplace image."""

import base64
import functools
import hashlib
import http.client
import json
import os
import secrets
import shutil
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from contextlib import contextmanager, nullcontext

import certifi
from frame_upload import upload


def compute_sample(output, pid):
    """Summarise the matching process without retaining other process details."""
    values = []
    blender = matched = False
    for line in output.splitlines():
        fields = line.split()
        if (len(fields) < 5 or not fields[0].isdigit() or fields[2] not in ("C", "C+G")
                or fields[-1].lower() != "blender"):
            continue
        blender = True
        if fields[1] != str(pid):
            continue
        matched = True
        if fields[3].isascii() and fields[3].isdigit() and len(fields[3]) <= 3 and int(fields[3]) <= 100:
            values.append(int(fields[3]))
    if values:
        return "sampled", max(values)
    if matched:
        return "no_percentage", None
    return ("pid_mismatch" if blender else "no_blender"), None


def card_peak(output):
    """dmon -s u columns start with GPU index, SM percentage, memory percentage."""
    values = []
    for line in output.splitlines():
        fields = line.split()
        if (len(fields) >= 3 and fields[0] == "0" and fields[1].isascii() and fields[1].isdigit()
                and len(fields[1]) <= 3 and int(fields[1]) <= 100):
            values.append(int(fields[1]))
    return max(values, default=None)


@contextmanager
def _monitor(command, env):
    sample = {}
    try:
        monitor = subprocess.Popen(
            ["nvidia-smi", command, "-s", "u", "-c", "3"], env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, errors="replace",
        )
    except OSError:
        yield sample
        return
    try:
        yield sample
    finally:
        try:
            try:
                output, _ = monitor.communicate(timeout=0.25)
                if monitor.returncode == 0:
                    sample.update(status="complete", output=output)
            except subprocess.TimeoutExpired:
                monitor.kill()
                output, _ = monitor.communicate(timeout=2)
                sample.update(status="partial", output=output)
        except (OSError, subprocess.TimeoutExpired):
            pass


@contextmanager
def warm_monitor(pid, env, *, card=False):
    """Only store a percentage for Blender with matching PID. Card activity is separate."""
    evidence = dict(monitor="unavailable", observation="unavailable", peak_sm=None)
    with _monitor("pmon", env) as process, (_monitor("dmon", env) if card else nullcontext()) as device:
        yield evidence
    if process:
        reason, peak = compute_sample(process["output"], pid)
        evidence.update(monitor=process["status"], observation=reason, peak_sm=peak)
    if card:
        evidence["card_sm"] = card_peak(device["output"]) if device else None


def warm_evidence(info, result, session, ordinal):
    """Report only bounded process evidence for the supervised edit diagnostic."""
    if (result.get("engine") != "CYCLES" or not isinstance(result.get("camera"), str) or len(result["camera"]) > 63
            or result.get("resolution") != [1280, 720, 100] or result.get("samples") != 12
            or type(info.get("pid")) is not int or info["pid"] <= 0 or result.get("pid") != info["pid"]):
        raise ValueError("Unexpected warm worker result")
    return dict(session=session, ordinal=ordinal, pid=info["pid"], camera=result["camera"],
                render_s=result["render_s"], context=bool(result.get("gpu_contexts")))


def run(*, single_deadline=None):
    context = ssl.create_default_context(cafile=certifi.where())
    connect = functools.partial(http.client.HTTPSConnection, context=context)
    deadline = time.monotonic() + int(os.environ["CR_SECONDS"])

    if single_deadline is not None:
        deadline = min(deadline, single_deadline)

    def read(url):
        for attempt in range(3):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                with urllib.request.urlopen(url, context=context, timeout=min(remaining, 15)) as response:
                    return json.loads(response.read(4 * 1024**2))
            except urllib.error.HTTPError as error:
                if error.code not in (408, 429, 500, 502, 503, 504):
                    raise OSError("Task read rejected") from None
            except (OSError, http.client.HTTPException) as error:
                if isinstance(getattr(error, "reason", error), ssl.SSLCertVerificationError):
                    raise OSError("Task TLS verification failed") from None
            if attempt < 2:
                time.sleep(min(2**attempt, max(0, deadline - time.monotonic())))
        raise TimeoutError("Task read unavailable")

    def wait_for(predicate):
        while time.monotonic() < deadline:
            message = read(os.environ["CR_TASK"])
            if predicate(message):
                return message
            time.sleep(1)
        raise TimeoutError()

    @contextmanager
    def report_failure():
        # Reuse the current conditional metadata grant. Never send exception text.
        try:
            yield
        except Exception:
            if stage and os.environ.get("CR_REPORT_STAGE") == "1":
                try:
                    current = task
                    stop = min(deadline, time.monotonic() + 30)
                    while current is None and time.monotonic() < stop:
                        message = read(os.environ["CR_TASK"])
                        if message.get("request"):
                            current = message
                        else:
                            time.sleep(1)
                    if current is not None:
                        data = dict(frame=current["request"]["frame"], failure=stage)
                        upload(current["reply"], json.dumps(data).encode().ljust(512), stop, connect=connect)
                except Exception:
                    pass  # The controller still owns the original lease timeout.
            raise

    task = None
    stage = "inputs"
    with report_failure(), tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        spec = read(os.environ["CR_INPUTS"])
        for name, item in spec["files"].items():
            path = root / name
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Invalid asset path")
            path.parent.mkdir(parents=True, exist_ok=True)
            with (
                urllib.request.urlopen(item["url"], context=context, timeout=20) as response,
                path.open("xb") as target,
            ):
                shutil.copyfileobj(response, target)
            with path.open("rb") as stream:
                checksum = hashlib.sha256()
                for block in iter(lambda: stream.read(1024**2), b""):
                    checksum.update(block)
                if checksum.hexdigest() != item["sha"]:
                    raise ValueError("Asset digest mismatch")
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            in {
                "HOME",
                "PATH",
                "LD_LIBRARY_PATH",
                "CUDA_VISIBLE_DEVICES",
                "NVIDIA_VISIBLE_DEVICES",
                "NVIDIA_DRIVER_CAPABILITIES",
            }
        }
        env["LD_LIBRARY_PATH"] = env.get("LD_LIBRARY_PATH", "") + ":/usr/lib/wsl/lib"
        cmd = [
            "/opt/blender/blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            str(root / spec["blend"]),
            "--python-exit-code",
            "1",
            "-P",
            str(Path(__file__).with_name("session_worker.py").resolve()),
            "--",
            "cuda",
        ]
        stage = "startup"
        with subprocess.Popen(
            cmd,
            cwd=root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process:

            def receive():
                for line in process.stdout:
                    if line.startswith(b"STUDIO "):
                        result = json.loads(line[7:])
                        if "error" in result:
                            raise ValueError("Blender rejected request")
                        return result
                raise RuntimeError("Blender exited")

            try:
                info = receive()
                stage = "device"
                if (
                    info["device"] != "CUDA configured: NVIDIA GeForce RTX 4090"
                    or info["build"] != spec["build"]
                    or info["blender"] != spec["version"]
                ):
                    raise ValueError("Unexpected device or build")
                session = secrets.token_hex(16)
                ordinal = 0
                previous = None
                while True:
                    stage = None
                    task = wait_for(lambda m, sent=previous: m.get("request") and m["token"] != sent)
                    previous = task["token"]
                    stage = "render"
                    studio = task.get("studio")
                    if studio == "hello":
                        hello = dict(token=previous, session=session, pid=info["pid"], device=info["device"],
                                     build=info["build"], blender=info["blender"])
                        upload(task["reply"], json.dumps(hello).encode().ljust(512), deadline, connect=connect)
                        continue
                    probe = task.get("warm_probe")
                    monitor = warm_monitor(info["pid"], env, card=True) if studio else (
                        warm_monitor(info["pid"], env) if probe else nullcontext())
                    with monitor as activity:
                        process.stdin.write(json.dumps(task["request"]).encode() + b"\n")
                        process.stdin.flush()
                        result = receive()
                    ordinal += 1
                    data = base64.b64decode(result["image"], validate=True)
                    meta = {
                        "frame": task["request"]["frame"],
                        "sha": hashlib.sha256(data).hexdigest(),
                        "size": len(data),
                    }
                    if studio:
                        stage = "device"
                        if (result["pid"] != info["pid"] or result["engine"] != "CYCLES"
                                or result["camera"] != task["camera"]):
                            raise ValueError("Unexpected session output")
                        meta.update(session=session, ordinal=ordinal, pid=result["pid"],
                                    render_s=round(result["render_s"], 4), peak_mib=result["peak_mib"],
                                    samples=result["samples"], resolution=result["resolution"],
                                    context=bool(result.get("gpu_contexts")), **activity)
                    if probe:
                        stage = "device"
                        meta["warm"] = {**warm_evidence(info, result, session, ordinal), **activity}
                    if task["request"].get("settings", {}).get("engine") == "BLENDER_EEVEE":
                        stage = "device"
                        if result.get("engine") != "BLENDER_EEVEE" or not isinstance(result.get("graphics"), dict):
                            raise ValueError("Missing EEVEE device declaration")
                        meta.update(engine=result["engine"], graphics=result["graphics"])
                    if len(json.dumps(meta).encode()) > 512:
                        raise ValueError("Oversized device declaration")
                    stage = None
                    upload(
                        task["reply"],
                        json.dumps(meta).encode().ljust(512),
                        deadline,
                        connect=connect,
                    )
                    grant = wait_for(lambda m, sent=previous: m.get("output") and m["token"] == sent)
                    upload(grant["output"], data, deadline, connect=connect)
                    if single_deadline is not None:
                        return
            finally:
                process.kill()
