#!/usr/bin/env python3
"""Unified agent setup CLI for agent-video-toolkit.

Generates OpenCode and stdio MCP client configurations using the real local
checkout path on macOS, Linux and Windows, and reports local prerequisite
status without installing software on the user's behalf.

Examples:
  uv run scripts/setup_agent.py --detect
  uv run scripts/setup_agent.py --agent opencode --target ../my-video-workdir
  uv run scripts/setup_agent.py --agent opencode --target ../my-video-workdir --dry-run
  uv run scripts/setup_agent.py --agent opencode --print
  uv run scripts/setup_agent.py --agent mcp
  uv run scripts/setup_agent.py --agent mcp --target ~/.cursor/mcp.json --force
  uv run scripts/setup_agent.py --agent opencode --target ../my-video-workdir --reset --force
"""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_TOOLS_DIR = SCRIPTS_DIR.parent / "tools"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(REPO_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_TOOLS_DIR))

from _migrate_common import find_repo_root  # noqa: E402
import verify_setup  # noqa: E402

try:
    from win_encoding import ensure_utf8_output  # noqa: E402
except ImportError:
    def ensure_utf8_output() -> None:
        pass


SUPPORTED_AGENTS = ("opencode", "mcp")

AGENT_BINARIES = (
    ("claude", "claude", "Claude Code"),
    ("codex", "codex", "Codex CLI"),
    ("kiro", "kiro-cli", "Kiro CLI"),
    ("opencode", "opencode", "OpenCode"),
)

OPENCODE_BASE_PERMISSIONS: dict[str, str] = {
    "*": "deny",
    "read": "allow",
    "external_directory": "deny",
}

OPENCODE_READONLY_TOOLS = (
    "video_estimate",
    "video_status",
    "video_result",
)

OPENCODE_SUBMIT_TOOLS = (
    "video_submit",
    "video_cancel",
    "video_resume",
)

USAGE_EXAMPLES = """\
Examples:
  uv run scripts/setup_agent.py --detect
  uv run scripts/setup_agent.py --agent opencode --target ../video-workdir
  uv run scripts/setup_agent.py --agent opencode --target ../video-workdir --dry-run
  uv run scripts/setup_agent.py --agent opencode --print
  uv run scripts/setup_agent.py --agent mcp
  uv run scripts/setup_agent.py --agent mcp --target /path/to/mcp.json --force
  uv run scripts/setup_agent.py --agent opencode --target ../video-workdir --reset --force
"""


class SetupError(Exception):
    """Expected operational or usage failure with an explicit exit code."""

    def __init__(
        self,
        message: str,
        exit_code: int = 1,
        hint: str | None = None,
        preview: str | None = None,
        planned_config: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code
        self.hint = hint
        self.preview = preview
        self.planned_config = planned_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="setup_agent.py",
        description="Generate OpenCode or MCP client configs for agent-video-toolkit and check prerequisites.",
        epilog=USAGE_EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--agent",
        choices=SUPPORTED_AGENTS,
        default=None,
        help="Client to configure (opencode, mcp).",
    )
    parser.add_argument(
        "--detect",
        action="store_true",
        help="Detect installed coding agents and report local prerequisites without changing files.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Toolkit repository root. Auto-detected by default.",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=None,
        help="Target directory or JSON file for opencode (opencode.json) or mcp config.",
    )
    parser.add_argument(
        "--allow-submit",
        action="store_true",
        help="For opencode: also allow submit, cancel and resume MCP tools (read-only by default).",
    )
    parser.add_argument(
        "--server-name",
        default=None,
        help="MCP server key name (default: 'toolkit' for opencode, 'agent-video-toolkit' for mcp).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Write changes to an existing config file (a merge, or with --reset a removal) after showing the diff.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned config or diff without writing or removing files.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Remove toolkit entries from an existing opencode.json or MCP config file (shows the diff; --force applies it).",
    )
    parser.add_argument(
        "--print",
        dest="print_only",
        action="store_true",
        help="Print the generated JSON config to stdout without writing a file.",
    )
    parser.add_argument(
        "--skip-verify",
        action="store_true",
        help="Skip local prerequisite checks.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a structured JSON summary to stdout.",
    )
    return parser


