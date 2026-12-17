"""Private batch assets and controller-owned PNG publication. No public host fallback."""

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from PIL import Image

from blender_session import digest


def verify_tree(root, files):
    root = Path(root).resolve(strict=True)
    for name, sha in files.items():
        path = root
        for part in name.split("/"):
            if part in ("", ".", "..") or "\\" in part or ":" in part:
                raise ValueError("Unsafe dependency")
            path = path / part
            if path.is_symlink():
                raise ValueError("Linked dependency outside package policy")
        if not path.is_file() or not path.resolve().is_relative_to(root) or digest(path) != sha:
            raise ValueError("Missing or changed asset")


@contextmanager
def private_errors():
    try:
        yield
    except Exception:
        raise OSError("Private object transfer failed") from None


class PrivateStore:
    """Controller only. Pass the configured private S3 client or a fake."""

    def __init__(self, client, bucket, job, *, clock=time.time):
        if client is None or not bucket:
            raise ValueError("Private storage required")
        self.client, self.bucket, self.clock = client, bucket, clock
        doc = job.to_dict()
        self.prefix = hashlib.sha256(doc["project"].encode()).hexdigest()
        self.files = doc["inputs"]["files"]
        self.job = doc["id"]
        self.revoked = set()

    def asset_key(self, name):
        return f"{self.prefix}/assets/{self.files[name]}"

    def stage(self, root):
        verify_tree(root, self.files)
        uploaded = 0
        with private_errors():
            for name, sha in self.files.items():
                target = dict(Bucket=self.bucket, Key=self.asset_key(name))
                try:
                    head = self.client.head_object(**target)
                except Exception as exc:
                    if getattr(exc, "response", {}).get("Error", {}).get("Code") not in ("404", "NoSuchKey"):
                        raise
                else:
                    if head.get("Metadata", {}).get("sha256") == sha:
                        continue
                with (root / name).open("rb") as stream:
                    self.client.put_object(**target, Body=stream, Metadata={"sha256": sha})
                uploaded += 1
        return uploaded

    def _output(self, lease, *, deleting=False):
        if (
            lease.job != self.job
            or not re.fullmatch("[a-f0-9]{32}", lease.token)
            or (not deleting and lease.token in self.revoked)
        ):
            raise ValueError("Invalid or revoked attempt")
        return f"{self.prefix}/attempts/{self.job}/{lease.token}.png"

    def grants(self, lease, expires):
        ttl = min(600, int(expires - self.clock()))
        if ttl <= 0:
            raise ValueError("Expired attempt")
        output = self._output(lease)

        def sign(action, key):
            with private_errors():
                url = self.client.generate_presigned_url(
                    action, Params=dict(Bucket=self.bucket, Key=key), ExpiresIn=ttl
                )
                if not url.startswith("https://"):
                    raise ValueError("Unsafe transfer")
                return url

        return dict(
            inputs={name: sign("get_object", self.asset_key(name)) for name in self.files},
            output=sign("put_object", output),
        )

    def fetch(self, lease, path, sha, limit):
        key = self._output(lease)
        with private_errors(), tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            stage = Path(tmp) / "frame.png"
            body = self.client.get_object(Bucket=self.bucket, Key=key)["Body"]
            try:
                with stage.open("wb") as stream:
                    while chunk := body.read(1024 * 1024):
                        if stream.tell() + len(chunk) > limit:
                            raise ValueError("Oversized upload")
                        stream.write(chunk)
            finally:
                body.close()
            if digest(stage) != sha:
                raise ValueError("Transfer mismatch")
            os.replace(stage, path)

    def revoke(self, lease):
        key = self._output(lease, deleting=True)
        self.revoked.add(lease.token)
        with private_errors():
            self.client.delete_object(Bucket=self.bucket, Key=key)


def validate_png(path, picture):
    size = tuple(d * picture["scale"] // 100 for d in picture["resolution"])
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024**2 + 10 * size[0] * size[1]:
        raise ValueError("Missing or oversized frame")
    with path.open("rb") as stream:
        header = stream.read(26)
        if (
            len(header) != 26
            or header[24] != picture["depth"]
            or header[25] != (6 if picture["alpha"] else 2)
        ):
            raise ValueError("Unexpected PNG channels or bit depth")
        stream.seek(-12, 2)
        if stream.read() != b"\x00\x00\x00\x00IEND\xaeB\x60\x82":
            raise ValueError("Incomplete PNG")
    with Image.open(path, formats=["PNG"]) as img:
        if img.size != size or getattr(img, "is_animated", False):
            raise ValueError("Unexpected dimensions or animation")
        img.verify()
    with Image.open(path, formats=["PNG"]) as img:
        img.load()
    return digest(path)


class Outputs:
    def __init__(self, root, job):
        self.root = Path(root)
        self.blobs = self.root / "blobs"
        self.blobs.mkdir(mode=0o700, exist_ok=True)
        self.picture = job.to_dict()["picture"]
        self.key = job.to_dict()["id"]
        self.hash = job.picture_hash

    def publish(self, db, lease, source, metrics=None):
        if lease.job != self.key or db.row(self.key)["picture"] != self.hash:
            raise ValueError("Wrong render job")
        # Validate a controller copy, never a path that the worker can still modify.
        if source.is_symlink() or not source.is_file():
            raise ValueError("Invalid staged output")
        with tempfile.TemporaryDirectory(dir=self.blobs) as tmp:
            stage = Path(tmp) / "image"
            shutil.copyfile(source, stage)
            sha = validate_png(stage, self.picture)
            target = self.blobs / sha
            if not target.is_file() or target.is_symlink() or digest(target) != sha:
                with stage.open("rb") as stream:
                    os.fsync(stream.fileno())
                os.replace(stage, target)
            db.finish(lease, digest=sha, metrics=metrics)
        return sha

    def inspect(self, db):
        """Reopen only broken outputs. Preserve attempt history and generation fencing."""
        broken = []
        rows = db.db.execute("SELECT * FROM frames WHERE job=? AND state='COMPLETED'", (self.key,)).fetchall()
        for row in rows:
            sha = row["digest"]
            try:
                if re.fullmatch("[a-f0-9]{64}", sha) and validate_png(self.blobs / sha, self.picture) == sha:
                    continue
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                pass
            broken.append(row["number"])
            with db.transaction() as conn:
                if db.row(self.key)["state"] in ("CANCELLED", "FAILED"):
                    continue
                changed = conn.execute(
                    """UPDATE frames SET state='RETRY_PENDING',digest=NULL
                    WHERE job=? AND number=? AND digest=? AND generation=?""",
                    (self.key, row["number"], sha, row["generation"]),
                ).rowcount
                if changed:
                    conn.execute("UPDATE jobs SET state='RENDERING',ended=NULL WHERE id=?", (self.key,))
                    db.event(self.key, "CORRUPT", row["number"])
        return broken

    def sequence(self, db, out):
        if self.inspect(db) or db.row(self.key)["state"] != "COMPLETED" or db.status(self.key)["outstanding"]:
            raise ValueError("Invalid or missing frames")
        rows = list(db.db.execute("SELECT * FROM frames WHERE job=? ORDER BY number", (self.key,)))
        doc = db.load(self.key).to_dict()
        if [r["number"] for r in rows] != doc["frames"] or db.row(self.key)["picture"] != self.hash:
            raise ValueError("Sequence mismatch")
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        for row in rows:
            target = out / row["shot"] / f"f_{row['number']:04d}.png"
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(self.blobs / row["digest"], target)
            if digest(target) != row["digest"]:
                raise ValueError("Frame changed during assembly")
        return rows
