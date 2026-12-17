"""One disposable marketplace worker with a private, controller-written task object."""

import base64
import hashlib
import io
import json
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

from blender_batch import request
from blender_queue import QueueTransfers
from blender_state import Lease, StaleLease
from blender_storage import MAX_GRANT_SECONDS, Outputs, _missing_object, private_errors

IMAGE = "ghcr.io/conalmullan/blender-studio@sha256:b55cc003d53008e908a9cf23fe279c8fc24c357b56e599e2b627f23a4082e1d2"
WORKER = Path(__file__).resolve().parents[1] / "lib/blender"
BOOT = """import certifi,ssl,os,urllib.request,hashlib,io,zipfile,tempfile,sys
try:
    context=ssl.create_default_context(cafile=certifi.where())
    data=urllib.request.urlopen(os.environ['CR_CODE'],context=context,timeout=15).read(1048576)
    if hashlib.sha256(data).hexdigest()!=os.environ['CR_SHA']:raise ValueError()
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        sys.path.insert(0,tmp)
        import market_worker
        market_worker.run()
except Exception:
    sys.exit('Marketplace worker stopped')
"""


class Channel:
    image = IMAGE

    def __init__(self, job, root, folder, store):
        self.job, self.root, self.folder, self.store = job, root, folder, store
        self.db = store.journal
        self.queue = QueueTransfers(store, Outputs(root, job))
        self.client = store.client
        self.key = store.job

    def _target(self, key):
        return {"Bucket": self.store.bucket, "Key": key}

    def _sign(self, action, key, **params):
        ttl = int(self.end - self.db.clock())
        if not 0 < ttl <= MAX_GRANT_SECONDS:
            raise TimeoutError("Channel deadline reached")
        with private_errors():
            url = self.client.generate_presigned_url(
                action, Params={**self._target(key), **params}, ExpiresIn=ttl
            )
            if not url.startswith("https://"):
                raise ValueError("Invalid URL")
            return url

    def _write(self, key, value):
        with private_errors():
            data = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.client.put_object(**self._target(key), Body=data)

    def clear(self, name):
        if not self.db.db.execute("SELECT 1 FROM workers WHERE id=? AND job=?", (name, self.key)).fetchone():
            raise ValueError("Unknown channel")
        with private_errors():
            for kind in ("task", "inputs", "code"):
                self.client.delete_object(**self._target(f"{self.store.prefix}/workers/{name}/{kind}"))

    @contextmanager
    def prepare(self, job, row):
        if job != self.job or row["job"] != self.key:
            raise ValueError("Wrong render job")
        self.name = row["id"]
        self.end = min(row["deadline"] - 15, self.db.clock() + MAX_GRANT_SECONDS)
        prefix = f"{self.store.prefix}/workers/{self.name}/"
        self.task = prefix + "task"
        self.store.stage(self.root)
        inputs = job.to_dict()["inputs"]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            for script in ("session_worker.py", "frame_upload.py", "market_worker.py"):
                archive.write(WORKER / script, script)
        code = buf.getvalue()
        try:
            self._write(prefix + "code", code)
            self._write(self.task, {})
            files = {
                path: {
                    "sha": sha,
                    "url": self._sign("get_object", self.store.asset_key(path)),
                }
                for path, sha in inputs["files"].items()
            }
            self._write(
                prefix + "inputs",
                {
                    "files": files,
                    "blend": inputs["blend"],
                    "build": inputs["blender_build"],
                    "version": inputs["blender_version"],
                },
            )
            seconds = int(self.end - self.db.clock())
            if seconds < 1:
                raise TimeoutError("No worker time left")
            self.env = {
                "CR_TASK": self._sign("get_object", self.task),
                "CR_CODE": self._sign("get_object", prefix + "code"),
                "CR_INPUTS": self._sign("get_object", prefix + "inputs"),
                "CR_SHA": hashlib.sha256(code).hexdigest(),
                "CR_SECONDS": str(seconds),
            }
            self.command = [
                "/usr/bin/timeout",
                str(seconds),
                "/opt/blender/5.3/python/bin/python3.13",
                "-c",
                "import base64;exec(base64.b64decode('" + base64.b64encode(BOOT.encode()).decode() + "'))",
            ]
            if (
                any(len(x) > 1000 or any(c.isspace() for c in x) for x in self.env.values())
                or len(self.command[-1]) > 1000
            ):
                raise ValueError("Unsupported bootstrap size")
            yield self
        finally:
            self.clear(self.name)

    def _read(self, key):
        with private_errors():
            try:
                stream = self.client.get_object(**self._target(key))["Body"]
            except Exception as exc:
                if _missing_object(exc):
                    return None
                raise
            try:
                raw = stream.read(513)
            finally:
                stream.close()
            if len(raw) != 512:
                raise ValueError("Invalid declaration")
            return json.loads(raw)

    def render(self, lease, waiting, *, sleep=time.sleep):
        """One controller thread holds the journal. Renew the rest of the batch while polling."""
        self.db._owned(lease)
        if lease.job != self.key:
            raise StaleLease("Wrong job")
        token = hashlib.sha256(("reply-" + lease.token).encode()).hexdigest()[:32]
        reply = Lease(self.key, lease.frame, lease.shot, token)
        # Fence this metadata slot before signing so a crash still leaves a durable sweep.
        self.store.revoke(reply)
        key = self.store._attempt_key(token)
        try:
            self._write(
                self.task,
                {
                    "token": lease.token,
                    "request": request(self.job, lease.frame),
                    "reply": self._sign("put_object", key, ContentLength=512, IfNoneMatch="*"),
                },
            )
            issued = False
            timeout = self.job.to_dict()["execution"]["lease_seconds"]
            stop = min(self.end, self.db.clock() + timeout)
            while self.db.clock() < stop:
                self.db.renew([lease, *waiting])
                if not issued:
                    meta = self._read(key)
                    if meta is not None:
                        if meta["frame"] != lease.frame:
                            raise ValueError("Unexpected frame")
                        url = self.queue.issue(lease, meta["sha"], meta["size"])
                        self._write(self.task, {"token": lease.token, "output": url})
                        issued = True
                if issued:
                    status = self.queue.collect(lease)
                    if status != "pending":
                        return status
                sleep(1)
            raise TimeoutError("Controller deadline reached")
        finally:
            self.store.revoke(reply)