def check_local_prerequisites() -> dict[str, Any]:
    """Report Node, uv, git, Python, FFmpeg and local Python environment status."""
    base_checks = verify_setup.check_prerequisites()
    checks: list[dict[str, Any]] = []

    uv_ok, uv_ver = verify_setup.check_command(["uv", "--version"])
    checks.append({
        "name": "uv",
        "required": True,
        "ok": uv_ok,
        "detail": uv_ver if uv_ok else "Install from https://docs.astral.sh/uv/",
    })

    git_ok, git_ver = verify_setup.check_command(["git", "--version"])
    checks.append({
        "name": "git",
        "required": False,
        "ok": git_ok,
        "detail": git_ver if git_ok else "Install from https://git-scm.com/",
    })

    existing_names = {c["name"] for c in checks}
    for item in base_checks:
        if item["name"] not in existing_names:
            checks.append(item)

    ready = all(c["ok"] for c in checks if c.get("required"))
    missing_required = [c["name"] for c in checks if c.get("required") and not c["ok"]]
    missing_optional = [c["name"] for c in checks if not c.get("required") and not c["ok"]]
    return {
        "ready": ready,
        "checks": checks,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
    }


def detect_installed_agents() -> list[dict[str, Any]]:
    """Detect coding agent CLIs available on PATH."""
    detected: list[dict[str, Any]] = []
    for agent_id, binary, label in AGENT_BINARIES:
        path = shutil.which(binary)
        detected.append({
            "agent": agent_id,
            "binary": binary,
            "label": label,
            "installed": path is not None,
            "path": path,
        })
    return detected


def build_mcp_command(repo_root: Path) -> list[str]:
    """Return the uv command argv that runs the toolkit MCP server."""
    return [
        "uv",
        "run",
        "--locked",
        "--directory",
        repo_root.resolve().as_posix(),
        "--extra",
        "mcp",
        "tools/video_mcp.py",
    ]


def build_opencode_config(
    repo_root: Path,
    server_name: str = "toolkit",
    allow_submit: bool = False,
) -> dict[str, Any]:
    """Build an opencode.json document matching docs/opencode.md."""
    permissions = dict(OPENCODE_BASE_PERMISSIONS)
    for tool in OPENCODE_READONLY_TOOLS:
        permissions[f"{server_name}_{tool}"] = "allow"
    if allow_submit:
        for tool in OPENCODE_SUBMIT_TOOLS:
            permissions[f"{server_name}_{tool}"] = "allow"

    return {
        "mcp": {
            server_name: {
                "type": "local",
                "command": build_mcp_command(repo_root),
            }
        },
        "permission": permissions,
    }


def build_generic_mcp_config(
    repo_root: Path,
    server_name: str = "agent-video-toolkit",
) -> dict[str, Any]:
    """Build a standard mcpServers JSON document for stdio MCP clients."""
    cmd = build_mcp_command(repo_root)
    return {
        "mcpServers": {
            server_name: {
                "command": cmd[0],
                "args": cmd[1:],
            }
        }
    }


def resolve_opencode_path(target: Path | None, repo_root: Path) -> Path:
    """Resolve the target opencode.json file path, guarding the toolkit checkout."""
    if target is None:
        cwd = Path.cwd().resolve()
        if cwd == repo_root.resolve():
            raise SetupError(
                "Pass --target <workdir> so opencode.json is created outside the toolkit checkout, "
                "or pass --print to inspect the JSON.",
                exit_code=2,
                hint="uv run scripts/setup_agent.py --agent opencode --target ../video-workdir",
            )
        return cwd / "opencode.json"

    resolved = target.expanduser().resolve()
    if resolved.suffix.lower() == ".json":
        return resolved
    return resolved / "opencode.json"


def _format_json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2) + "\n"


def _unified_diff(path: Path, before_text: str, after_text: str) -> str:
    lines = difflib.unified_diff(
        before_text.splitlines(keepends=True),
        after_text.splitlines(keepends=True),
        fromfile=f"{path} (current)",
        tofile=f"{path} (planned)",
    )
    return "".join(lines).rstrip("\n")


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _read_json_object(path: Path) -> tuple[str, dict[str, Any]]:
    raw_text = path.read_text(encoding="utf-8")
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SetupError(
            f"Existing JSON file is not valid JSON: {path} ({exc})",
            exit_code=1,
        ) from exc
    if not isinstance(parsed, dict):
        raise SetupError(
            f"Existing JSON file must contain a top-level object: {path}",
            exit_code=1,
        )
    return raw_text, parsed


