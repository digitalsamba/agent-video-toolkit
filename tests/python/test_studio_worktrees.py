"""Only disposable repositories and synthetic files."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import studio_storage as storage


def allocated(path):
    info = path.stat()
    return info.st_blocks * 512 if hasattr(info, "st_blocks") else info.st_size


class WorktreeStorage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.root = self.work / "local"
        self.root.mkdir()
        self.second = self.work / "other checkout"

    def record(self, path, *flags):
        return b"worktree " + os.fsencode(path) + b"\0" + b"\0".join(
            [b"HEAD " + b"a" * 40, *flags]
        ) + b"\0\0"

    def put(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"sample" * 1024)
        return path

    def test_nested_checkout_and_hard_link_count_once(self):
        nested = self.root / "scratch/private work"
        item = self.put(self.root / "projects/first.bin")
        self.put(nested / "tracked.bin")
        separate = self.put(nested / "scratch/second.bin")
        os.link(item, nested / "scratch/shared.bin")
        listing = self.record(nested, b"detached") + self.record(self.root)
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root)
        first, second = report["worktrees"]
        self.assertTrue(first["current"])
        self.assertEqual(first["projects_bytes"], allocated(item))
        self.assertEqual(first["scratch_bytes"], 0)
        self.assertEqual(second["scratch_bytes"], allocated(separate))
        self.assertEqual(report["measured_bytes"], allocated(item) + allocated(separate))
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_nul_records_keep_path_and_hide_lock_reason(self):
        folder = self.work / "name\nworktree private"
        listing = self.record(self.root) + self.record(folder, b"locked secret\nworktree fake")
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root, details=True)
        self.assertEqual(len(report["worktrees"]), 2)
        second = report["worktrees"][1]
        self.assertEqual(second["path"], str(folder))
        self.assertEqual(second["status"], "unavailable")
        self.assertTrue(second["locked"])
        self.assertNotIn("secret", json.dumps(report))

    def test_bare_and_prunable_paths_are_not_scanned(self):
        self.put(self.second / "projects/file")
        listing = (self.record(self.root) + self.record(self.second, b"prunable message")
                   + self.record(self.work / "bare", b"bare"))
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["measured_bytes"], 0)
        self.assertEqual({row["status"] for row in report["worktrees"]},
                         {"prunable", "bare", "measured"})

    @unittest.skipUnless(os.name == "posix", "requires symbolic links")
    def test_links_do_not_pull_in_other_directories(self):
        external = self.put(self.work / "private/movie")
        (self.root / "projects").symlink_to(external.parent, target_is_directory=True)
        (self.root / "scratch").mkdir()
        (self.root / "scratch/link").symlink_to(external)
        (self.root / "scratch/linked").symlink_to(external.parent, target_is_directory=True)
        with patch.object(subprocess, "check_output", return_value=self.record(self.root)):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["measured_bytes"], 0)
        self.assertEqual(report["worktrees"][0]["status"], "partial")

    def test_failed_directory_read_is_partial(self):
        self.put(self.root / "scratch/movie")
        with patch.object(subprocess, "check_output", return_value=self.record(self.root)), \
                patch.object(Path, "iterdir", side_effect=PermissionError("private")):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["worktrees"][0]["status"], "partial")
        self.assertNotIn("private", json.dumps(report))

    def test_failure_does_not_fall_back_to_the_wrong_checkout(self):
        for result in (b"", self.record(self.second), b"bad record"):
            with patch.object(subprocess, "check_output", return_value=result), self.assertRaises(ValueError):
                storage.worktree_usage(self.root)
        with patch.object(subprocess, "check_output", side_effect=FileNotFoundError), self.assertRaises(ValueError):
            storage.worktree_usage(self.root)

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_actual_linked_checkout_and_locked_worktree(self):
        def git(*args):
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "-c", "commit.gpgSign=false", "-c", "core.hooksPath=" + str(self.work / "none"),
                            *args], cwd=self.root, capture_output=True, check=True)

        git("init")
        git("commit", "--allow-empty", "-m", "fixture")
        git("worktree", "add", "--detach", str(self.second), "HEAD")
        git("worktree", "lock", "--reason", "private fixture", str(self.second))
        film = self.put(self.second / "projects/test/film.mov")
        before = film.stat().st_mtime_ns
        report = storage.worktree_usage(self.root)
        self.assertEqual(len(report["worktrees"]), 2)
        self.assertTrue(report["worktrees"][1]["locked"])
        self.assertEqual(report["measured_bytes"], allocated(film))
        self.assertEqual(film.stat().st_mtime_ns, before)
        self.assertNotIn("private fixture", json.dumps(report))
