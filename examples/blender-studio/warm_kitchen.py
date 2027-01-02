"""Fixed public edit drill for an already allocated, supervised Vast channel.

No catalogue, credentials, rental or general command interface. A separate local
client can reconnect to the controller using the same operation token.
"""

import base64
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
import queue
import re
import secrets
import subprocess
import sys
import threading
import time

LENSES = (None, 35, 43, 65, None)
FRAME = 443
CAMERA = "T6_sip"
PICTURE = dict(resolution=[1280, 720], scale=100, depth=8, alpha=False)


def reference(scene, output):
    """Render the local controls from a trusted copy of the public Cycles scene."""
    from blender_session import Local, Worker
    from blender_storage import validate_png

    output.mkdir(mode=0o700)
    worker = Worker(Local(), scene.resolve(strict=True), output, time.monotonic() + 600)
    try:
        info = worker.start()
        digests = []
        for index in range(len(LENSES)):
            result = worker.exchange(request(index))
            warm_evidence = (result.get("engine"), result.get("camera"), result.get("samples"), result.get("pid"))
            if warm_evidence != ("CYCLES", CAMERA, 12, info["pid"]):
                raise ValueError("Unexpected local control")
            path = output / f"{index}.png"
            path.write_bytes(base64.b64decode(result["image"], validate=True))
            digests.append(validate_png(path, PICTURE))
        return dict(build=info["build"], scene=sha(scene), digests=digests)
    finally:
        worker.close()


def request(index):
    lens = LENSES[index]
    return dict(mode="preview", frame=FRAME, seed=0, persistent=True,
                edits={} if lens is None else {CAMERA + ".lens": lens})


def client(operation, token, index, state):
    if operation == "detach":
        with state.open("x") as stream:
            json.dump(dict(token=token, index=index), stream)
    if operation == "resume":
        pending = json.loads(state.read_text())
        token, index = pending["token"], pending["index"]
    print(json.dumps(dict(operation=operation, token=token, index=index)), flush=True)
    response = json.loads(input())
    if response["token"] != token or response["index"] != index:
        raise ValueError("Wrong operation")
    if operation == "detach":
        if response["status"] != "sent":
            raise ValueError("Expected an in-flight edit")
    elif response["status"] != "complete" or sha(Path(response["path"])) != response["sha"]:
        raise ValueError("Invalid edit response")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(meta, index, session):
    if (meta.get("frame") != FRAME or type(meta.get("size")) is not int
            or not 1 <= meta["size"] <= 8 * 1024**2
            or not re.fullmatch("[0-9a-f]{64}", meta.get("sha", ""))):
        raise ValueError("Invalid warm declaration")
    report = meta.get("warm")
    if (not isinstance(report, dict) or report.get("camera") != CAMERA
            or type(report.get("ordinal")) is not int or report["ordinal"] != index + 1
            or type(report.get("pid")) is not int or report["pid"] <= 0
            or not re.fullmatch("[0-9a-f]{32}", report.get("session", ""))
            or type(report.get("render_s")) not in (int, float)
            or not math.isfinite(report["render_s"]) or not 0 < report["render_s"] <= 600
            or type(report.get("context")) is not bool):
        raise ValueError("Missing or out-of-order warm evidence")
    peak = report.get("peak_sm")
    observation = report.get("observation")
    if (observation not in ("sampled", "no_percentage", "no_blender", "pid_mismatch", "unavailable")
            or (observation == "sampled") != (peak is not None)
            or (observation == "unavailable") != (report.get("monitor") == "unavailable")
            or report.get("monitor") not in ("complete", "partial", "unavailable")
            or "peak_sm" not in report
            or (peak is not None and (type(peak) is not int or not 0 <= peak <= 100))):
        raise ValueError("Invalid compute sample")
    identity = report["session"], report["pid"]
    if session is not None and session != identity:
        raise ValueError("Worker restarted during edits")
    return identity


def handshake(process, timeout):
    lines = queue.Queue()
    thread = threading.Thread(target=lambda: lines.put(process.stdout.readline(512)), daemon=True)
    thread.start()
    try:
        return lines.get(timeout=max(0, timeout))
    except queue.Empty:
        raise TimeoutError("Edit client handshake timed out") from None