def _merge_opencode_config(
    existing: dict[str, Any],
    desired: dict[str, Any],
    server_name: str,
    allow_submit: bool,
) -> dict[str, Any]:
    merged = copy.deepcopy(existing)

    mcp = merged.get("mcp")
    if mcp is None:
        mcp = {}
    elif not isinstance(mcp, dict):
        raise SetupError("Existing opencode.json has a non-object 'mcp' field.", exit_code=1)
    mcp[server_name] = copy.deepcopy(desired["mcp"][server_name])
    merged["mcp"] = mcp

    permission = merged.get("permission")
    if permission is None:
        permission = {}
    elif not isinstance(permission, dict):
        raise SetupError("Existing opencode.json has a non-object 'permission' field.", exit_code=1)
    # Only the toolkit's own tool rules go into a file the user already has. The base
    # rules ("*": "deny" and the rest) would change their policy for every tool, and
    # OpenCode applies the last matching rule, so a deny added after their allows wins.
    for key, value in desired["permission"].items():
        if key not in OPENCODE_BASE_PERMISSIONS:
            permission[key] = value
    if not allow_submit:
        for tool in OPENCODE_SUBMIT_TOOLS:
            permission.pop(f"{server_name}_{tool}", None)
    merged["permission"] = permission
    return merged


def _reset_opencode_config(
    existing: dict[str, Any],
    server_name: str,
) -> tuple[dict[str, Any] | None, bool]:
    """Remove the toolkit entry from opencode.json. Returns (remaining_or_None, changed)."""
    updated = copy.deepcopy(existing)
    changed = False

    mcp = updated.get("mcp")
    if isinstance(mcp, dict) and server_name in mcp:
        del mcp[server_name]
        changed = True
        if not mcp:
            del updated["mcp"]

    permission = updated.get("permission")
    if isinstance(permission, dict):
        prefix = f"{server_name}_video_"
        for key in list(permission.keys()):
            if key.startswith(prefix):
                del permission[key]
                changed = True
        if changed and permission == OPENCODE_BASE_PERMISSIONS and "mcp" not in updated:
            del updated["permission"]
        elif not permission:
            del updated["permission"]

    if not updated:
        return None, changed
    return updated, changed


def _merge_generic_mcp_config(
    existing: dict[str, Any],
    desired: dict[str, Any],
    server_name: str,
) -> dict[str, Any]:
    merged = copy.deepcopy(existing)
    servers = merged.get("mcpServers")
    if servers is None:
        servers = {}
    elif not isinstance(servers, dict):
        raise SetupError("Existing MCP config has a non-object 'mcpServers' field.", exit_code=1)
    servers[server_name] = copy.deepcopy(desired["mcpServers"][server_name])
    merged["mcpServers"] = servers
    return merged


def _reset_generic_mcp_config(
    existing: dict[str, Any],
    server_name: str,
) -> tuple[dict[str, Any] | None, bool]:
    updated = copy.deepcopy(existing)
    changed = False
    servers = updated.get("mcpServers")
    if isinstance(servers, dict) and server_name in servers:
        del servers[server_name]
        changed = True
        if not servers:
            del updated["mcpServers"]
    if not updated:
        return None, changed
    return updated, changed


def _write_or_preview_config(
    *,
    agent: str,
    config_path: Path,
    desired: dict[str, Any],
    merge_fn,
    force: bool,
    dry_run: bool,
    server_name: str,
    next_steps: list[str] | None = None,
) -> dict[str, Any]:
    diff_text: str | None = None

    if config_path.exists():
        existing_text, existing = _read_json_object(config_path)
        merged = merge_fn(existing, desired)
        if merged == existing:
            return {
                "agent": agent,
                "action": "install",
                "dry_run": dry_run,
                "status": "up_to_date",
                "path": str(config_path),
                "server_name": server_name,
                "config": merged,
            }
        planned_text = _format_json(merged)
        diff_text = _unified_diff(config_path, existing_text, planned_text)
        if not force and not dry_run:
            raise SetupError(
                f"{config_path} already exists and differs from the generated toolkit config.",
                exit_code=1,
                hint=f"Review the planned changes above, then re-run with --force to write {config_path}.",
                preview=diff_text,
                planned_config=merged,
            )
        final_config = merged
        status = "would_update" if dry_run else "updated"
    else:
        final_config = desired
        planned_text = _format_json(final_config)
        status = "would_create" if dry_run else "created"

    if not dry_run:
        _atomic_write_text(config_path, planned_text)

    result: dict[str, Any] = {
        "agent": agent,
        "action": "install",
        "dry_run": dry_run,
        "status": status,
        "path": str(config_path),
        "server_name": server_name,
        "config": final_config,
    }
    if diff_text is not None:
        result["diff"] = diff_text
    if next_steps:
        result["next_steps"] = next_steps
    return result


