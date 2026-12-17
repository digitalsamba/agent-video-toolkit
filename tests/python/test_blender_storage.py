import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from PIL import Image

from test_blender_job import fixture, RenderJob
from blender_session import digest
from blender_state import Journal, StaleLease
from blender_storage import Outputs, PrivateStore, verify_tree


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        args = fixture()
        args["settings"]["depth"] = 8
        args["checks"]["resolution"] = [64, 32]
        args["execution"].update(batch_size=1, max_retries=1)
        self.files = args["inputs"]["files"]
        for name in self.files:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(name.encode())
            self.files[name] = digest(path)
        self.job = RenderJob.resolve(**args, frames=[1, 2001])
        self.db = Journal(self.root / "db")
        self.addCleanup(self.db.close)
        self.key = self.db.submit(self.job)
        self.lease = self.db.claim(self.key, "one")[0]
        self.outputs = Outputs(self.root, self.job)
        self.image = self.root / "raw.png"
        Image.new("RGBA", (64, 32), "red").save(self.image)

    def test_duplicates_missing_and_corruption(self):
        sha = self.outputs.publish(self.db, self.lease, self.image)
        with self.assertRaises(StaleLease):
            self.outputs.publish(self.db, self.lease, self.image)
        with self.assertRaises(ValueError):
            self.outputs.sequence(self.db, self.root / "missing")
        second = self.db.claim(self.key, "two")[0]
        Image.new("RGBA", (64, 32), "green").save(self.image)
        other = self.outputs.publish(self.db, second, self.image)
        self.db.claim(self.key, "two")
        self.db.complete(self.key)
        rows = self.outputs.sequence(self.db, self.root / "sequence")
        self.assertEqual([r["number"] for r in rows], [1, 2001])
        (self.outputs.blobs / sha).write_bytes(b"broken")
        self.assertEqual(self.outputs.inspect(self.db), [1])
        self.assertEqual(self.db.claim(self.key, "three")[0].frame, 1)
        self.assertEqual(self.db.status(self.key)["counts"]["COMPLETED"], 1)
        (self.outputs.blobs / other).unlink()
        self.assertEqual(self.outputs.inspect(self.db), [2001])

    def test_corrupt_png(self):
        data = self.image.read_bytes()
        for bad in (data[:-1], data[:50] + b"0" + data[51:], b""):
            self.image.write_bytes(bad)
            with self.assertRaises((ValueError, SyntaxError, OSError)):
                self.outputs.publish(self.db, self.lease, self.image)
        for mode, size, fmt in (
            ("RGB", (64, 32), "PNG"),
            ("RGBA", (64, 33), "PNG"),
            ("RGB", (64, 32), "JPEG"),
        ):
            Image.new(mode, size).save(self.image, format=fmt)
            with self.assertRaises(ValueError):
                self.outputs.publish(self.db, self.lease, self.image)

    def test_private_transfer(self):
        client = Mock()
        objects = {}

        def put(Key, Body, Metadata, **kwargs):
            objects[Key] = (Body.read(), Metadata)

        def head(Key, **kwargs):
            if Key not in objects:
                exc = OSError()
                exc.response = {"Error": {"Code": "404"}}
                raise exc
            return dict(Metadata=objects[Key][1])

        client.put_object.side_effect = put
        client.head_object.side_effect = head
        store = PrivateStore(client, "test", self.job, clock=lambda: 10)
        client.put_object.side_effect = OSError("interrupted upload")
        with self.assertRaisesRegex(OSError, "^Private object transfer failed$"):
            store.stage(self.root)
        client.put_object.side_effect = put
        self.assertEqual(store.stage(self.root), 2)
        self.assertEqual(store.stage(self.root), 0)
        client.generate_presigned_url.return_value = "https://example.invalid/signed"
        with self.assertRaises(ValueError):
            store.grants(self.lease, 9)
        client.generate_presigned_url.return_value = "http://example.invalid"
        with self.assertRaises(OSError):
            store.grants(self.lease, 20)
        client.generate_presigned_url.return_value = "https://example.invalid/first"
        first = store.grants(self.lease, 20)
        self.assertEqual(client.generate_presigned_url.call_args.kwargs["ExpiresIn"], 10)
        client.generate_presigned_url.return_value = "https://example.invalid/renewed"
        grants = store.grants(self.lease, 999)
        self.assertNotEqual(first["output"], grants["output"])
        self.assertEqual(set(grants["inputs"]), set(self.files))
        self.assertEqual(client.generate_presigned_url.call_args.kwargs["ExpiresIn"], 600)
        path = self.root / "fetched"
        client.get_object.side_effect = [
            OSError("secret"),
            dict(Body=io.BytesIO(b"broken")),
            dict(Body=io.BytesIO(self.image.read_bytes())),
        ]
        for _ in range(2):
            with self.assertRaisesRegex(OSError, "^Private object transfer failed$"):
                store.fetch(self.lease, path, digest(self.image), 1000)
            self.assertFalse(path.exists())
        store.fetch(self.lease, path, digest(self.image), 1000)
        self.assertEqual(digest(path), digest(self.image))
        store.revoke(self.lease)
        with self.assertRaises(ValueError):
            store.fetch(self.lease, path, digest(self.image), 1000)
        with self.assertRaises(ValueError):
            store.grants(self.lease, 99)
        with self.assertRaises(ValueError):
            PrivateStore(None, "test", self.job)

    def test_package_policy(self):
        verify_tree(self.root, self.files)
        (self.root / "scene.blend").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            verify_tree(self.root, self.files)
        with self.assertRaises(ValueError):
            verify_tree(self.root, {"../outside.png": "a" * 64})
        (self.root / "scene.blend").unlink()
        with self.assertRaises(ValueError):
            verify_tree(self.root, self.files)
        (self.root / "link").symlink_to(self.root / "textures", target_is_directory=True)
        with self.assertRaises(ValueError):
            verify_tree(self.root, {"link/oak.png": self.files["textures/oak.png"]})

    def test_terminal_sequence(self):
        sha = self.outputs.publish(self.db, self.lease, self.image)
        self.outputs.publish(self.db, self.db.claim(self.key, "two")[0], self.image)
        self.db.claim(self.key, "two")
        self.db.cancel(self.key)
        with self.assertRaises(ValueError):
            self.outputs.sequence(self.db, self.root / "cancelled")
        Image.new("RGBA", (64, 32), "green").save(self.outputs.blobs / sha, format="PNG")
        self.assertEqual(self.outputs.inspect(self.db), [1, 2001])
        self.assertEqual(self.db.row(self.key)["state"], "CANCELLED")

    def test_retry_revoke(self):
        client = Mock()
        client.delete_object.side_effect = [OSError(), None]
        store = PrivateStore(client, "test", self.job, clock=lambda: 10)
        with self.assertRaises(OSError):
            store.revoke(self.lease)
        with self.assertRaises(ValueError):
            store.grants(self.lease, 99)
        store.revoke(self.lease)
        self.assertEqual(client.delete_object.call_count, 2)

    def test_signed_write_after_revocation_and_restart(self):
        client = Mock()
        now = 100
        objects = {"unrelated"}
        client.generate_presigned_url.return_value = "https://example.invalid/signed"
        client.delete_object.side_effect = lambda **params: objects.discard(params["Key"])

        def head(**params):
            if params["Key"] in objects:
                return {}
            missing = OSError()
            missing.response = {"Error": {"Code": "404"}}
            raise missing

        client.head_object.side_effect = head
        store = PrivateStore(client, "test", self.job, journal=self.db, clock=lambda: now)
        store.grants(self.lease, now + 600)
        key = client.generate_presigned_url.call_args.kwargs["Params"]["Key"]
        store.revoke(self.lease)
        objects.add(key)
        self.db.close()
        db = Journal(self.root / "db")
        self.addCleanup(db.close)
        restarted = PrivateStore(client, "test", self.job, journal=db, clock=lambda: now)
        with self.assertRaises(ValueError):
            restarted.fetch(self.lease, self.root / "download", digest(self.image), 1000)
        with self.assertRaises(ValueError):
            restarted.grants(self.lease, now + 600)
        self.assertEqual(restarted.sweep_revoked(), dict(pending=1, verified=0))
        now += 661
        other = PrivateStore(client, "other", self.job, journal=db, clock=lambda: now)
        self.assertEqual(other.sweep_revoked(), dict(pending=0, verified=0))
        client.head_object.side_effect = OSError("private")
        with self.assertRaisesRegex(OSError, "transfer errors=1, objects remaining=0"):
            restarted.sweep_revoked()
        client.head_object.side_effect = head
        objects.add(key)
        self.assertEqual(restarted.sweep_revoked(), dict(pending=0, verified=1))
        self.assertEqual(objects, {"unrelated"})
        with self.assertRaises(ValueError):
            restarted.grants(self.lease, now + 600)

    def test_parallel_sweep_is_scoped_and_bounded(self):
        import threading

        client = Mock()
        now = 100
        store = PrivateStore(client, "test", self.job, journal=self.db, clock=lambda: now)
        store.revoke(self.lease)
        store.revoke(self.db.claim(self.key, "second")[0])
        client.reset_mock()
        for value in (0, True, 9, 1.5):
            with self.assertRaises(ValueError):
                store.sweep_revoked(concurrency=value)
        self.assertEqual(store.sweep_revoked(concurrency=2), dict(pending=2, verified=0))
        client.delete_object.assert_not_called()
        now += 661
        overlap = threading.Barrier(2, timeout=5)
        client.delete_object.side_effect = lambda **kwargs: overlap.wait()
        missing = OSError()
        missing.response = {"Error": {"Code": "404"}}
        client.head_object.side_effect = missing
        self.assertEqual(store.sweep_revoked(concurrency=2), dict(pending=0, verified=2))
        self.assertEqual(client.head_object.call_count, 2)
        client.head_object.side_effect = [OSError("private"), {}]
        with self.assertRaisesRegex(OSError, "transfer errors=1, objects remaining=1"):
            store.sweep_revoked(concurrency=2)

    def test_sweep_continues_after_delete_failure(self):
        client = Mock()
        now = 100
        store = PrivateStore(client, "test", self.job, journal=self.db, clock=lambda: now)
        store.revoke(self.lease)
        store.revoke(self.db.claim(self.key, "second")[0])
        now += 661
        client.delete_object.side_effect = [OSError("private"), None]
        client.head_object.return_value = {}
        with self.assertRaisesRegex(OSError, "transfer errors=1, objects remaining=1"):
            store.sweep_revoked()
        client.head_object.assert_called_once()

        # A transport timeout can have an explicit null response.
        timeout = TimeoutError("sensitive endpoint")
        timeout.response = None
        client.delete_object.side_effect = None
        client.head_object.reset_mock()
        client.head_object.side_effect = [timeout, {}]
        with self.assertRaisesRegex(OSError, "transfer errors=1, objects remaining=1"):
            store.sweep_revoked()
        self.assertEqual(client.head_object.call_count, 2)