def exchange(channel, index, session, output, *, sleep=time.sleep):
    from blender_state import Lease
    from blender_storage import validate_png, _missing_object

    token = secrets.token_hex(16)
    stop = min(channel.end - 10, channel.db.clock() + 180)

    def check():
        if channel.watchdog.poll() is not None or channel.db.clock() >= stop:
            raise TimeoutError("Warm worker guard or deadline reached")

    state = output / ".pending"

    def connect(operation):
        process = subprocess.Popen(
            [sys.executable, "-I", str(Path(__file__).resolve()), operation,
             "" if operation == "resume" else token, str(index), str(state)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )
        clients.append(process)
        expected = dict(operation=operation, token=token, index=index)
        if json.loads(handshake(process, min(10, stop - channel.db.clock()))) != expected:
            raise ValueError("Unexpected client request")
        return process

    def respond(process, **data):
        check()
        process.communicate(json.dumps(dict(token=token, index=index, **data)) + "\n",
                            timeout=min(10, stop - channel.db.clock()))
        if process.returncode:
            raise ValueError("Edit client rejected reply")

    clients = []
    reply, image = [Lease(channel.key, FRAME, "warm", secrets.token_hex(16)) for _ in range(2)]
    # Persist both sweep records before issuing any conditional grants.
    for lease in (reply, image):
        channel.store.revoke(lease)
    key, blob = [channel.store._attempt_key(lease.token) for lease in (reply, image)]
    try:
        process = connect("detach" if index == 2 else "edit")
        check()
        start = channel.db.clock()
        channel._write(channel.task, dict(
            request=request(index), warm_probe=True, token=token,
            reply=channel._sign("put_object", key, ContentLength=512, IfNoneMatch="*")))
        if index == 2:
            respond(process, status="sent")
            # A fresh client reads the pending token before the PNG grant exists.
            process = connect("resume")
        while True:
            check()
            meta = channel._read(key)
            if meta is not None:
                break
            sleep(1)
        identity = validate(meta, index, session)
        check()
        channel._write(channel.task, dict(token=token, output=channel._sign(
            "put_object", blob, ContentLength=meta["size"], IfNoneMatch="*")))
        while True:
            check()
            try:
                stream = channel.client.get_object(**channel._target(blob))["Body"]
                break
            except Exception as exc:
                if not _missing_object(exc):
                    raise
                sleep(1)
        try:
            data = stream.read(meta["size"] + 1)
        finally:
            stream.close()
        if len(data) != meta["size"] or hashlib.sha256(data).hexdigest() != meta["sha"]:
            raise ValueError("Bad image transfer")
        path = output / f"{index}.png"
        with path.open("xb") as file:
            file.write(data)
        validate_png(path, PICTURE)
        respond(process, status="complete", path=str(path), sha=meta["sha"])
        if index == 2:
            state.unlink()
        check()
        return identity, dict(seconds=round(channel.db.clock() - start, 3),
                              render_s=round(meta["warm"]["render_s"], 3),
                              context=meta["warm"]["context"], reconnected=index == 2,
                              monitor=meta["warm"]["monitor"], peak_sm=meta["warm"]["peak_sm"],
                              observation=meta["warm"]["observation"])
    finally:
        with ExitStack() as cleanup:
            for lease in (reply, image):
                cleanup.callback(channel.store.revoke, lease)
            for process in clients:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                process.stdout.close()
                process.stdin.close()


def run(channel, reference, output, expected, *, sleep=time.sleep):
    from PIL import Image, ImageChops
    from gpu_s1 import compare

    def verify():
        if [sha(reference / f"{i}.png") for i in range(len(LENSES))] != expected:
            raise ValueError("Warm references changed")

    verify()
    output.mkdir(mode=0o700)
    identity = None
    results = []
    for index in range(len(LENSES)):
        identity, row = exchange(channel, index, identity, output, sleep=sleep)
        with Image.open(reference / f"{index}.png") as ref, Image.open(output / f"{index}.png") as im:
            row["channel"] = compare(ref, im, 1)
            row["tile"] = max(high for _, high in ImageChops.difference(ref, im).reduce(16).getextrema())
            row["pixels"] = hashlib.sha256(im.tobytes()).hexdigest()
        results.append(row)
    verify()
    if len({r["pixels"] for r in results[:4]}) != 4:
        raise ValueError("Repeated edit")
    with Image.open(output / "0.png") as original, Image.open(output / "4.png") as restored:
        compare(original, restored, 1)
    return results


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--reference":
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
        print(json.dumps(reference(Path(sys.argv[2]), Path(sys.argv[3]))))
    elif len(sys.argv) == 5 and sys.argv[1] in ("edit", "detach", "resume"):
        client(sys.argv[1], sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit("Use --reference SCENE.blend NEW_DIRECTORY")