def _reset_or_preview_config(
    *,
    agent: str,
    config_path: Path,
    reset_fn,
    force: bool,
    dry_run: bool,
    server_name: str,
) -> dict[str, Any]:
    """Remove the toolkit entries, held to the same rule as a write: show the diff,
    and change or delete the file only with --force."""
    result: dict[str, Any] = {
        "agent": agent,
        "action": "reset",
        "dry_run": dry_run,
        "path": str(config_path),
        "server_name": server_name,
    }
    if not config_path.exists():
        return {**result, "status": "missing"}
    existing_text, existing = _read_json_object(config_path)
    remaining, changed = reset_fn(existing)
    if not changed:
        return {**result, "status": "nothing_to_remove"}
    after_text = "" if remaining is None else _format_json(remaining)
    diff_text = _unified_diff(config_path, existing_text, after_text)
    if not force and not dry_run:
        what = "delete" if remaining is None else "change"
        raise SetupError(
            f"Removing the toolkit entries would {what} {config_path}.",
            exit_code=1,
            hint=f"Review the planned changes above, then re-run with --reset --force to {what} {config_path}.",
            preview=diff_text,
        )
    if not dry_run:
        if remaining is None:
            config_path.unlink()
        else:
            _atomic_write_text(config_path, after_text)
    if dry_run:
        status = "would_remove" if remaining is None else "would_update"
    else:
        status = "removed" if remaining is None else "updated"
    return {**result, "status": status, "diff": diff_text}


def setup_opencode(
    repo_root: Path,
    *,
    target: Path | None,
    server_name: str,
    allow_submit: bool,
    force: bool,
    dry_run: bool,
    reset: bool,
    print_only: bool,
) -> dict[str, Any]:
    desired = build_opencode_config(
        repo_root=repo_root,
        server_name=server_name,
        allow_submit=allow_submit,
    )

    if print_only:
        return {
            "agent": "opencode",
            "action": "print",
            "dry_run": dry_run,
            "status": "printed",
            "server_name": server_name,
            "config": desired,
        }

    config_path = resolve_opencode_path(target, repo_root)

    if reset:
        return _reset_or_preview_config(
            agent="opencode",
            config_path=config_path,
            reset_fn=lambda existing: _reset_opencode_config(existing, server_name),
            force=force,
            dry_run=dry_run,
            server_name=server_name,
        )

    return _write_or_preview_config(
        agent="opencode",
        config_path=config_path,
        desired=desired,
        merge_fn=lambda existing, target_cfg: _merge_opencode_config(
            existing, target_cfg, server_name, allow_submit
        ),
        force=force,
        dry_run=dry_run,
        server_name=server_name,
        next_steps=[
            f"Run `opencode mcp list` from {config_path.parent}",
            f"Confirm `{server_name}` is connected, then ask OpenCode to estimate a video job spec.",
        ],
    )


def setup_mcp(
    repo_root: Path,
    *,
    target: Path | None,
    server_name: str,
    force: bool,
    dry_run: bool,
    reset: bool,
    print_only: bool,
) -> dict[str, Any]:
    desired = build_generic_mcp_config(repo_root=repo_root, server_name=server_name)

    if print_only or (target is None and not reset):
        return {
            "agent": "mcp",
            "action": "print",
            "dry_run": dry_run,
            "status": "printed",
            "server_name": server_name,
            "config": desired,
        }

    if target is None:
        raise SetupError(
            "--reset with --agent mcp requires --target <path-to-mcp-config.json>.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent mcp --target ~/.cursor/mcp.json --reset --force",
        )

    config_path = target.expanduser().resolve()
    if config_path.is_dir():
        config_path = config_path / "mcp.json"

    if reset:
        return _reset_or_preview_config(
            agent="mcp",
            config_path=config_path,
            reset_fn=lambda existing: _reset_generic_mcp_config(existing, server_name),
            force=force,
            dry_run=dry_run,
            server_name=server_name,
        )

    return _write_or_preview_config(
        agent="mcp",
        config_path=config_path,
        desired=desired,
        merge_fn=lambda existing, target_cfg: _merge_generic_mcp_config(
            existing, target_cfg, server_name
        ),
        force=force,
        dry_run=dry_run,
        server_name=server_name,
    )


