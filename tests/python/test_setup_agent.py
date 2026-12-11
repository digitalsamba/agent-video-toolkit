import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import setup_agent  # noqa: E402


def _make_fake_repo(root: Path) -> Path:
    """Create a minimal fake toolkit checkout for isolated setup tests."""
    (root / "_internal").mkdir(parents=True, exist_ok=True)
    (root / ".claude").mkdir(parents=True, exist_ok=True)
    (root / "_internal" / "toolkit-registry.json").write_text(
        json.dumps({"name": "agent-video-toolkit"}, indent=2),
        encoding="utf-8",
    )
    return root


def _mock_prereqs(uv_ok: bool = True, node_ok: bool = True) -> dict:
    checks = [
        {"name": "uv", "required": True, "ok": uv_ok, "detail": "uv 0.11.0" if uv_ok else "Install uv"},
        {"name": "Node.js", "required": True, "ok": node_ok, "detail": "v24.0.0" if node_ok else "Install Node"},
        {"name": "FFmpeg", "required": False, "ok": False, "detail": "not installed"},
    ]
    return {
        "ready": uv_ok and node_ok,
        "checks": checks,
        "missing_required": [c["name"] for c in checks if c["required"] and not c["ok"]],
        "missing_optional": [c["name"] for c in checks if not c["required"] and not c["ok"]],
    }


