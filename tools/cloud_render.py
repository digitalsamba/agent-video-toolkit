#!/usr/bin/env python3
"""Draw a Blender film on a rented graphics card, and get the film back.

    uv run tools/cloud_render.py --providers                         # check Salad and Vast without a scene
    uv run tools/cloud_render.py scene.blend --provider auto --budget-usd 1    # compare live prices only
    uv run tools/cloud_render.py scene.blend --provider runpod --budget-usd 1   # preview one provider
    uv run tools/cloud_render.py --running                             # is anything still costing money?

For a toolkit shot spec use `blender_render.py render spec.json --cloud runpod --budget-usd 1`, which adds the sound.
Run the same command again after a stop: finished frames are kept. The guide is docs/cloud-render.md."""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import io
import json
import math
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
WORKER = ROOT / "lib/blender"
IMAGE_BLENDER = (5, 3)  # what the pinned image holds
LONGEST = 4 * 3600
SILENCE = 180  # seconds without a word from the other end before giving up
PER_FRAME = {"eevee": (0.4, 3.0), "cycles": (1.3, 9.0)}  # seconds at 1080p on an RTX 4090, from docs/cloud-render.md
START = {"runpod": (45, 300), "salad": (120, 600)}       # seconds before the first frame
SALAD_CPU, SALAD_MEMORY = 4, 16384
SALAD_ALLOCATION = ("Stock does not reserve a GPU. Allocation can exceed the startup estimate or time out. "
                    "Compare a timed local frame before renting for a short clip.")
BOOT = """import certifi,hashlib,io,os,ssl,sys,urllib.request,zipfile
c=ssl.create_default_context(cafile=certifi.where())
d=urllib.request.urlopen(os.environ['CR_CODE'],context=c,timeout=60).read()
assert hashlib.sha256(d).hexdigest()==os.environ['CR_SHA']
os.makedirs('/tmp/cloud',exist_ok=True)
zipfile.ZipFile(io.BytesIO(d)).extractall('/tmp/cloud')
sys.path.insert(0,'/tmp/cloud')
import cloud_worker
cloud_worker.run(os.environ['CR_PLAN'])"""


class Stop(Exception):
    """Something the person can act on. Printed as it is, without a traceback."""


class NoCard(Exception):
    """Nothing was rented because nothing was free. The only case that is ever tried again."""


def say(*words):
    print(*words, flush=True)


def stop_on_signals():
    """Closing the terminal or killing the job ends it like Ctrl-C does, so the machines are deleted."""
    def stop(*_):
        raise KeyboardInterrupt
    for number in (signal.SIGTERM, getattr(signal, "SIGHUP", None)):
        if number is not None:
            signal.signal(number, stop)


def check_clock(url: str):
    """The stop time is a time of day. If this computer's clock is wrong, the machine would stop late, or tomorrow."""
    import requests
    try:
        there = parsedate_to_datetime(requests.get(url, timeout=10, allow_redirects=False).headers["Date"]).timestamp()
    except (requests.RequestException, KeyError, ValueError, TypeError):
        raise Stop("Could not compare this computer's clock with the service's, so nothing was rented. Try again") from None
    if abs(there - time.time()) > 90:
        raise Stop(f"This computer's clock is {abs(there - time.time()):.0f} s wrong. Correct it first: the machine's stop "
                   "time depends on it. Nothing was rented")


# ---------------------------------------------------------------- the scene