def validate_args(args: argparse.Namespace) -> None:
    if not args.detect and args.agent is None:
        raise SetupError(
            "Specify --agent <opencode|mcp> or --detect.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --detect",
        )

    if args.allow_submit and args.agent != "opencode":
        raise SetupError(
            "--allow-submit only applies to --agent opencode.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent opencode --target ../workdir --allow-submit",
        )

    if args.print_only and args.agent not in ("opencode", "mcp"):
        raise SetupError(
            "--print only applies to --agent opencode or --agent mcp.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent mcp --print",
        )


def format_human_report(payload: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"repo_root: {payload['repo_root']}")

    if "prerequisites" in payload:
        prereqs = payload["prerequisites"]
        lines.append("")
        lines.append("Prerequisites:")
        for item in prereqs["checks"]:
            mark = "[x]" if item["ok"] else "[ ]"
            req = " (required)" if item.get("required") else ""
            lines.append(f"  {mark} {item['name']}{req}: {item['detail']}")

    if "detected_agents" in payload:
        lines.append("")
        lines.append("Detected agent CLIs:")
        for item in payload["detected_agents"]:
            mark = "[x]" if item["installed"] else "[ ]"
            detail = item["path"] if item["installed"] else "not on PATH"
            lines.append(f"  {mark} {item['label']} ({item['binary']}): {detail}")

    result = payload.get("result")
    if result:
        agent = result["agent"]
        lines.append("")
        lines.append(f"Agent setup ({agent}): {result['status']}")
        if "path" in result:
            lines.append(f"  config: {result['path']}")
        if result.get("diff"):
            lines.append("")
            lines.append("Changes:")
            lines.append(result["diff"])
        elif (result.get("action") == "print" or result.get("status") == "would_create") and "config" in result:
            lines.append("")
            lines.append(json.dumps(result["config"], indent=2))
        if result.get("next_steps"):
            lines.append("")
            lines.append("Next steps:")
            for step in result["next_steps"]:
                lines.append(f"  - {step}")

    return "\n".join(lines)


def run(argv: list[str] | None = None) -> int:
    ensure_utf8_output()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        validate_args(args)
        try:
            repo_root = find_repo_root(args.repo_root)
        except SystemExit as exc:
            raise SetupError(str(exc), exit_code=1) from exc

        payload: dict[str, Any] = {
            "ok": True,
            "repo_root": str(repo_root),
        }

        if not args.skip_verify:
            payload["prerequisites"] = check_local_prerequisites()

        if args.detect:
            payload["detected_agents"] = detect_installed_agents()

        if args.agent == "opencode":
            payload["result"] = setup_opencode(
                repo_root,
                target=args.target,
                server_name=args.server_name or "toolkit",
                allow_submit=args.allow_submit,
                force=args.force,
                dry_run=args.dry_run,
                reset=args.reset,
                print_only=args.print_only,
            )
        elif args.agent == "mcp":
            payload["result"] = setup_mcp(
                repo_root,
                target=args.target,
                server_name=args.server_name or "agent-video-toolkit",
                force=args.force,
                dry_run=args.dry_run,
                reset=args.reset,
                print_only=args.print_only,
            )

        if args.json:
            print(json.dumps(payload, indent=2))
        elif args.print_only and payload.get("result", {}).get("config") is not None:
            print(json.dumps(payload["result"]["config"], indent=2))
        else:
            print(format_human_report(payload))
        return 0

    except SetupError as exc:
        if args.json:
            err_obj: dict[str, Any] = {
                "ok": False,
                "error": exc.message,
                "exit_code": exc.exit_code,
            }
            if exc.preview:
                err_obj["diff"] = exc.preview
            if exc.planned_config is not None:
                err_obj["planned_config"] = exc.planned_config
            if exc.hint:
                err_obj["hint"] = exc.hint
            print(json.dumps(err_obj, indent=2))
        else:
            print(f"Error: {exc.message}", file=sys.stderr)
            if exc.preview:
                print("\nPlanned changes:", file=sys.stderr)
                print(exc.preview, file=sys.stderr)
            if exc.hint:
                print(f"\n  {exc.hint}", file=sys.stderr)
        return exc.exit_code


def main() -> int:
    return run()


if __name__ == "__main__":
    sys.exit(main())