class SetupAgentTests(unittest.TestCase):
    def _run_cli(self, argv: list[str], prereqs: dict | None = None) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with (
            patch.object(setup_agent, "check_local_prerequisites", return_value=prereqs or _mock_prereqs()),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = setup_agent.run(argv)
        return code, out.getvalue(), err.getvalue()

    def test_detect_mode_reports_prereqs_and_agents_without_installing(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _make_fake_repo(Path(tmp) / "repo")
            with patch.object(
                setup_agent.shutil,
                "which",
                side_effect=lambda name: f"/usr/bin/{name}" if name in ("claude", "opencode") else None,
            ):
                code, stdout, stderr = self._run_cli(
                    ["--detect", "--repo-root", str(fake_repo), "--json"],
                    prereqs=_mock_prereqs(uv_ok=False, node_ok=True),
                )
            self.assertEqual(0, code, stderr)
            data = json.loads(stdout)
            self.assertTrue(data["ok"])
            self.assertFalse(data["prerequisites"]["ready"])
            self.assertEqual(["uv"], data["prerequisites"]["missing_required"])
            self.assertEqual(["FFmpeg"], data["prerequisites"]["missing_optional"])
            installed = {a["agent"] for a in data["detected_agents"] if a["installed"]}
            self.assertEqual({"claude", "opencode"}, installed)

    def test_missing_agent_and_detect_exits_2_with_hint(self):
        code, stdout, stderr = self._run_cli(["--skip-verify"])
        self.assertEqual(2, code)
        self.assertEqual("", stdout)
        self.assertIn("--agent", stderr)
        self.assertIn("--detect", stderr)

    def test_conflicting_flags_exit_2(self):
        code, _, stderr = self._run_cli(["--agent", "mcp", "--allow-submit", "--skip-verify"])
        self.assertEqual(2, code)
        self.assertIn("--allow-submit", stderr)

    def test_opencode_create_idempotent_preview_diff_merge_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            workdir = base / "workdir"
            workdir.mkdir()

            # Dry-run shows planned config without writing the file.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--dry-run",
            ])
            self.assertEqual(0, code)
            self.assertIn("would_create", out)
            self.assertIn(fake_repo.resolve().as_posix(), out)
            config_file = workdir / "opencode.json"
            self.assertFalse(config_file.exists())

            # First write creates opencode.json with the real checkout POSIX path.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--json",
            ])
            self.assertEqual(0, code)
            data = json.loads(out)
            self.assertEqual("created", data["result"]["status"])
            self.assertTrue(config_file.exists())

            written = json.loads(config_file.read_text(encoding="utf-8"))
            cmd = written["mcp"]["toolkit"]["command"]
            self.assertEqual(fake_repo.resolve().as_posix(), cmd[4])
            self.assertEqual("allow", written["permission"]["toolkit_video_estimate"])
            self.assertNotIn("toolkit_video_submit", written["permission"])

            # Second run is idempotent even without --force.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--json",
            ])
            self.assertEqual(0, code)
            self.assertEqual("up_to_date", json.loads(out)["result"]["status"])

            # Add an unrelated MCP server and custom key, then test overwrite guard.
            written["mcp"]["other"] = {"type": "local", "command": ["echo", "hi"]}
            written["custom_key"] = True
            config_file.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")

            # Without --force, refuses to overwrite AND shows the planned diff first.
            code, _, stderr = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--allow-submit",
            ])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn('+    "toolkit_video_submit": "allow"', stderr)
            self.assertIn("--force", stderr)
            # File must remain unchanged before --force is given.
            unchanged = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertNotIn("toolkit_video_submit", unchanged["permission"])

            # JSON error output also includes the diff and planned_config.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--allow-submit",
                "--json",
            ])
            self.assertEqual(1, code)
            err_json = json.loads(out)
            self.assertFalse(err_json["ok"])
            self.assertIn("toolkit_video_submit", err_json["diff"])
            self.assertEqual("allow", err_json["planned_config"]["permission"]["toolkit_video_submit"])

            # With --force, merges toolkit entry while preserving unrelated keys and reports diff.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--allow-submit",
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            upd = json.loads(out)
            self.assertEqual("updated", upd["result"]["status"])
            self.assertIn("toolkit_video_submit", upd["result"]["diff"])
            merged = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertIn("other", merged["mcp"])
            self.assertTrue(merged["custom_key"])
            self.assertEqual("allow", merged["permission"]["toolkit_video_submit"])

            # Reset removes toolkit entries while preserving unrelated keys.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--reset",
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            self.assertEqual("updated", json.loads(out)["result"]["status"])
            after_reset = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertNotIn("toolkit", after_reset["mcp"])
            self.assertIn("other", after_reset["mcp"])
            self.assertNotIn("toolkit_video_submit", after_reset.get("permission", {}))

    def test_opencode_print_outputs_pure_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _make_fake_repo(Path(tmp) / "repo")
            code, out, stderr = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--print",
                "--skip-verify",
            ])
            self.assertEqual(0, code, stderr)
            parsed = json.loads(out)
            self.assertIn("mcp", parsed)
            self.assertEqual(fake_repo.resolve().as_posix(), parsed["mcp"]["toolkit"]["command"][4])

    def test_opencode_guards_writing_inside_checkout_without_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _make_fake_repo(Path(tmp) / "repo")
            with patch.object(setup_agent.Path, "cwd", return_value=fake_repo):
                code, _, stderr = self._run_cli([
                    "--agent", "opencode",
                    "--repo-root", str(fake_repo),
                    "--skip-verify",
                ])
            self.assertEqual(2, code)
            self.assertIn("--target", stderr)
            self.assertFalse((fake_repo / "opencode.json").exists())

    def test_mcp_print_diff_preview_merge_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            mcp_file = base / "client-mcp.json"
            mcp_file.write_text(
                json.dumps({"mcpServers": {"existing": {"command": "node", "args": ["srv.js"]}}}, indent=2) + "\n",
                encoding="utf-8",
            )

            # Print without writing
            code, out, _ = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--print",
                "--skip-verify",
            ])
            self.assertEqual(0, code)
            parsed = json.loads(out)
            self.assertIn("agent-video-toolkit", parsed["mcpServers"])
            self.assertEqual(fake_repo.resolve().as_posix(), parsed["mcpServers"]["agent-video-toolkit"]["args"][3])

            # Without --force, previews diff and leaves existing file untouched.
            code, _, stderr = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--target", str(mcp_file),
            ])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("agent-video-toolkit", stderr)
            self.assertNotIn("agent-video-toolkit", json.loads(mcp_file.read_text(encoding="utf-8"))["mcpServers"])

            # Merge into existing file with --force
            code, out, _ = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--target", str(mcp_file),
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            self.assertEqual("updated", json.loads(out)["result"]["status"])
            merged = json.loads(mcp_file.read_text(encoding="utf-8"))
            self.assertIn("existing", merged["mcpServers"])
            self.assertIn("agent-video-toolkit", merged["mcpServers"])

            # Reset removes only agent-video-toolkit
            code, out, _ = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--target", str(mcp_file),
                "--reset",
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            after = json.loads(mcp_file.read_text(encoding="utf-8"))
            self.assertIn("existing", after["mcpServers"])
            self.assertNotIn("agent-video-toolkit", after["mcpServers"])

    def test_merge_into_a_users_opencode_json_leaves_their_policy_alone(self):
        """OpenCode applies the last matching rule, so a "*": "deny" added after the
        user's own allows would turn them off. A merge adds only the toolkit's rules,
        and a reset gives the user back the permissions they had."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            config_file = base / "opencode.json"
            users = {"model": "some/model", "permission": {"bash": "allow", "edit": "allow"}}
            config_file.write_text(json.dumps(users, indent=2) + "\n", encoding="utf-8")
            common = ["--agent", "opencode", "--repo-root", str(fake_repo), "--target", str(config_file)]

            code, _, stderr = self._run_cli([*common, "--force"])
            self.assertEqual(0, code, stderr)
            merged = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertEqual(
                {"bash": "allow", "edit": "allow", "toolkit_video_estimate": "allow",
                 "toolkit_video_status": "allow", "toolkit_video_result": "allow"},
                merged["permission"],
            )
            self.assertIn("toolkit", merged["mcp"])

            code, _, stderr = self._run_cli([*common, "--reset", "--force"])
            self.assertEqual(0, code, stderr)
            self.assertEqual(users, json.loads(config_file.read_text(encoding="utf-8")))

    def test_reset_shows_the_diff_and_changes_nothing_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            workdir = base / "workdir"
            common = ["--agent", "opencode", "--repo-root", str(fake_repo), "--target", str(workdir)]
            self.assertEqual(0, self._run_cli(common)[0])
            config_file = workdir / "opencode.json"
            before = config_file.read_text(encoding="utf-8")

            # A file holding only toolkit entries would be deleted: refused, diff shown.
            code, _, stderr = self._run_cli([*common, "--reset"])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("--reset --force", stderr)
            self.assertEqual(before, config_file.read_text(encoding="utf-8"))

            code, out, _ = self._run_cli([*common, "--reset", "--dry-run", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("would_remove", json.loads(out)["result"]["status"])
            self.assertTrue(config_file.exists())

            code, out, _ = self._run_cli([*common, "--reset", "--force", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("removed", json.loads(out)["result"]["status"])
            self.assertFalse(config_file.exists())

            # The generic MCP file is held to the same rule.
            mcp_file = base / "mcp.json"
            mcp_file.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}) + "\n", encoding="utf-8")
            mcp = ["--agent", "mcp", "--repo-root", str(fake_repo), "--target", str(mcp_file)]
            self.assertEqual(0, self._run_cli([*mcp, "--force"])[0])
            merged = mcp_file.read_text(encoding="utf-8")
            code, _, stderr = self._run_cli([*mcp, "--reset"])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertEqual(merged, mcp_file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