def pack(scene: Path, work: Path, *, size=None, samples=None, frames=None) -> dict:
    """A self-contained copy in `work`, and what is in it. The original file is never changed."""
    from blender_render import find_blender
    work.mkdir(parents=True, exist_ok=True)
    for old in work.glob("movie-*"):
        old.unlink()
    settings = work / "pack.json"
    settings.write_text(json.dumps(dict(out=str(work / "scene.blend"), size=size, samples=samples, frames=frames)))
    done = subprocess.run([find_blender(), "-b", "--factory-startup", "--disable-autoexec", str(scene),
                           "--python-exit-code", "1", "-P", str(WORKER / "cloud_frames.py"), "--", "pack", str(settings)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    line = next((ln for ln in done.stdout.splitlines() if ln.startswith("CLOUD-SCENE ")), None)
    if done.returncode or not line:
        raise Stop(f"Blender could not open or pack {scene}:\n" + "\n".join((done.stdout + done.stderr).splitlines()[-6:]))
    info = json.loads(line.split(" ", 1)[1])
    info["assets"] = sorted(hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in info["assets"] if Path(p).is_file())
    if info["problems"]:
        raise Stop("This scene cannot go to a rented machine yet:\n  - " + "\n  - ".join(info["problems"]))
    if tuple(info["version"]) > IMAGE_BLENDER:
        raise Stop(f"Your Blender is {'.'.join(map(str, info['version']))} and the rented one is 5.3, which may not open "
                   "your file. Save it from Blender 5.3 or older")
    return info


def good(path: Path, size) -> bool:
    """A whole PNG of the right size. Stops at the header for anything else: a stranger's machine may have made it."""
    from PIL import Image
    try:
        with Image.open(path, formats=("PNG",)) as image:
            if list(image.size) != list(size):
                return False
            image.load()
            return True
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False


def keep(work: Path, info: dict, scene: Path, key: str | None = None) -> Path:
    """Where the frames go. A changed scene or setting gets a fresh folder, so old and new frames never mix."""
    mark = hashlib.sha256(json.dumps([key or hashlib.sha256(scene.read_bytes()).hexdigest(), info["size"],
                                      info["samples"], info["engine"], info["version"], info["assets"]]).encode()).hexdigest()[:10]
    folder = work / f"frames-{mark}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def missing(folder: Path, info: dict) -> list[int]:
    return [f for f in range(info["first"], info["last"] + 1) if not good(folder / f"{f:06d}.png", info["size"])]


# ---------------------------------------------------------------- plan

def guess(info, count, rate, provider, machines, per_frame=None):
    """(shortest, longest) minutes and dollars. A guess from other scenes until this one has been timed."""
    scale = max(0.3, info["size"][0] * info["size"][1] / (1920 * 1080))
    low, high = per_frame or [s * scale for s in PER_FRAME[info["engine"]]]
    if info["engine"] == "cycles" and not per_frame:
        low, high = low * max(info["samples"], 16) / 64, high * max(info["samples"], 16) / 64
    a, b = START[provider]
    work = count * low, count * high
    longest_share = math.ceil(count / machines)
    minutes = (a + longest_share * low) / 60, (b + longest_share * high) / 60
    return minutes, ((a * machines + work[0]) * rate / 3600, (b * machines + work[1]) * rate / 3600)


def gpu_workflows():
    """Offline session guide shared with the agent catalogue. No credential lookup."""
    guide = "docs/projects/gpu-providers/USAGE.md"
    return dict(
        guide=guide + "#compare-live-catalogues",
        policy="These commands only preview. Keep named providers fixed. Confirm asset permissions, cost and scope before rental.",
        blender=dict(
            providers="uv run tools/cloud_render.py --providers",
            blend="uv run tools/cloud_render.py SCENE.blend --provider auto --budget-usd USD",
            spec="uv run tools/blender_render.py render SPEC.json --cloud auto --budget-usd USD",
            comparison="Read route and next_step first. Only use recommendation.replace_provider_options for a recommended rental preview.",
            routing=dict(guide=guide + "#choose-a-blender-route", local="--local-frame-seconds SECONDS",
                         trial="--supervised-trial --public --independent",
                         scope="Use one hint with auto previews only. No rental or transfer."),
            salad=dict(workload="Public Cycles films with independent frames",
                       flags=["--public", "--independent", "--priority", "high"],
                       stock_wait="Optional --salad-wait-seconds 600 for direct starts with explicit approval. Never retries creation.",
                       film_check=guide + "#check-a-silent-film",
                       requires="Confirm every packed file may be shared before adding these flags to the film preview. Keep the quoted worker count and rate ceiling. Requires R2."),
            vast=dict(workload="Supervised public independent Cycles and EEVEE trials",
                      samples="1 to 3 frames", sequence="4 to 48 consecutive frames with measured timing",
                      prepare="uv run tools/blender_render.py batch prepare SPEC.json --engine cycles --config CONFIG.json --out JOB_DIR",
                      eevee_prepare="uv run tools/blender_render.py batch prepare SPEC.json --engine eevee --config CONFIG.json --out JOB_DIR",
                      eevee_guide=guide + "#supervised-vast-eevee",
                      sample_preview="uv run tools/blender_render.py batch vast JOB_DIR/job.json --run RUN_DIR",
                      sequence_preview="uv run tools/blender_render.py batch vast JOB_DIR/job.json --run RUN_DIR --frame-seconds SECONDS",
                      repeat_guide=guide + "#compare-two-complete-vast-runs",
                      repeat_config="examples/gpu-planning/vast-repeat.json",
                      kitchen_test=dict(outcome="sample_passed", previous_outcome="sample_timeout", range_attempted=True,
                                        frames=[430, 443, 455], slowest_lease_rounded_up_s=14,
                                        range_preview_s_per_frame=15, range_outcome="passed", range_frames=26,
                                        range_hosts=1, range_mean_lease_s=10.285, range_slowest_lease_s=10.878,
                                        evidence="docs/blender/discoveries/marketplace-qualification.md#kitchen-cycles-range"),
                      interactive=dict(guide=guide + "#interactive-vast-cycles",
                                       evidence="docs/blender/discoveries/marketplace-qualification.md#interactive-vast-session",
                                       scene="Kitchen", verified_draws=5, client_reconnected=True,
                                       gpu_activity_observed=True, production_verified=False,
                                       preview="uv run tools/blender_session.py --session NAME start SCENE.blend --cloud vast --public --vast-job JOB.json --max-seconds 600 --idle-timeout 90",
                                       requires="Public Cycles previews only. Match the job duration. Fresh approval and supervised cleanup required."),
                      warm_test=dict(scene="Kitchen", edits=3, client_reconnected=True,
                                     controller_restarted=False, baseline_restored=True,
                                     acceleration_verified=False, production_verified=False,
                                     evidence="docs/blender/discoveries/marketplace-qualification.md#live-warm-cycles"),
                      eevee_test=dict(hosts=2, verified_draws=52, backend="VULKAN", production_verified=False,
                                      frames_per_host=26, resolution=[960, 540], samples=16,
                                      scene="Kitchen", cross_host_verified=True, transport="diagnostic",
                                      supervised_batch=dict(hosts=1, frames=26, backend="VULKAN",
                                                            mean_lease_s=4.159, slowest_lease_s=9.413,
                                                            live_resume_verified=True, planned_cancel_only=True,
                                                            unexpected_failure_verified=False,
                                                            replacement=dict(cancel_after=13, missing_frames=13,
                                                                             distinct_hosts=2, after_closure_first_s=60.87,
                                                                             after_closure_last_s=108.16,
                                                                             guide=guide + "#rehearse-eevee-replacement",
                                                                             evidence="docs/blender/discoveries/marketplace-qualification.md#live-eevee-replacement")),
                                      evidence="docs/blender/discoveries/marketplace-qualification.md#integrated-eevee-batch"),
                      sequence_evidence="docs/blender/discoveries/marketplace-qualification.md#live-paired-sequence",
                      paired_test=dict(scene="Disk Panic", frames=24, distinct_hosts=2, gpu="RTX 4090",
                                       samples=64, resolution=[1920, 1080], measured_utc="2027-01-02",
                                       blender="5.3.0", backend="CUDA", denoiser="OPENIMAGEDENOISE",
                                       mean_seconds_per_frame_including_transfers=[9.79, 11.42],
                                       slowest_lease_seconds=12.787,
                                       scope="Supervised public Cycles only. The length flag compares frame counts only. Measure each new scene separately."),
                      sequence_examples=["examples/gpu-planning/vast-sequence.json", "examples/gpu-planning/vast-cut.json"],
                      requires="Review the exact frames and limits in CONFIG.json. Use fresh directories and measured whole seconds per frame.",
                      guide=guide + "#supervised-vast-cycles-trial", sequence_guide=guide + "#short-vast-sequences"),
            private_or_eevee="Local or approved RunPod Secure",
            interactive="docs/blender-cloud-studio.md"),
        unreal=dict(providers="uv run tools/unreal_cloud.py providers", supported=["local", "runpod-secure"],
                    guide="docs/unreal-cloud-studio.md",
                    reason="Vast passed public Vulkan only. Salad failed hardware Vulkan. Neither can host the editor here."),
    )


def staging_configured():
    """Local configuration only. No bucket request or secret in the report."""
    try:
        from file_transfer import get_r2_client
        client, config = get_r2_client()
        if client is None:
            return False
        from contextlib import closing
        with closing(client):
            return bool(config["bucket_name"])
    except Exception:
        return False


def provider_report():
    from blender_preflight import check, check_recovery
    salad = check("salad", live=True, cpu=SALAD_CPU)
    if salad["ok"]:
        salad["high_priority_workers"] = min(10, salad["tiers"]["high"]["available"],
                                             max(0, salad["replica_quota"] - salad["replicas_used"]))
    return dict(preview_only=True, workflows=gpu_workflows(), salad=salad,
                vast=check("vast", live=True), vast_recovery_configured=check_recovery("vast")["ok"],
                r2_client_configured=staging_configured(),
                next_step="Use the scene preview for price and suitability. Local settings do not prove bucket access or recovery.")


def film_route(result, choices, local_frame_seconds):
    """Select a next action, never a launch. Compare only unfinished frames."""
    frames = result["remaining"]
    local = None if local_frame_seconds is None else frames * local_frame_seconds
    if local is not None and not math.isfinite(local):
        raise Stop("Invalid local render duration")
    result["local"] = dict(frame_seconds=local_frame_seconds, render_seconds=local)
    result["ranking"] = ("With local timing, any projected time saving qualifies a rental for review. Local wins ties. "
                         "Then rank by slow-case GPU cost and duration.")
    ranked = sorted(choices, key=lambda row: (row["estimated_usd"][1], row["minutes"][1]))
    faster = [row for row in ranked if local is None or row["minutes"][1] * 60 < local]
    if not ranked:
        result.update(route="local", next_step="No recommended rental. Report provider reasons and check local rendering.")
    elif not faster:
        result.update(route="local", next_step="Render locally. No eligible slow-case cloud estimate beats the measured local projection.")
    else:
        best = faster[0]
        startup = START[best["provider"]][1]
        # Compare startup with serial GPU work so extra parallelism cannot make a long film look short.
        work = (best["minutes"][1] * 60 - startup) * best["machines"]
        if local is None and (frames <= 48 or work <= startup):
            result.update(route="measure_local", next_step=(
                "Time representative local frames at matching settings. Repeat this preview with --local-frame-seconds "
                "before recommending a rental for a short or startup-heavy job."))
        else:
            note = ("Local time is unknown. This ranks rentals only. " if local is None else
                    "Review the projected time saving against cost and allocation risk. Remove --local-frame-seconds. ")
            result.update(route=best["provider"], recommendation=best, next_step=note + (
                "Keep the scene, budget, range and render settings. Replace provider options with "
                "recommendation.replace_provider_options and preview again without --rent."))
    return result


def compare_film(info, frames, budget, public, machines, priority, provider, independent=False, *, consecutive=False,
                 local_frame_seconds=None, supervised_trial=False):
    """Live catalogue advice only. Do not construct a rental or a saved approval."""
    from blender_preflight import check
    result = dict(workload=info["engine"], remaining=frames, budget_usd=budget, preview_only=True,
                  recommendation=None, estimates="GPU time including startup. Transfer and retries are extra")
    vast = check("vast", live=True)
    result["vast"] = dict(catalogue=vast, eligible=False,
                          reason="Vast supports separate supervised public samples and short sequences",
                          evidence="docs/projects/gpu-providers/HANDOFF.md#live-supervised-cycles-command")
    eevee = info["engine"] == "eevee"
    if eevee:
        result["vast"]["evidence"] = gpu_workflows()["blender"]["vast"]["eevee_test"]["evidence"]
    if info["engine"] not in ("cycles", "eevee"):
        blocked = "Use Cycles or EEVEE for a supervised trial."
    elif not public or not independent:
        blocked = "Vast requires public sharing permission for all assets and independent frames."
    elif machines not in (None, 1):
        blocked = "The supervised Vast trial uses one worker."
    elif not vast["ok"]:
        blocked = "Vast catalogue unavailable. Check the missing settings or catalogue error."
    elif not 1 <= frames <= 48 or (frames > 3 and not consecutive):
        blocked = "Use 1 to 3 samples or 4 to 48 consecutive frames for a supervised Vast trial."
    elif frames > 3 and (info.get("alpha") or math.prod(info["size"]) > 1920 * 1080):
        blocked = "Vast sequences require opaque frames up to the 1080p pixel count."
    else:
        blocked = None
    trial = provider == "vast" or supervised_trial
    if not blocked:
        from blender_preflight import check_recovery
        if not (vast.get("blender_screen") or {}).get("eligible_shape"):
            blocked = "No matching Vast hardware in this sample. Refresh the catalogue before a trial."
        else:
            try:
                ready = staging_configured() and check_recovery("vast")["ok"]
            except (OSError, ValueError, RuntimeError, KeyError):
                ready = False
            if not ready:
                blocked = "Check R2 and distinct Vast recovery credentials before a trial."
    if blocked:
        result["vast"]["reason"] = blocked
    elif eevee:
        workflow = gpu_workflows()["blender"]["vast"]
        result["vast"]["trial" if frames <= 3 else "sequence"] = dict(
            guide=workflow["eevee_guide"], prepare=workflow["eevee_prepare"],
            supervised_batch=workflow["eevee_test"]["supervised_batch"],
            preview=workflow["sample_preview" if frames <= 3 else "sequence_preview"],
            requires="Check NVIDIA graphics on each frame. Time EEVEE transfers separately before a sequence.",
        )
        if frames > 3:
            result["vast"]["sequence"]["exceeds_tested_length"] = frames > workflow["eevee_test"]["supervised_batch"]["frames"]
    elif frames <= 3:
        result["vast"]["trial"] = dict(
            guide="docs/projects/gpu-providers/USAGE.md#supervised-vast-cycles-trial",
            preview=gpu_workflows()["blender"]["vast"]["sample_preview"],
            requires="Prepare the exact remaining frames as a new job. Review the separate quote. No hard bill limit.",
        )
    else:
        workflow = gpu_workflows()["blender"]["vast"]
        result["vast"]["sequence"] = dict(
            guide=workflow["sequence_guide"],
            evidence=workflow["sequence_evidence"],
            examples=workflow["sequence_examples"],
            repeat_guide=workflow["repeat_guide"],
            repeat_config=workflow["repeat_config"],
            paired_test=workflow["paired_test"],
            kitchen_test=workflow["kitchen_test"],
            exceeds_paired_length=frames > workflow["paired_test"]["frames"],
            exceeds_tested_length=frames > workflow["kitchen_test"]["range_frames"],
            preview=workflow["sequence_preview"],
            requires="Consecutive frames only. Measure time including transfers and review a fresh quote.",
        )
    if trial:
        if blocked:
            result.update(route="blocked", next_step=blocked)
        else:
            result.update(route="vast_preview", next_step=(
                "Preview the separate supervised Vast job for exactly these frames. Review the hold and budget. "
                "The film command cannot start Vast." if frames <= 3 else
                "Measure a representative Vast sample including transfers before previewing the supervised range. "
                "Check the separate hold and budget."))
        return result

    choices = []

    def consider(name, rate, count, reason, flags):
        minutes, cost = guess(info, frames, rate, name, count)
        seconds = min(LONGEST, int(budget / count / rate * 3600))
        if not reason and (seconds < 300 or minutes[1] * 60 > seconds):
            reason = "The slow estimate or minimum lease exceeds the available time"
        row = dict(provider=name, usd_h_each=rate, machines=count, minutes=minutes,
                   estimated_usd=cost, seconds_allowed=seconds, reason=reason)
        if local_frame_seconds is not None:
            row["projected_seconds_saved"] = frames * local_frame_seconds - minutes[1] * 60
        if not reason:
            row["replace_provider_options"] = ["--cloud" if info.get("spec") else "--provider", *flags]
            choices.append(row)
        return row

    salad = check("salad", live=True, cpu=SALAD_CPU)
    result["salad"] = dict(catalogue=salad, allocation_warning=SALAD_ALLOCATION,
                           allocation_evidence="docs/blender/discoveries/marketplace-qualification.md#public-product-shot")
    if info["engine"] != "cycles":
        result["salad"]["reason"] = "EEVEE needs graphics. Salad failed the hardware check"
    elif not public or not independent:
        result["salad"]["reason"] = "Confirm public sharing of the whole pack and independent frames with --public --independent"
    elif not salad["ok"]:
        result["salad"]["reason"] = "Salad catalogue unavailable. Check the missing settings or catalogue error."
    elif not staging_configured():
        result["salad"]["reason"] = "R2 client unavailable. Check boto3 and the private R2 settings."
    else:
        tier = salad["tiers"][priority]
        capacity = min(tier["available"], max(0, salad["replica_quota"] - salad["replicas_used"]))
        requested = machines or max(1, min(10, frames // 30, capacity))
        # Fit startup for every worker. Never change an explicit worker count.
        if machines is None:
            while requested > 1 and guess(info, frames, tier["usd_h"], "salad", requested)[1][1] > budget:
                requested -= 1
        reason = None
        if requested > min(frames, capacity):
            reason = "Insufficient quota, stock or remaining frames for this worker count"
        elif priority != "high":
            reason = "Only high priority passed the recovery trial. Compare with --priority high"
        result["salad"]["priority"] = priority
        result["salad"]["estimate"] = consider("salad", tier["usd_h"], requested, reason,
                                               ["salad", "--public", "--independent", "--priority", priority,
                                                "--machines", str(requested),
                                                "--salad-max-hourly-usd", str(tier["usd_h"])])
    try:
        pod = runpod_rate()
        rate = pod["gpu_usd_h"] + pod["disk_allowance_usd_h"]
        reason = None
        if pod["stock"] not in ("LOW", "MEDIUM", "HIGH"):
            reason = "No confirmed stock"
        elif machines not in (None, 1):
            reason = "RunPod supports one machine"
        result["runpod"] = consider("runpod", rate, 1, reason, ["runpod"])
    except Exception:
        result["runpod"] = dict(reason="Secure quote failed. Check RunPod credentials and availability")
    return film_route(result, choices, local_frame_seconds)


def split(frames: list[int], machines: int) -> list[list[int]]:
    """Give each worker a balanced primary range, then distinct portions of every other range."""
    shares = [frames[i * len(frames) // machines:(i + 1) * len(frames) // machines]
              for i in range(machines)]
    orders = []
    for i, own in enumerate(shares):
        # Split each missing share across helpers, working backwards from its tail.
        # Visit all remaining portions last so even one surviving worker can finish.
        order = own.copy()
        for turn in range(machines - 1):
            for offset in range(1, machines):
                share = shares[(i + offset) % machines]
                lane = (offset - 1 + turn) % (machines - 1)
                order.extend(share[-1 - lane::-(machines - 1)])
        orders.append(order)
    return orders


def summary(info, todo, provider, rate, machines, budget, limit, folder):
    minutes, cost = guess(info, len(todo), rate, provider, machines)
    total = info["last"] - info["first"] + 1
    where = ("RunPod Secure, a data centre: only you can use the machine" if provider == "runpod" else
             "SaladCloud, strangers' gaming PCs: THE OWNER OF EACH ONE CAN READ YOUR FILES")
    say(f"Scene     {total} frames, {info['size'][0]}x{info['size'][1]}, {info['engine'].capitalize()}, "
        f"{info['samples']} samples, {info['fps']:g} frames a second")
    if len(todo) < total:
        say(f"Finished  {total - len(todo)} frames from before, {len(todo)} to go")
    say(f"Machine   {machines} x RTX 4090 at ${rate:.3f} an hour. {where}")
    say(f"Guess     {minutes[0]:.0f} to {minutes[1]:.0f} minutes, ${cost[0]:.2f} to ${cost[1]:.2f}, until real frames are timed")
    if provider == "salad":
        say("NOTE     ", SALAD_ALLOCATION)
    say(f"Limit     ${budget:.2f}: {'each' if machines > 1 else 'the'} machine is told to stop after {limit / 60:.0f} "
        "minutes, by the provider, even if this computer is off")
    say(f"Frames    {folder}")
    if info["engine"] == "cycles" and info["samples"] > 512:
        say(f"WARNING   {info['samples']} samples is a lot (4096 is Blender's default). 64 to 128 is often enough: --samples 64")
    if info.get("sound") and not info.get("spec"):
        say("WARNING   the sound in this .blend is not in the film. Give it with --audio mix.wav")
    if info.get("alpha") and not info.get("spec"):
        say("WARNING   the background is transparent, and an MP4 cannot be. The PNG frames keep it")
    if cost[0] > budget:
        say("WARNING   even the low guess is over the budget. It would stop part way and keep the frames")
    elif cost[1] > budget:
        say("NOTE      if it turns out slow it will not fit the budget. It would stop, keep the frames and say what would do")


class Progress:
    """Counts frames, times them, and stops early when the rest clearly will not fit."""

    def __init__(self, info, todo, rate, limit, machines):
        self.info, self.todo, self.rate, self.limit, self.machines = info, todo, rate, limit, machines
        self.start, self.said, self.first = time.monotonic(), 0, None

    def update(self, got: int, times: list[float]):
        now = time.monotonic() - self.start
        if got and self.first is None:
            self.first = now
            say(f"First frame home after {now:.0f} s")
        if len(times) >= 8:
            warm = sorted(times)[len(times) // 2]
            left = (len(self.todo) - got) * warm / self.machines
            if now + left > self.limit * 1.1 and got < len(self.todo):
                need = (now + left) * 1.2 * self.rate * self.machines / 3600
                raise Stop(f"Frames take {warm:.1f} s, so the rest will not fit the budget. Stopped with {got} new frames "
                           f"kept. Run it again with --budget-usd {math.ceil(need * 10) / 10:.2f} to finish")
            if now - self.said > 20:
                self.said = now
                say(f"  {got}/{len(self.todo)} frames, {warm:.2f} s each on a machine, about {left / 60:.1f} minutes left")


# ---------------------------------------------------------------- RunPod: one private machine, over SSH

def runpod_rate(gpu="4090"):
    import blender_pod
    return blender_pod.inspect_cloud(SimpleNamespace(op="quote", gpu=gpu, max_seconds=600))


def trip(frame_bytes: float) -> int:
    """How many frames to carry at once: about 12 MB, so a slow connection finishes each trip."""
    return max(1, min(20, int(12e6 / frame_bytes)))


def delete_later(ledger: Path, entry: dict, *, sleep=time.sleep, clock=time.monotonic) -> dict:
    """The connection was down when the machine should have been deleted. Keep asking until it is gone."""
    import blender_pod
    from blender_session import lock, write
    say("Could not reach RunPod to delete the machine. Trying for 10 minutes. Leave this running")
    end = clock() + 600
    while True:
        try:
            blender_pod.terminate("pods/" + entry["id"])
            break
        except Exception:  # noqa: BLE001 (whatever went wrong, the machine still has to go)
            if clock() > end:
                return entry
            sleep(10)
    with lock(ledger.parent / "pod.lock"):
        rows = json.loads(ledger.read_text())
        entry = next(e for e in rows if e["name"] == entry["name"])
        elapsed = time.time() - entry["started"]
        entry.update(estimated_usd=entry.get("estimated_usd", 0) * elapsed / max(entry.get("elapsed_s", elapsed), 1),
                     elapsed_s=elapsed, status="terminated")
        write(ledger, rows)
    return entry


def runpod(info, work: Path, folder: Path, todo, budget, limit, rate, *, review=None):
    import blender_channel
    import blender_pod
    sessions = ROOT / "scratch/blender-sessions"
    ledger = sessions / "pod-receipts.json"
    earlier = json.loads(ledger.read_text()) if ledger.exists() else []
    spent = sum(max(e["reserved_usd"], e.get("billed_usd") or 0) for e in earlier)
    place = sessions / ("film-" + uuid.uuid4().hex[:8])
    place.mkdir(parents=True)
    args = SimpleNamespace(op="start", quiet=True, gpu="4090", max_seconds=limit, temporary_key=True, image=blender_channel.IMAGE,
                           authorize_spend=True, provision_timeout=min(420, limit), budget_usd=budget + 0.01,
                           project_budget_usd=spent + budget + 0.01, max_hourly_usd=rate)
    if review:
        args.gpu_review = review
        args.budget_usd = budget
        args.project_budget_usd = spent + budget
    progress, end, times = Progress(info, todo, rate, limit, 1), time.monotonic() + limit, {}
    wanted, home, heard = {f"{f:06d}.png" for f in todo}, set(), time.monotonic()
    try:
        with blender_pod.lease(args, place, {}, end, progress=lambda d: say(f"  {d['stage'].replace('_', ' ')}, {d['elapsed_s']:.0f} s")) as pod:
            # A connection that dies without a word is noticed after two minutes, not at the end of the wait
            dial = [pod.ssh[0], "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=8", *pod.ssh[1:]]
            ssh = lambda command, wait=120, **kw: subprocess.run(dial + [command], capture_output=True, timeout=max(  # noqa: E731
                20, min(wait, end - time.monotonic())), **({"stdin": subprocess.DEVNULL} | kw if "input" not in kw else kw))
            if review:
                review.check_payload(work, WORKER)
            (work / "plan.json").write_text(json.dumps(dict(frames=todo, backends=["OPTIX", "CUDA"])))
            buffer = io.BytesIO()
            import tarfile
            with tarfile.open(fileobj=buffer, mode="w") as tar:
                for path in [work / "scene.blend", work / "plan.json", WORKER / "cloud_frames.py",
                             *(work / n for n in info["files"])]:
                    tar.add(path, path.name)
            sent = time.monotonic()
            if ssh("mkdir -p /tmp/film/frames && tar -xf - -C /tmp/film", wait=600, input=buffer.getvalue()).returncode:
                raise Stop("The scene could not be sent to the machine")
            say(f"Scene sent, {len(buffer.getvalue()) / 1e6:.1f} MB in {time.monotonic() - sent:.0f} s")
            # Every stream is closed, or SSH waits for the whole film before it returns
            ssh("(cd /tmp/film; blender -b --factory-startup --disable-autoexec scene.blend --python-exit-code 1 "
                "-P cloud_frames.py -- draw plan.json frames > log 2>&1; echo CLOUD-EXIT $? >> log) "
                "< /dev/null > /dev/null 2>&1 &")
            heard, batch, full = time.monotonic(), 3, False
            while True:
                if not full:  # with more waiting over there, go straight back for it
                    time.sleep(2)
                if time.monotonic() > end - 45:
                    raise Stop(f"Time is up. {len(home)} new frames kept: run it again to finish")
                # The log first: when it says Blender has ended, the list of frames read after it is complete.
                # The names already sent are remembered on the machine, so each frame crosses once
                try:
                    said = ssh("grep -a -E '^CLOUD-|Error|No graphics|Eevee is' /tmp/film/log; true")
                    reply = ssh("cd /tmp/film/frames && touch ../sent && ls | grep -E '^[0-9]+\\.png$' | grep -vxFf ../sent "
                                f"| head -{batch} > ../now; tar -cf - -T ../now", wait=600)
                    fine = said.returncode == reply.returncode == 0
                except (OSError, subprocess.TimeoutExpired):
                    fine = False
                if not fine:
                    full = False
                    if time.monotonic() - heard > SILENCE:
                        raise Stop(f"Lost touch with the machine. {len(home)} new frames kept: run it again to finish")
                    continue
                heard, log = time.monotonic(), said.stdout.decode(errors="replace")
                full = False
                if reply.stdout:
                    fresh = []
                    with tarfile.open(fileobj=io.BytesIO(reply.stdout)) as tar:
                        for member in tar.getmembers():
                            if member.isfile() and member.name in wanted:
                                part = folder / ("part-" + member.name)
                                part.write_bytes(tar.extractfile(member).read())
                                if good(part, info["size"]):
                                    os.replace(part, folder / member.name)
                                    fresh.append(member.name)
                    if fresh:
                        home.update(fresh)
                        full = len(fresh) == batch
                        batch = trip(len(reply.stdout) / len(fresh))
                        try:
                            ssh("cat >> /tmp/film/sent", input=("\n".join(fresh) + "\n").encode())
                        except (OSError, subprocess.TimeoutExpired):
                            pass  # they are sent once more, which does no harm
                for line in log.splitlines():
                    if line.startswith("CLOUD-FRAME "):
                        item = json.loads(line[12:])
                        times[item["frame"]] = item["s"]
                progress.update(len(home), list(times.values()))
                if len(home) >= len(todo):
                    break
                if "CLOUD-EXIT" in log and not reply.stdout.strip(b"\0"):
                    raise Stop(f"Blender stopped on the rented machine. {len(home)} new frames kept:\n"
                               + "\n".join(log.splitlines()[-6:]))
    except (blender_pod.ProviderError, ValueError) as error:
        rows = json.loads(ledger.read_text())[len(earlier):] if ledger.exists() else []
        # Only a request RunPod turned down outright, or one never sent. Anything after that may have cost money
        turned_down = len(rows) == 1 and blender_pod.rejected(rows[0]) and rows[0].get("http_status") == 400
        if not rows and "Insufficient stock" in str(error) and (now := runpod_rate()["gpu_usd_h"]) > rate:
            raise Stop(f"The price rose to ${now:.2f} an hour just now. Nothing was rented. Run it again to see the new sum") from None
        if turned_down or (not rows and "Insufficient stock" in str(error)):
            raise NoCard from None
        raise
    finally:
        with blender_pod.defer_shutdown():  # a second Ctrl-C waits for this
            for entry in (json.loads(ledger.read_text()) if ledger.exists() else [])[len(earlier):]:
                if entry["status"] == "cleanup required" and entry.get("id"):
                    entry = delete_later(ledger, entry)
                if entry["status"] == "terminated":
                    say(f"Machine deleted, confirmed by RunPod. About ${entry.get('estimated_usd', 0):.3f} "
                        f"for {entry.get('elapsed_s', 0):.0f} s. The bill can take a day")
                elif entry["status"] != "rejected":
                    say(f"CHECK THIS NOW: machine {entry['name']} may still be running. RunPod was told to stop it at "
                        f"{datetime.fromtimestamp(entry['started'] + limit):%H:%M}. Look at the RunPod console and delete it there")
                    if entry["status"] == "pending":
                        say(f"If no such machine is there: uv run tools/blender_session.py resolve {entry['name']} --confirm-no-creation")
    return times


# ---------------------------------------------------------------- SaladCloud: several public machines, through R2

def stop_times(at: float) -> list[dict]:
    """Zero machines at the end time, asked for more than once in case one request is late."""
    found = []
    for offset in (0, 1, 3, 5, 10, 20, 30):
        when = datetime.fromtimestamp(at + 60 * offset, timezone.utc)
        found.append(dict(schedule=f"{when.minute} {when.hour} * * *", replicas=0))
    return found


def salad_rate(api, priority):
    from blender_preflight import _salad
    gpu, tiers, quotas = _salad(api.session, *api.args, details=True, cpu=SALAD_CPU)
    free = max(0, quotas["container_replicas_quota"] - quotas["container_replicas_used"])
    return gpu, tiers[priority]["usd_h"], min(free, tiers[priority]["available"])


def salad_stock(api, priority, machines, ceiling, until):
    """Poll only catalogue reads. The same deadline applies to both checks before staging."""
    final_poll = False
    while True:
        if until is not None and time.monotonic() >= until:
            raise Stop("Salad stock wait expired before upload. Preview again")
        gpu, rate, stock = salad_rate(api, priority)
        if until is None:
            return gpu, rate, stock
        remaining = until - time.monotonic()
        if remaining <= 0:
            raise Stop("Salad stock wait expired before upload. Preview again")
        if rate > ceiling:
            raise Stop("Salad price increased during the stock check. Preview again")
        if stock >= machines:
            return gpu, rate, stock
        if final_poll:
            raise Stop("Insufficient Salad stock before upload. Preview again")
        say(f"Salad has {stock} of {machines} workers available. Waiting before upload")
        # Leave time for the last catalogue read rather than sleeping through the deadline.
        final_poll = remaining <= 40
        time.sleep(remaining / 2 if final_poll else 20)


def _remove_group(api, name, handle, deleting, save):
    """Return true only for absence. A name can be reused after a deletion."""
    current = api.find(name)
    if current is None:
        return name in deleting
    if current[0] != handle:
        return False
    if name not in deleting:
        deleting.append(name)
        save()
    api._call("DELETE", "/" + name, missing=True)
    return False


def salad_delete(api, receipts, *, sleep=None, intent=None, record=None):
    """Match the receipt or recover a lost POST by exact group and per-launch nonce."""
    from blender_pod import defer_shutdown
    from blender_session import write

    def save():
        if record:
            write(record, intent)

    deleted = intent["deleting"] if intent else []
    absent = dict.fromkeys(receipts, 0)
    with defer_shutdown():
        for _ in range(12):
            for name, handle in receipts.items():
                if absent[name] >= 3:
                    continue
                try:
                    if not handle:
                        if not intent:
                            continue
                        group = api._call("GET", "/" + name, missing=True)
                        if not group or group.get("name") != name:
                            continue
                        nonce = group["container"]["environment_variables"].get("CR_RECEIPT")
                        handle = group.get("id")
                        if (not nonce or nonce != intent["nonces"][name] or not isinstance(handle, str)
                                or not handle or handle in receipts.values()):
                            continue
                        receipts[name] = handle
                        save()
                    gone = _remove_group(api, name, handle, deleted, save)
                    absent[name] = absent[name] + 1 if gone else 0
                except Exception:
                    absent[name] = 0
            if all(seen >= 3 for seen in absent.values()):
                break
            (sleep or time.sleep)(3)
    return [n for n, seen in absent.items() if seen < 3]


def archive_absent_salad(api, record, intent):
    """Reconcile a manually reviewed, expired run without issuing any provider mutations."""
    end = intent.get("ends")
    receipts = intent["receipts"]
    if (type(end) not in (int, float) or not math.isfinite(end) or end <= 0 or time.time() < end + 1800
            or any(v is not None and (not isinstance(v, str) or not v) for v in receipts.values())):
        raise Stop("Check the original receipt and wait until 30 minutes after its deadline")
    for attempt in range(3):
        if attempt:
            time.sleep(3)
        if any(api.find(name) is not None for name in receipts):
            raise Stop("A group still exists. Keep the receipt and verify ownership")
        for row in api.audit_inventory():
            if (not row["id"] or not row["name"] or row["name"] in receipts or row["id"] in receipts.values()):
                raise Stop("Inventory does not confirm absence. Keep the receipt")
    archived = record.with_suffix(".absent.json")
    if archived.exists() or archived.is_symlink():
        raise Stop("An archived receipt already exists. Review the original run")
    record.rename(archived)
    say("Archived absent group receipts. Run --recover-salad WORK separately for storage.")


def recover_salad(work, confirm_absent=None):
    """Explicit cleanup only. Never use an old name-only receipt to delete a group."""
    from blender_market import connect
    from blender_session import lock
    with lock(work / "in-use.lock"):
        records = pending_salad(work)
        if confirm_absent is not None:
            records = [r for r in records if r.stem == confirm_absent]
            if len(records) != 1:
                raise Stop("Name one pending film run exactly")
        for record in records:
            intent = json.loads(record.read_text())
            receipts = intent.get("receipts")
            if (record.is_symlink() or intent.get("provider") != "salad" or not isinstance(receipts, dict) or not receipts
                    or any(not re.fullmatch(record.stem + "-[0-9]", name) for name in receipts)):
                raise Stop("Missing exact group receipts. Inspect the provider account")
            with connect("salad") as api:
                if intent["account"] != salad_account(api):
                    raise Stop("Restore the original Salad account before cleanup")
                if confirm_absent is not None:
                    return archive_absent_salad(api, record, intent)
                left = salad_delete(api, receipts, intent=intent, record=record)
            if left:
                raise Stop("Unresolved Salad groups. Keep the receipt and check the provider account")
            record.unlink()
            say("Confirmed removal of", len(receipts), "groups")
        for record in list(work.glob("film-*-storage.json")):
            if not record.exists():
                continue
            saved = json.loads(record.read_text())
            folder = work / saved["folder"]
            if (not re.fullmatch("frames-[0-9a-f]{10}", saved["folder"]) or folder.is_symlink()
                    or not folder.is_dir() or not saved.get("size")):
                raise Stop("Missing original frame dimensions or output directory")
            leftovers(work, folder, saved)
            if record.exists():
                raise Stop("Restore access to the original storage bucket")


def salad_account(api):
    return hashlib.sha256(json.dumps(api.args[1:]).encode()).hexdigest()


def pending_salad(work):
    return [p for p in work.glob("film-*.json") if re.fullmatch(r"film-[a-f0-9]{10}\.json", p.name)]


def plain(text) -> str:
    """Words from a stranger's machine, made safe to print."""
    return "".join(c if c.isprintable() else " " for c in str(text))[:200]


def read_status(raw: bytes | None) -> dict:
    """What a machine says about itself. It is a stranger's, so only the expected shapes get through."""
    try:
        data = json.loads(raw or b"{}")
        if not isinstance(data, dict) or not data:
            return {}
        number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e11  # noqa: E731
        times = {int(f): float(s) for f, s in dict(data.get("times", {})).items() if number(s)}
        # How long it has run, by its own clock: one such clock was more than three minutes wrong
        ran = data["at"] - data["started"] if number(data.get("at")) and number(data.get("started")) else 0
        return dict(stage=plain(data.get("stage")), times=times, ran=min(max(float(ran), 0.0), LONGEST),
                    log=[plain(line) for line in list(data.get("log", []))[-3:]])
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return {}


def largest(info) -> int:
    """More bytes than an 8-bit PNG of this size can need. Anything bigger is not one of our frames."""
    return info["size"][0] * info["size"][1] * 4 + 1_000_000


def bring_home(client, bucket, key, target: Path, size) -> bool:
    part = target.with_name("part-" + target.name)
    for attempt in range(4):
        try:
            client.download_file(bucket, key, str(part))
            if good(part, size):
                os.replace(part, target)
                return True
            return False
        except Exception:  # noqa: BLE001 (the network here: the picture is still in storage)
            time.sleep(2**attempt)
    raise OSError("Could not download a finished frame")


def leftovers(work: Path, folder: Path, info: dict):
    """Frames an earlier run drew and paid for but could not bring home, because the connection here was lost."""
    invalid = []
    for record in work.glob("film-*-storage.json"):
        old = json.loads(record.read_text())
        if old["folder"] != folder.name:
            continue
        from file_transfer import get_r2_client
        client, config = get_r2_client()
        if client is None:
            return
        run = record.name.removesuffix("-storage.json")
        if (record.is_symlink() or not re.fullmatch("film-[0-9a-f]{10}", run)
                or old["prefix"] != f"cloud-render/{run}/" or old["bucket"] != config["bucket_name"]):
            raise Stop("Storage receipt does not match the original film and bucket")
        keep = False
        pages = client.get_paginator("list_objects_v2").paginate(Bucket=old["bucket"], Prefix=old["prefix"])
        for item in [i for page in pages for i in page.get("Contents", [])]:
            if not item["Key"].startswith(old["prefix"]):
                raise Stop("Storage listed an unrelated object")
            name = item["Key"].removeprefix(old["prefix"] + "frames/")
            # Any frame of this film, wanted today or not: it was paid for
            if re.fullmatch(r"[0-9]{6}\.png", name) and not good(folder / name, info["size"]):
                if item["Size"] > largest(info) or not bring_home(client, old["bucket"], item["Key"], folder / name, info["size"]):
                    invalid.append(f"{run}/{name}")
                    keep = True
                    continue
            client.delete_object(Bucket=old["bucket"], Key=item["Key"])
        if not keep:
            record.unlink()
    if invalid:
        raise Stop("Review invalid stored frame(s) before clearing storage: " + ", ".join(invalid))


def salad(info, work: Path, folder: Path, todo, budget, limit, machines, priority, *, review=None, quoted_rate=None, stock_until=None):
    import blender_channel
    from blender_market import CreateRejected, connect
    from blender_pod import defer_shutdown
    from file_transfer import get_r2_client
    client, config = get_r2_client()
    if client is None:
        raise Stop("Salad needs a Cloudflare R2 bucket to pass files through: set R2_* in .env (docs/cloud-render.md)")
    bucket, run = config["bucket_name"], "film-" + uuid.uuid4().hex[:10]
    prefix = f"cloud-render/{run}/"
    link = lambda op, key: client.generate_presigned_url(op, Params=dict(Bucket=bucket, Key=prefix + key),  # noqa: E731
                                                         ExpiresIn=limit + 900)
    put = lambda key, data: client.put_object(Bucket=bucket, Key=prefix + key, Body=data)  # noqa: E731

    def read(key):
        try:
            return client.get_object(Bucket=bucket, Key=prefix + key)["Body"].read(4_000_000)
        except client.exceptions.NoSuchKey:
            return None

    keys = {f"{prefix}frames/{f:06d}.png": f for f in todo}

    def arrived():
        pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix + "frames/")
        return {keys[item["Key"]] for page in pages for item in page.get("Contents", [])
                if item["Key"] in keys and item["Size"] <= largest(info)}

    def fetch(frame) -> bool:
        return bring_home(client, bucket, f"{prefix}frames/{frame:06d}.png", folder / f"{frame:06d}.png", info["size"])

    from blender_session import write
    receipts, nonces = {}, {}
    names, states, times, record = {}, {}, {}, work / f"{run}.json"
    with connect("salad") as api:
        gpu, rate, stock = salad_stock(api, priority, machines, quoted_rate, stock_until)
        if stock < machines or (quoted_rate is not None and rate > quoted_rate):
            raise Stop("Salad capacity fell below the request or the price increased. Preview again before uploading.")
        if review:
            review.live(rate, stock)
            review.check_payload(work, WORKER)
        progress = Progress(info, todo, rate, limit, machines)
        clock, end, begun, closing = time.time(), time.time() + limit, {}, set()
        intent = dict(provider="salad", account=salad_account(api), receipts=receipts, nonces=nonces,
                      ends=end, reserved_usd=budget, deleting=[])
        storage = work / f"{run}-storage.json"
        write(storage, dict(bucket=bucket, prefix=prefix, folder=folder.name, size=info["size"]))
        pool = ThreadPoolExecutor(8)
        try:
            code = io.BytesIO()
            with zipfile.ZipFile(code, "w") as archive:
                for script in ("cloud_worker.py", "cloud_frames.py"):
                    archive.write(WORKER / script, script)
            put("code", code.getvalue())
            put("done", b"[]")
            for name in ["scene.blend", *info["files"]]:
                client.upload_file(str(work / name), bucket, prefix + name)
            uploads = {str(f): link("put_object", f"frames/{f:06d}.png") for f in todo}
            files = {n: link("get_object", n) for n in ["scene.blend", *info["files"]]}
            for n, order in enumerate(split(todo, machines)):
                put(f"plan-{n}", json.dumps(dict(frames=order, files=files, upload=uploads, backends=["CUDA"],
                                                 done=link("get_object", "done"), status=link("put_object", f"status-{n}"))).encode())
            boot = base64.b64encode(BOOT.encode()).decode()
            for n in range(machines):
                name = f"{run}-{n}"
                nonce = uuid.uuid4().hex
                body = {
                    "name": name, "replicas": 1, "autostart_policy": True, "restart_policy": "never",
                    "scheduled-scaling-enabled": True, "scaling-actions": stop_times(end),
                    "container": {
                        "image": blender_channel.IMAGE, "priority": priority,
                        "resources": {"cpu": SALAD_CPU, "memory": SALAD_MEMORY, "gpu_classes": [gpu]},
                        "command": ["/opt/blender/5.3/python/bin/python3.13", "-c",
                                    f"import base64;exec(base64.b64decode('{boot}'))"],
                        "environment_variables": {"CR_RECEIPT": nonce, "CR_CODE": link("get_object", "code"), "CR_PLAN": link("get_object", f"plan-{n}"),
                                                  "CR_SHA": hashlib.sha256(code.getvalue()).hexdigest()}}}
                if review:
                    review.verify(review.result["approval"])
                if time.time() + 90 >= end:
                    raise Stop("Too little time left to schedule another group")
                names[n] = name
                receipts[name] = None
                nonces[name] = nonce
                write(record, intent)
                try:
                    reply = api._call("POST", "", body=body)
                except CreateRejected as exc:
                    del receipts[name], nonces[name]
                    if receipts:
                        write(record, intent)
                    else:
                        record.unlink()
                    raise Stop(str(exc)) from None
                handle = reply.get("id")
                if not isinstance(handle, str) or not handle or handle in receipts.values():
                    raise Stop("Missing or duplicate Salad receipt. Reconcile before retrying")
                receipts[name] = handle
                write(record, intent)
                back = api._call("GET", "/" + name)
                if back.get("id") != handle or back.get("name") != name:
                    raise Stop("Salad group identity changed")
                if not back.get("scheduled-scaling-enabled") or len(back.get("scaling-actions") or []) < 7:
                    raise Stop("Salad did not confirm the stop time, so the machine was deleted. Nothing was drawn")
            say(f"{machines} machines asked for. Salad has confirmed that each stops by itself")
            # A frame counts as done once it is in storage: the machines are deleted then, not after the slower trip home
            stored, coming, heard = set(), {}, time.time()

            def look():
                nonlocal stored
                stored = arrived()
                for frame in stored - coming.keys():
                    coming[frame] = pool.submit(fetch, frame)
                for frame, job in list(coming.items()):
                    if not job.done():
                        continue
                    if job.exception():  # the network here: the picture is safe in storage, so ask again
                        coming[frame] = pool.submit(fetch, frame)
                    elif not job.result():  # not a whole picture: another machine, or the next run, draws it
                        client.delete_object(Bucket=bucket, Key=f"{prefix}frames/{frame:06d}.png")
                        stored.discard(frame)
                        del coming[frame]
                put("done", json.dumps(sorted(stored)).encode())
                for n in names:
                    if n in closing:
                        if "ended" not in states[n]:  # it costs money until it is really gone
                            try:
                                name = names[n]
                                if _remove_group(api, name, receipts[name], intent["deleting"],
                                                 lambda: write(record, intent)):
                                    states[n]["ended"] = time.time()
                            except Exception:  # noqa: BLE001 (asked again in a moment. The other machines draw on)
                                pass
                        continue
                    state = read_status(read(f"status-{n}"))
                    if not state:
                        continue
                    if n not in begun:
                        begun[n] = max(time.time() - state["ran"], clock)
                        say(f"  machine {n + 1} running after {time.time() - clock:.0f} s")
                    states[n] = state
                    times.update({f: s for f, s in state["times"].items() if f in keys.values()})
                    if state["stage"] in ("finished", "failed"):
                        if state["stage"] == "failed":
                            say(f"  machine {n + 1} failed. It said: " + " | ".join(state["log"]))
                        closing.add(n)  # deleted on the next look

            while True:
                try:
                    look()
                    heard = time.time()
                except Exception as error:  # noqa: BLE001 (a dropped connection or a busy service: the machines draw on)
                    if time.time() - heard > SILENCE:
                        raise Stop(f"Lost touch with the service ({type(error).__name__}). Run it again to finish") from None
                    time.sleep(5)
                progress.update(len(stored), list(times.values()))
                if len(stored) >= len(todo):
                    break
                if len(closing) == machines and len(stored := arrived()) < len(todo):
                    raise Stop(f"Every machine stopped. {len(stored)} new frames kept: run it again to finish")
                if time.time() > end - 20:
                    detail = " No worker status received." if not begun else ""
                    raise Stop(f"Salad time limit reached. {len(stored)} new frames observed.{detail} "
                               "Verify cleanup and costs before considering another rental.")
                time.sleep(2)
        finally:
            with defer_shutdown():  # a second Ctrl-C waits until the machines are gone and this has said so
                say("Deleting the machines")
                left = salad_delete(api, receipts, intent=intent, record=record)
                over = time.time()
                ran = sum(states.get(n, {}).get("ended", over) - at for n, at in begun.items())
                if left:
                    say("CHECK THIS NOW: could not confirm these are gone: " + ", ".join(left)
                        + f". Salad was told to stop them at {datetime.fromtimestamp(end):%H:%M}. Look at the Salad portal")
                else:
                    record.unlink(missing_ok=True)
                    if not begun or len(begun) < len(receipts):
                        say("All machines deleted, confirmed by Salad. Worker timing is incomplete. "
                            "Check billing before estimating cost.")
                    else:
                        say(f"All machines deleted, confirmed by Salad. They ran {ran:.0f} s in all, about ${ran * rate / 3600:.3f}. "
                            "The bill can take a day")
            if left:
                # Preserve both records and any original error for explicit recovery.
                pool.shutdown(wait=True)
            else:
                # Bring home what was paid for, and only then empty the storage
                for job in [pool.submit(fetch, f) for f in arrived() if not good(folder / f"{f:06d}.png", info["size"])]:
                    try:
                        job.result()
                    except OSError:
                        pass
                pool.shutdown(wait=True)
                (work / f"{run}-machines.json").write_text(json.dumps({str(n): s for n, s in states.items()}, indent=1))
                waiting = {f"{prefix}frames/{f:06d}.png" for f in arrived() if not good(folder / f"{f:06d}.png", info["size"])}
                for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
                    for item in page.get("Contents", []):
                        if item["Key"].startswith(prefix) and item["Key"] not in waiting:
                            client.delete_object(Bucket=bucket, Key=item["Key"])
                if waiting:
                    say(f"{len(waiting)} finished frames are still in your storage. The next run fetches them first")
                else:
                    storage.unlink()
    if left:
        raise Stop("Recover unresolved groups and storage with --recover-salad")
    return times


# ---------------------------------------------------------------- the whole job

def wait_for_card(attempt, minutes: float, *, sleep=time.sleep, clock=time.monotonic):
    """Cards sell out for minutes at a time, and one seen free can go before the request arrives. Nothing is paid here."""
    end, said = clock() + minutes * 60, False
    while True:
        try:
            return attempt()
        except NoCard:
            if clock() >= end:
                raise Stop(f"RunPod turned the request down for {minutes:g} minutes, most likely because no RTX 4090 was free. "
                           "Nothing was rented. Try later, or allow longer with --wait 60") from None
            if not said:
                say(f"RunPod has no RTX 4090 free. Asking again for up to {minutes:g} minutes, at no cost")
                said = True
            sleep(20)


def draw(scene: Path, work: Path, *, provider="runpod", budget=None, rent=False, machines=None, public=False, size=None,
         samples=None, frames=None, priority=None, key=None, wait=15, gpu_plan=None, approve_plan=None, independent=False,
         salad_max_hourly_usd=None, salad_wait_seconds=0, local_frame_seconds=None, supervised_trial=False):
    """Frames on this computer, or None when it was only asked what it would do."""
    if local_frame_seconds is not None or supervised_trial:
        if provider != "auto" or rent or gpu_plan or approve_plan:
            raise Stop("Use routing hints only with an auto preview without a saved plan")
        if local_frame_seconds is not None and (supervised_trial or type(local_frame_seconds) not in (int, float)
                                                or not math.isfinite(local_frame_seconds) or local_frame_seconds <= 0):
            raise Stop("Use a positive finite --local-frame-seconds for a film or --supervised-trial separately")
    if type(salad_wait_seconds) is not int or not 0 <= salad_wait_seconds <= 600:
        raise Stop("Use 0 to 600 seconds for --salad-wait-seconds")
    if salad_wait_seconds and (provider != "salad" or gpu_plan or not public or not independent
                               or not machines or salad_max_hourly_usd is None):
        raise Stop("Stock waiting needs direct Salad, --machines, --public, --independent and --salad-max-hourly-usd")
    if priority is None:
        priority = "high" if provider == "auto" and not gpu_plan else "medium"
    if salad_max_hourly_usd is not None and (
        provider != "salad" or gpu_plan or not math.isfinite(salad_max_hourly_usd) or salad_max_hourly_usd <= 0
    ):
        raise Stop("Use a positive --salad-max-hourly-usd with a direct Salad quote only")
    if provider == "vast" and gpu_plan:
        raise Stop("Use gpu_plan.py for saved Vast offers or remove --gpu-plan for the live catalogue")
    if provider == "vast" and rent:
        raise Stop("Vast film starts are unavailable. Remove --rent for a catalogue preview")
    if ((provider == "auto" and rent) or approve_plan) and not gpu_plan:
        raise Stop("Automatic selection and plan approval require --gpu-plan")
    if gpu_plan and bool(approve_plan) != rent:
        raise Stop("A planned rental requires both --rent and --approve-plan")
    if provider not in ("runpod", "salad", "vast", "auto"):
        raise Stop("Unsupported film provider")
    if machines is not None and (type(machines) is not int or not 1 <= machines <= 10):
        raise Stop("Choose one to ten machines")
    if not budget or not math.isfinite(budget) or budget <= 0:
        raise Stop("Say the most it may cost: --budget-usd 1")
    from blender_session import lock
    work.mkdir(parents=True, exist_ok=True)
    try:
        with lock(work / "in-use.lock"):
            return _draw(scene, work, provider, budget, rent, machines, public, size, samples, frames, priority, key, wait,
                         gpu_plan, approve_plan, independent, salad_max_hourly_usd, salad_wait_seconds,
                         local_frame_seconds, supervised_trial)
    except RuntimeError as error:
        if str(error).startswith("Already busy: ") and str(work) in str(error):
            raise Stop("This film is already being drawn from another window") from None
        raise


def _draw(scene, work, provider, budget, rent, machines, public, size, samples, frames, priority, key, wait,
          gpu_plan, approve_plan, independent, salad_max_hourly_usd, salad_wait_seconds,
          local_frame_seconds, supervised_trial):
    from blender_session import digest, write
    review = None
    prepared = work / "gpu-preview.json"
    if rent and pending_salad(work):
        raise Stop("Run --recover-salad on this work directory before another start")
    if approve_plan:
        # Blender saves can differ byte for byte. Send only the exact copy reviewed.
        info = json.loads(prepared.read_text())
    else:
        info = pack(scene, work, size=size, samples=samples, frames=frames)
        info["spec"] = bool(key)
    folder = keep(work, info, scene, key)
    if rent and not gpu_plan:
        leftovers(work, folder, info)
    for note in info.get("notes", []):
        say("NOTE      " + note)
    todo = missing(folder, info)
    if gpu_plan:
        from blender_channel import IMAGE
        from gpu_approval import Review
        payload = [work / "scene.blend", *(work / name for name in info["files"])]
        if any(f.parent != work or f.is_symlink() or not f.is_file() for f in payload):
            raise Stop("Review regular files in the film directory")
        files = {f.name: digest(f) for f in payload}
        scripts = {name: digest(WORKER / name) for name in ("cloud_frames.py", "cloud_worker.py")}
        scope = dict(source=digest(scene), key=key, size=size, samples=samples, frames=frames,
                     info=info, remaining=todo, scripts=scripts, priority=priority, budget=budget,
                     public=public, machines=machines)
        review = Review(gpu_plan, requested=provider, workload=info["engine"], files=files, image=IMAGE, scope=scope)
        job = review.result["job"]
        if job["budget_usd"] != budget or job["frames"] != len(todo) or not 300 <= job["max_seconds"] <= LONGEST:
            raise Stop("Match the budget, remaining frame count and 300 to 14400 second film limit")
        if review.offer:
            if machines not in (None, review.offer["workers"]) or review.offer["region"] != "ANY":
                raise Stop("Film placement requires ANY and the reviewed worker count")
            provider, machines = review.offer["provider"], review.offer["workers"]
            if provider == "salad" and (not public or priority != review.offer.get("priority", "medium")):
                raise Stop("Use --public for approved Salad assets and match the reviewed priority")
        if not rent:
            write(prepared, info)
            say(json.dumps(review.result, indent=2))
            return None
        review.verify(approve_plan)
        if any(work.glob("film-*-storage.json")):
            raise Stop("Run --recover-salad on this work directory to recover earlier storage")
    if not todo:
        say(f"All {info['last'] - info['first'] + 1} frames are already here")
        return info, folder
    if not gpu_plan and provider in ("auto", "vast"):
        comparison = compare_film(info, len(todo), budget, public, machines, priority, provider, independent,
                                  consecutive=todo[-1] - todo[0] + 1 == len(todo),
                                  local_frame_seconds=local_frame_seconds, supervised_trial=supervised_trial)
        if comparison["route"] == "vast_preview":
            comparison["vast"]["requested_frames"] = todo
        say(json.dumps(comparison, indent=2, allow_nan=False))
        say("Nothing was rented. Review the provider, file permissions and budget before starting.")
        return None
    if provider == "runpod":
        if machines not in (None, 1):
            raise Stop("RunPod gives one machine here. Several at once are for --provider salad")
        quote = runpod_rate()
        machines, rate = 1, quote["gpu_usd_h"] + quote["disk_allowance_usd_h"]
        free = quote["stock"] != "NONE"
    else:
        if info["engine"] == "eevee":
            raise Stop("Eevee does not draw on Salad's machines (docs/cloud-render.md). Use --provider runpod")
        if priority == "medium":
            say("NOTE      Medium timed out in the recovery trial. High succeeded at a different price.")
        if not independent and not review:
            say("NOTE      Salad requires independent frames. Bake simulations before distributing the render.")
        from blender_market import connect
        if salad_wait_seconds and machines > len(todo):
            raise Stop("More workers requested than remaining frames")
        stock_until = time.monotonic() + salad_wait_seconds if rent and salad_wait_seconds else None
        with connect("salad") as api:
            _, rate, stock = salad_stock(api, priority, machines, salad_max_hourly_usd, stock_until)
        if salad_max_hourly_usd is not None and rate > salad_max_hourly_usd:
            raise Stop(f"Salad now costs USD {rate} per worker hour, above the quoted USD {salad_max_hourly_usd}. "
                       "Review a fresh quote before starting.")
        machines = machines or max(1, min(10, len(todo) // 30, stock))
        free = stock >= machines
    # A lower price during a wait must not extend the approved rental.
    limit_rate = salad_max_hourly_usd if salad_wait_seconds else rate
    limit = int(min(LONGEST, budget / machines / limit_rate * 3600))
    if review:
        review.live(rate, int(free) if provider == "runpod" else stock)
        limit = review.result["job"]["max_seconds"]
    summary(info, todo, provider, rate, machines, budget, limit, folder)
    if limit < 300:
        raise Stop(f"${budget:.2f} buys {limit} s on {machines} machine(s), too little to start and draw")
    if provider == "salad" and (not free or machines > len(todo)):
        raise Stop(f"Salad workers requested {machines}, frames remaining {len(todo)}, workers available after quota {stock}. "
                   "Check --machines and preview again.")
    if not free:
        say(f"Stock     no RTX 4090 is free right now{', but with --rent it waits for one' if provider == 'runpod' else ''}")
    if not rent:
        if provider == "salad" and (not public or not independent):
            say("Nothing was rented. Confirm sharing and independent frames before using --public --independent.")
            return None
        say("\nNothing was rented. To start, run it again with --rent")
        return None
    if provider == "salad" and not public:
        raise Stop("Salad's machines belong to strangers who can read your files. Add --public if anybody may see this scene")
    check_clock("https://api.runpod.io/v2/pods" if provider == "runpod" else "https://api.salad.com/api/public")
    if review:
        review.consume(approve_plan)
        wait = 0
    start = time.monotonic()
    if provider == "runpod":
        times = wait_for_card(lambda: runpod(info, work, folder, todo, budget, limit, quote["gpu_usd_h"], review=review), wait)
    else:
        times = salad(info, work, folder, todo, budget, limit, machines, priority, review=review,
                      quoted_rate=rate, stock_until=stock_until)
    if times:
        say(f"{len(todo)} frames in {(time.monotonic() - start) / 60:.1f} minutes, "
            f"{sorted(times.values())[len(times) // 2]:.2f} s each on a machine")
    if left := missing(folder, info):
        raise Stop(f"{len(left)} frames are missing, first {left[0]}. Run it again to finish")
    return info, folder


def film(folder: Path, info: dict, out: Path, audio: Path | None = None):
    """PNG frames into an MP4 that keeps its colours in browsers and editors."""
    from blender_render import ffmpeg, need_ffmpeg
    need_ffmpeg()
    sound = ("-i", audio) if audio else ()
    ffmpeg("-framerate", f"{info['fps']:g}", "-start_number", info["first"], "-i", folder / "%06d.png", *sound,
           "-frames:v", info["last"] - info["first"] + 1, "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", 16,
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart",
           *(("-c:a", "aac", "-b:a", "192k") if audio else ()), out)


def running() -> int:
    """Machines that may still cost money. Looks, and changes nothing."""
    import blender_pod
    found = 0
    for title, look in (("RunPod", lambda: [(p["name"], p["status"]) for p in blender_pod.pods()]), ("Salad", _salad_names)):
        try:
            rows = look()
        except Exception as error:  # noqa: BLE001 (one provider without a key must not hide the other)
            say(f"{title}: could not look ({error or type(error).__name__}). If you use it, check its key in .env, or look on its website")
            continue
        found += len(rows)
        say(f"{title}: " + (", ".join(f"{a} ({b})" for a, b in rows) if rows else "nothing running"))
    return 1 if found else 0


def _salad_names():
    from blender_market import connect
    with connect("salad") as api:
        return [(row["name"], "listed") for row in api.audit_inventory()]


def add_options(parser):
    from gpu_approval import options
    options(parser)
    parser.add_argument("--budget-usd", type=float, help="the most this run may cost, start-up included")
    parser.add_argument("--rent", action="store_true", help="really rent. Without it, only say what it would do")
    parser.add_argument("--wait", type=float, default=15, help="with runpod: minutes to wait for a free card (default 15)")
    parser.add_argument("--machines", type=int, help="with salad: how many at once (default: by length, up to 10)")
    parser.add_argument("--local-frame-seconds", type=float, help="auto preview: measured local seconds per matching frame")
    parser.add_argument("--supervised-trial", action="store_true", help="auto preview: seek a short supervised public trial instead of a film")
    parser.add_argument("--salad-wait-seconds", type=int, default=0,
                        help="wait up to 600 seconds for Salad stock before upload with --rent (default 0)")
    parser.add_argument("--salad-max-hourly-usd", type=float, help="maximum quoted hourly rate per worker for direct Salad")
    parser.add_argument("--independent", action="store_true", help="confirm frames can render in any order for marketplace previews")
    parser.add_argument("--public", action="store_true", help="with salad: anybody may see this scene")
    parser.add_argument("--priority", choices=["low", "medium", "high"], help="Salad price tier (medium for direct starts, high for live auto comparison)")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scene", nargs="?", help="a .blend file")
    p.add_argument("--providers", action="store_true", help="read-only Salad and Vast checks without Blender or a scene")
    p.add_argument("--provider", choices=["runpod", "salad", "vast", "auto"], default="runpod",
                   help="auto compares live catalogues without renting. Vast is preview only")
    p.add_argument("--frames", help="FIRST-LAST (default: the scene's own range)")
    p.add_argument("--size", help="WIDTHxHEIGHT (default: the scene's own)")
    p.add_argument("--samples", type=int)
    p.add_argument("--audio", help="a sound file to put in the film")
    p.add_argument("--out", help="the film (default: beside the scene)")
    p.add_argument("--recover-salad", type=Path, metavar="WORK", help="clean up pending film groups by exact receipt")
    p.add_argument("--confirm-salad-absent", metavar="RUN", help="archive one expired receipt after manual inventory and billing review")
    p.add_argument("--running", action="store_true", help="list rented machines that may still cost money")
    add_options(p)
    a = p.parse_args()
    if a.confirm_salad_absent is not None and not a.recover_salad:
        p.error("--confirm-salad-absent requires --recover-salad WORK")
    if a.providers:
        if len(sys.argv) != 2:
            p.error("Run --providers on its own")
        print(json.dumps(provider_report(), indent=2, allow_nan=False))
        return 0
    if a.recover_salad:
        if a.rent or a.running or a.scene or a.gpu_plan or a.approve_plan:
            p.error("Run --recover-salad WORK separately")
        try:
            recover_salad(a.recover_salad, a.confirm_salad_absent)
            return 0
        except Stop as error:
            say(str(error))
            return 2
        except Exception as error:
            say("Cleanup incomplete. Keep the journal and check the account.", type(error).__name__)
            return 2
    if a.running:
        return running()
    if not a.scene:
        p.error("name a .blend file")
    scene = Path(a.scene).resolve()
    stop_on_signals()
    try:
        if scene.suffix != ".blend" or not scene.is_file():
            raise Stop("Expected a .blend file. For a shot spec: blender_render.py render spec.json --cloud runpod")
        frames = [int(v) for v in a.frames.split("-")] if a.frames else None
        size = [int(v) for v in a.size.lower().split("x")] if a.size else None
        if (frames and (len(frames) != 2 or frames[0] > frames[1])) or (size and (len(size) != 2 or min(size) < 16)):
            raise Stop("--frames is FIRST-LAST and --size is WIDTHxHEIGHT")
        if a.audio and not Path(a.audio).is_file():
            raise Stop(f"No sound file {a.audio}")
        # Part of a film never takes the name of the whole one
        out = Path(a.out).resolve() if a.out else scene.with_name(scene.stem + (f"-{a.frames}" if frames else "") + ".mp4")
        say(f"Film      {out}" + ("" if a.audio else ", silent (add sound with --audio mix.wav)"))
        found = draw(scene, scene.parent / f"{scene.stem}-cloud", provider=a.provider, budget=a.budget_usd, rent=a.rent,
                     machines=a.machines, public=a.public, size=size, samples=a.samples, frames=frames, priority=a.priority, wait=a.wait,
                     gpu_plan=a.gpu_plan, approve_plan=a.approve_plan, independent=a.independent,
                     salad_max_hourly_usd=a.salad_max_hourly_usd, salad_wait_seconds=a.salad_wait_seconds,
                     local_frame_seconds=a.local_frame_seconds, supervised_trial=a.supervised_trial)
        if found:
            info, folder = found
            film(folder, info, out, Path(a.audio).resolve() if a.audio else None)
            say(f"Finished  {out}, {(info['last'] - info['first'] + 1) / info['fps']:.1f} s"
                + ("" if a.audio else ", no sound"))
        return 0
    except KeyboardInterrupt:
        say("Stopped. Finished frames are kept")
        return 130
    except (Stop, ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
        say(f"STOPPED: {error}")
        return 2
    except Exception as error:  # noqa: BLE001 (a storage or service library's own error: the machines are deleted by now)
        say(f"STOPPED: {type(error).__name__}: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
