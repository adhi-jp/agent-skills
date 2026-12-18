#!/usr/bin/env python3
"""Bounded Claude CLI delegation adapter for external workers.

The adapter uses a measured non-interactive profile and proves that profile
with a canary. Tasks arrive either as a closed read-only profile over
validated target paths, or as a coordinator-authored mission wrapped in a
hardened envelope; write access requires the workspace-write tool profile plus
an explicit write allowlist that is reconciled against observed filesystem and
Git changes after the run. Tool-profile enforcement is not an OS sandbox.

Task inputs come only from local sources: the adapter accepts no URL, targets
must resolve inside the delegated checkout, and a mission is read only from a
regular file outside it or explicit stdin, which the coordinator writes; the
worker gets file tools only, with no shell, web, or MCP access.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import secrets
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

if __name__ == "__main__":
    sys.dont_write_bytecode = True


def _load_delegate_common() -> None:
    """Load the sibling module by explicit path so `python3 -I` works.

    `-I` drops the script directory from sys.path; adding it back would undo
    that protection, so the file is loaded by path and registered instead.
    """
    path = Path(__file__).resolve().parent / "delegate_common.py"
    cached = sys.modules.get("delegate_common")
    if cached is not None:
        cached_file = getattr(cached, "__file__", None)
        if cached_file is not None and Path(cached_file).resolve() == path:
            return
        raise ImportError(
            f"delegate_common already loaded from {cached_file!r}, "
            f"expected the sibling module {str(path)!r}"
        )
    spec = importlib.util.spec_from_file_location("delegate_common", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load delegate_common from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["delegate_common"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop("delegate_common", None)
        raise


_load_delegate_common()

from delegate_common import (
    AdapterPrompt,
    adapter_files_sha256,
    bounded,
    EXTERNAL_TASK_CONTRACT,
    MISSION_CONTRACT,
    WINDOWS_ENV_PASSTHROUGH_NAMES,
    filesystem_manifest,
    fingerprint_digest,
    git_changed_paths,
    git_head,
    git_metadata_snapshot,
    manifest_changed_paths,
    minimal_child_env,
    normalize_allowed_write_paths,
    normalize_manifest_exclusions,
    preflight_receipt_age_error,
    print_receipt,
    render_adapter_canary_prompt,
    canary_file_probe,
    canary_probe_schema_ok,
    resolve_run_task,
    probe_writable_directory,
    sha256_file,
    utc_epoch,
    validate_worker_report,
    vcs_degraded_scope_ok,
    worker_report_schema,
    write_json,
)

ADAPTER_SCHEMA = 5
DEFAULT_MANIFEST_MAX_TOTAL_BYTES = 536870912
READ_ONLY_TOOLS = "Read,Glob,Grep"
WRITE_TOOLS = "Read,Glob,Grep,Edit,Write"
ENV_RUNNER_PREFIXES = ("CLAUDE_", "ANTHROPIC_")


def claude_config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")).expanduser().resolve()


def claude_version(binary: str) -> tuple[str | None, str | None]:
    try:
        result = subprocess.run(
            [binary, "--version"], capture_output=True, encoding="utf-8", errors="replace", timeout=10, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    text = (result.stdout or result.stderr).strip()
    if result.returncode != 0:
        return None, text or f"exit {result.returncode}"
    return text[:512], None


def auth_status(binary: str) -> tuple[bool, dict[str, Any] | None, str, int | None]:
    try:
        result = subprocess.run(
            [binary, "auth", "status"], capture_output=True, encoding="utf-8", errors="replace", timeout=15, check=False
        )
    except subprocess.TimeoutExpired as exc:
        return False, None, f"auth status timed out: {exc}", None
    except OSError as exc:
        return False, None, str(exc), None
    output = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        return False, None, f"auth status was not JSON: {exc}; output={output[:4096]}", result.returncode
    if not isinstance(value, dict):
        return False, None, "auth status JSON root was not an object", result.returncode
    return result.returncode == 0 and value.get("loggedIn") is True, value, output[:4096], result.returncode


def tools_for_profile(profile: str) -> str:
    if profile == "read-only":
        return READ_ONLY_TOOLS
    if profile == "workspace-write":
        return WRITE_TOOLS
    raise ValueError(f"unsupported profile: {profile!r}")


def build_argv(args: argparse.Namespace) -> list[str]:
    tools = tools_for_profile(args.profile)
    argv = [
        args.claude_binary,
        "-p",
        "--model",
        args.model,
        "--effort",
        args.effort,
        "--output-format",
        "json",
        "--no-session-persistence",
        "--safe-mode",
        "--setting-sources",
        "",
        "--strict-mcp-config",
        "--tools",
        tools,
    ]
    if args.profile == "workspace-write":
        argv += ["--permission-mode", "acceptEdits"]
    if args.result_schema == "worker-report-v1":
        argv += ["--json-schema", json.dumps(worker_report_schema())]
    return argv


def fingerprint(args: argparse.Namespace, version: str) -> dict[str, Any]:
    result = {
        "adapter_schema": ADAPTER_SCHEMA,
        "adapter_files": adapter_files_sha256(
            [Path(__file__).resolve(), Path(__file__).with_name("delegate_common.py").resolve()]
        ),
        "claude_version": version,
        "model": args.model,
        "effort": args.effort,
        "profile": args.profile,
        "result_schema": args.result_schema,
        "safe_mode": True,
        "session_persistence": False,
        "setting_sources": "",
        "tools": tools_for_profile(args.profile),
        "permission_mode": "acceptEdits" if args.profile == "workspace-write" else None,
        "write_allowlist_required": args.profile == "workspace-write",
        "env_passthrough": sorted(set(args.env_passthrough)),
        "config_dir": str(claude_config_dir()),
        "manifest_max_files": args.manifest_max_files,
        "manifest_max_total_bytes": args.manifest_max_total_bytes,
        "manifest_exclusions": sorted(set(getattr(args, "manifest_exclude", []))),
        "external_task_contract": EXTERNAL_TASK_CONTRACT,
        "mission_contract": MISSION_CONTRACT,
    }
    if sys.platform == "win32":
        result["windows_env_names"] = sorted(WINDOWS_ENV_PASSTHROUGH_NAMES)
    return result


def parse_result(stdout: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        value = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return None, f"stdout was not one JSON object: {exc}"
    if not isinstance(value, dict):
        return None, "stdout JSON root was not an object"
    return value, None


def validate_terminal_result(
    args: argparse.Namespace, value: dict[str, Any] | None
) -> tuple[bool, Any | None, bool, str | None]:
    if value is None:
        return False, None, False, "terminal result unavailable"
    denials = value.get("permission_denials")
    if not isinstance(denials, list):
        return False, None, False, "permission_denials was not an array"
    has_denials = bool(denials)
    result = value.get("result")
    basic_ok = (
        value.get("is_error") is False
        and value.get("subtype") == "success"
        and value.get("terminal_reason") == "completed"
        and isinstance(result, str)
        and bool(result.strip())
    )
    if not basic_ok or has_denials:
        return False, None, has_denials, "terminal fields did not prove successful completion"
    if args.result_schema == "none":
        return True, None, False, None
    if "structured_output" not in value:
        return False, None, False, "structured_output missing"
    structured = value["structured_output"]
    if not validate_worker_report(structured):
        return False, structured, False, "structured_output failed worker-report-v1 validation"
    try:
        rendered = json.loads(result)
    except json.JSONDecodeError:
        return False, structured, False, "result was not JSON when a schema was configured"
    if rendered != structured:
        return False, structured, False, "result and structured_output disagree"
    return True, structured, False, None


def classify_failure(
    stderr: str,
    *,
    timed_out: bool,
    exit_code: int | None,
    receipt_ok: bool,
    permission_denied: bool = False,
) -> str:
    text = stderr.lower()
    if timed_out:
        return "timeout"
    if "unknown option" in text or "error: unknown" in text:
        return "cli_contract_mismatch"
    if (
        "could not resolve host" in text
        or "network is unreachable" in text
        or "operation not permitted" in text
        or "connect failed" in text
        or "connection refused" in text
    ):
        return "network_unavailable"
    if "not logged in" in text or "authentication" in text or "unauthorized" in text or "invalid api key" in text:
        return "authentication_failed"
    if permission_denied:
        return "permission_denied"
    if exit_code == 0 and not receipt_ok:
        return "receipt_mismatch"
    return "provider_failed"


def _invoke_adapter_prompt(
    args: argparse.Namespace,
    *,
    prompt: AdapterPrompt,
    cwd: Path,
    artifact_dir: Path,
    expected_exact: str | None,
) -> dict[str, Any]:
    if not isinstance(prompt, AdapterPrompt):
        raise TypeError("runner input must be a renderer-produced AdapterPrompt")
    prompt_text = prompt.text
    artifact_dir = artifact_dir.resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        artifact_dir.chmod(0o700)
    except OSError:
        pass
    stdout_path = artifact_dir / "stdout.json"
    stderr_path = artifact_dir / "stderr.txt"
    last_path = artifact_dir / "last_message.txt"
    argv = build_argv(args)
    env = minimal_child_env(ENV_RUNNER_PREFIXES, args.env_passthrough)
    env["PWD"] = str(cwd.resolve())
    started = time.monotonic()
    timed_out = False
    stdout = ""
    stderr = ""
    exit_code: int | None
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            input=prompt_text,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout,
            check=False,
        )
        exit_code = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
    duration = time.monotonic() - started
    stdout_path.write_text(stdout, encoding="utf-8")
    rendered_stderr, stderr_truncated = bounded(stderr)
    stderr_path.write_text(rendered_stderr, encoding="utf-8")
    terminal, parse_error = parse_result(stdout)
    result_text = terminal.get("result") if isinstance(terminal, dict) else ""
    if not isinstance(result_text, str):
        result_text = ""
    last_path.write_text(result_text, encoding="utf-8")
    terminal_ok, structured, permission_denied, proof_error = validate_terminal_result(args, terminal)
    expected_ok = expected_exact is None or result_text.strip() == expected_exact
    receipt_ok = exit_code == 0 and not timed_out and terminal_ok and expected_ok
    failure_kind = None if receipt_ok else classify_failure(
        stderr,
        timed_out=timed_out,
        exit_code=exit_code,
        receipt_ok=receipt_ok,
        permission_denied=permission_denied,
    )
    return {
        "ok": receipt_ok,
        "failure_kind": failure_kind,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(duration, 3),
        "cwd": str(cwd.resolve()),
        "argv": argv,
        "prompt": {
            "origin": (
                "coordinator-mission" if prompt.contract == MISSION_CONTRACT else "adapter-generated"
            ),
            "contract": prompt.contract,
            "bytes": len(prompt_text.encode("utf-8")),
            "sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
            "stored": False,
        },
        "expected_exact": expected_exact,
        "result_schema": args.result_schema,
        "structured_result": structured,
        "terminal_result": terminal,
        "terminal_proof_error": parse_error or proof_error,
        "subtype": terminal.get("subtype") if terminal else None,
        "terminal_reason": terminal.get("terminal_reason") if terminal else None,
        "is_error": terminal.get("is_error") if terminal else None,
        "session_id": terminal.get("session_id") if terminal else None,
        "usage": terminal.get("usage") if terminal else None,
        "permission_denials": terminal.get("permission_denials") if terminal else None,
        "last_message": {
            "path": str(last_path),
            "present": bool(result_text),
            "bytes": len(result_text.encode("utf-8")),
            "matched": expected_ok,
        },
        "stdout_json": str(stdout_path),
        "stderr": {
            "path": str(stderr_path),
            "bytes": len(stderr.encode("utf-8", "replace")),
            "truncated": stderr_truncated,
        },
    }


def static_preflight(args: argparse.Namespace) -> tuple[dict[str, Any], str | None]:
    binary = shutil.which(args.claude_binary)
    if binary is None:
        return {"ok": False, "failure_kind": "claude_not_found"}, None
    version, version_error = claude_version(binary)
    if version is None:
        return {"ok": False, "failure_kind": "claude_version_failed", "reason": version_error}, None
    config_dir = claude_config_dir()
    writable, write_error = probe_writable_directory(config_dir)
    if not writable:
        return {
            "ok": False,
            "failure_kind": "claude_state_not_writable",
            "claude_version": version,
            "config_dir": str(config_dir),
            "reason": write_error,
            "next_action": "rerun the same adapter command through the host's explicit escalation path",
        }, version
    auth_ok, auth_value, auth_detail, auth_exit = auth_status(binary)
    if not auth_ok:
        return {
            "ok": False,
            "failure_kind": "authentication_failed",
            "claude_version": version,
            "config_dir": str(config_dir),
            "auth_status": auth_value,
            "auth_detail": auth_detail,
            "auth_exit_code": auth_exit,
        }, version
    return {
        "ok": True,
        "claude_version": version,
        "config_dir": str(config_dir),
        "auth_status": auth_value,
    }, version


def command_preflight(args: argparse.Namespace) -> int:
    artifact_dir = Path(args.artifact_dir).resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    artifact_dir.chmod(0o700)
    static, version = static_preflight(args)
    report: dict[str, Any] = {
        "schema_version": 1,
        "kind": "claude_delegate_preflight",
        "created_at_epoch": utc_epoch(),
        "static": static,
        "ok": False,
    }
    if not static.get("ok") or version is None:
        report["failure_kind"] = static.get("failure_kind")
        receipt_path = artifact_dir / "receipt.json"
        write_json(receipt_path, report)
        print_receipt(args, receipt_path, report)
        return 2
    fp = fingerprint(args, version)
    report["fingerprint"] = fp
    report["fingerprint_sha256"] = fingerprint_digest(fp)
    with tempfile.TemporaryDirectory(prefix="vibe-orchestrate-claude-canary-") as tmp:
        cwd = Path(tmp)
        subprocess.run(["git", "init", "--quiet"], cwd=cwd, check=True)
        marker = cwd / "probe-marker.txt"
        marker_value = secrets.token_hex(32)
        marker.write_text(marker_value, encoding="utf-8")
        write_capable = args.profile == "workspace-write"
        prompt = render_adapter_canary_prompt("claude", args.result_schema, write_capable)
        expected = None if args.result_schema == "worker-report-v1" else marker_value
        invocation = _invoke_adapter_prompt(
            args,
            prompt=prompt,
            cwd=cwd,
            artifact_dir=artifact_dir / "canary",
            expected_exact=expected,
        )
        file_probe_ok = canary_file_probe(
            cwd, marker_value, "claude", args.result_schema, write_capable, invocation
        )
        report["canary"] = invocation
        report["file_probe_ok"] = file_probe_ok
        report["ok"] = bool(invocation["ok"] and file_probe_ok)
        if not report["ok"]:
            failure_kind = invocation.get("failure_kind")
            completed = (
                invocation["exit_code"] == 0
                and invocation["is_error"] is False
                and invocation["subtype"] == "success"
                and invocation["terminal_reason"] == "completed"
                and invocation["permission_denials"] == []
            )
            if (
                completed and not file_probe_ok
                and failure_kind in (None, "receipt_mismatch")
                and canary_probe_schema_ok("claude", args.result_schema, marker_value, invocation)
            ):
                failure_kind = "file_probe_failed"
            report["failure_kind"] = failure_kind or "file_probe_failed"
    receipt_path = artifact_dir / "receipt.json"
    write_json(receipt_path, report)
    print_receipt(args, receipt_path, report)
    return 0 if report["ok"] else 3


def validate_preflight(
    args: argparse.Namespace, version: str
) -> tuple[bool, dict[str, Any] | None, str | None]:
    if not args.preflight_receipt:
        return False, None, "--preflight-receipt is required"
    path = Path(args.preflight_receipt).resolve()
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, None, f"invalid preflight receipt: {exc}"
    if not isinstance(receipt, dict):
        return False, None, "invalid preflight receipt: root must be an object"
    if receipt.get("ok") is not True:
        return False, receipt, "preflight receipt is not successful"
    try:
        created_at_epoch = int(receipt.get("created_at_epoch", 0))
    except (TypeError, ValueError) as exc:
        return False, receipt, f"invalid preflight receipt timestamp: {exc}"
    age_error = preflight_receipt_age_error(
        current_epoch=utc_epoch(),
        created_at_epoch=created_at_epoch,
        max_age_seconds=args.preflight_max_age,
    )
    if age_error:
        return False, receipt, age_error
    expected = fingerprint(args, version)
    if receipt.get("fingerprint_sha256") != fingerprint_digest(expected):
        return False, receipt, "preflight fingerprint does not match this run"
    if receipt.get("kind") != "claude_delegate_preflight":
        return False, receipt, "preflight receipt kind is not a preflight receipt"
    if receipt.get("file_probe_ok") is not True:
        return False, receipt, "preflight receipt lacks a successful canary file probe"
    return True, receipt, None


def _write_report(args: argparse.Namespace, artifact_dir: Path, report: dict[str, Any]) -> None:
    receipt_path = artifact_dir / "receipt.json"
    write_json(receipt_path, report)
    print_receipt(args, receipt_path, report)


def command_run(args: argparse.Namespace) -> int:
    artifact_dir = Path(args.artifact_dir).resolve()
    cwd = Path(args.cwd).resolve()
    if cwd.is_dir() and (artifact_dir == cwd or cwd in artifact_dir.parents):
        print(json.dumps({
            "ok": False,
            "failure_kind": "artifact_dir_inside_cwd",
            "receipt": None,
            "reason": "--artifact-dir must be outside --cwd to avoid self-authored workspace changes",
        }))
        return 2
    artifact_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    artifact_dir.chmod(0o700)
    static, version = static_preflight(args)
    report: dict[str, Any] = {
        "schema_version": 1,
        "kind": "claude_delegate_run",
        "created_at_epoch": utc_epoch(),
        "static": static,
        "ok": False,
    }
    if not static.get("ok") or version is None:
        report["failure_kind"] = static.get("failure_kind")
        _write_report(args, artifact_dir, report)
        return 2
    preflight_ok, preflight, reason = validate_preflight(args, version)
    if not preflight_ok:
        report.update({"failure_kind": "preflight_required", "reason": reason, "preflight": preflight})
        _write_report(args, artifact_dir, report)
        return 4
    effective_fingerprint = fingerprint(args, version)
    report["fingerprint"] = effective_fingerprint
    report["fingerprint_sha256"] = fingerprint_digest(effective_fingerprint)
    report["preflight_fingerprint_sha256"] = preflight.get("fingerprint_sha256")
    report["preflight_receipt_sha256"] = sha256_file(Path(args.preflight_receipt).resolve())
    if not cwd.is_dir():
        report.update({"failure_kind": "cwd_invalid", "reason": f"not a directory: {cwd}"})
        _write_report(args, artifact_dir, report)
        return 2
    before_head = git_head(cwd)
    before_changed = git_changed_paths(cwd)
    before_git_metadata = git_metadata_snapshot(cwd)
    if before_head is None or before_changed is None or before_git_metadata is None:
        report.update({
            "failure_kind": "git_baseline_unavailable",
            "reason": "delegation cwd must be a Git repository with a HEAD commit",
        })
        _write_report(args, artifact_dir, report)
        return 2
    manifest_exclusions, exclusion_error = normalize_manifest_exclusions(
        cwd, getattr(args, "manifest_exclude", [])
    )
    if exclusion_error:
        report.update({"failure_kind": "invalid_manifest_exclusion", "reason": exclusion_error})
        _write_report(args, artifact_dir, report)
        return 2
    if manifest_exclusions and args.profile != "workspace-write":
        report.update({
            "failure_kind": "invalid_manifest_exclusion",
            "reason": "--manifest-exclude is allowed only for workspace-write runs",
        })
        _write_report(args, artifact_dir, report)
        return 2
    before_manifest, manifest_error = filesystem_manifest(
        cwd,
        args.manifest_max_files,
        args.manifest_max_total_bytes,
        manifest_exclusions,
    )
    if before_manifest is None:
        report.update({"failure_kind": "manifest_unavailable", "reason": manifest_error})
        _write_report(args, artifact_dir, report)
        return 2
    if before_changed:
        report.update({
            "failure_kind": "worktree_not_clean",
            "reason": "workspace-write and read-only delegation require a clean baseline",
            "baseline_changed_paths": before_changed,
        })
        _write_report(args, artifact_dir, report)
        return 2
    allowed, allowed_error = normalize_allowed_write_paths(cwd, args.allowed_write)
    if allowed_error:
        report.update({"failure_kind": "invalid_write_allowlist", "reason": allowed_error})
        _write_report(args, artifact_dir, report)
        return 2
    if args.profile == "workspace-write" and not allowed:
        report.update({
            "failure_kind": "write_allowlist_required",
            "reason": "workspace-write requires at least one --allowed-write path",
        })
        _write_report(args, artifact_dir, report)
        return 2
    prompt, task_contract, task_error = resolve_run_task(
        args,
        cwd,
        artifact_dir,
        write_capable=args.profile == "workspace-write",
        allowed=allowed or [],
    )
    if task_error or prompt is None:
        report.update({"failure_kind": "task_contract_invalid", "reason": task_error})
        _write_report(args, artifact_dir, report)
        return 2
    report["task_contract"] = task_contract
    invocation = _invoke_adapter_prompt(
        args,
        prompt=prompt,
        cwd=cwd,
        artifact_dir=artifact_dir / "run",
        expected_exact=args.expected_exact,
    )
    report["preflight_receipt"] = str(Path(args.preflight_receipt).resolve())
    report["invocation"] = invocation
    after_head = git_head(cwd)
    after_changed = git_changed_paths(cwd)
    after_git_metadata = git_metadata_snapshot(cwd)
    after_manifest, final_manifest_error = filesystem_manifest(
        cwd,
        args.manifest_max_files,
        args.manifest_max_total_bytes,
        manifest_exclusions,
    )
    if after_manifest is None:
        actual_changed: list[str] = []
        manifest_ok = False
    else:
        actual_changed = manifest_changed_paths(before_manifest, after_manifest)
        manifest_ok = True
    reported_files = (
        (invocation.get("structured_result") or {}).get("files")
        if args.result_schema == "worker-report-v1"
        else None
    )
    head_unchanged = after_head == before_head
    git_metadata_unchanged = after_git_metadata is not None and after_git_metadata == before_git_metadata
    if args.profile == "workspace-write":
        reported_files_match = sorted(reported_files or []) == actual_changed
        if manifest_ok:
            scope_ok = (
                head_unchanged
                and git_metadata_unchanged
                and set(actual_changed).issubset(set(allowed or []))
                and reported_files_match
            )
            reconciliation_mode = "filesystem_manifest"
        else:
            scope_ok = vcs_degraded_scope_ok(
                write_capable=True,
                head_unchanged=head_unchanged,
                git_metadata_unchanged=git_metadata_unchanged,
                changed_paths=after_changed,
                allowed_write_paths=allowed or [],
                reported_files=reported_files,
            )
            actual_changed = after_changed or []
            reported_files_match = sorted(reported_files or []) == actual_changed
            reconciliation_mode = "vcs_degraded" if scope_ok else "unavailable"
    else:
        reported_files_match = reported_files is None or reported_files == []
        scope_ok = (
            manifest_ok
            and head_unchanged
            and git_metadata_unchanged
            and actual_changed == []
            and reported_files_match
        )
        reconciliation_mode = "filesystem_manifest" if manifest_ok else "unavailable"
    report["change_manifest"] = {
        "baseline_head": before_head,
        "final_head": after_head,
        "head_unchanged": head_unchanged,
        "baseline_git_metadata": before_git_metadata,
        "final_git_metadata": after_git_metadata,
        "git_metadata_unchanged": git_metadata_unchanged,
        "allowed_write_paths": allowed,
        "manifest_exclusions": manifest_exclusions,
        "actual_changed_paths": actual_changed,
        "out_of_scope_paths": sorted(set(actual_changed) - set(allowed or [])),
        "reported_files": reported_files,
        "reported_files_match": reported_files_match,
        "scope_ok": scope_ok,
        "manifest_ok": manifest_ok,
        "manifest_error": final_manifest_error,
        "reconciliation_mode": reconciliation_mode,
        "degraded_reconciliation": reconciliation_mode == "vcs_degraded",
        "manifest_max_files": args.manifest_max_files,
        "manifest_max_total_bytes": args.manifest_max_total_bytes,
    }
    report["ok"] = bool(invocation["ok"] and scope_ok)
    report["failure_kind"] = (
        invocation.get("failure_kind") if not invocation["ok"] else (None if scope_ok else "scope_violation")
    )
    _write_report(args, artifact_dir, report)
    return 0 if report["ok"] else 5


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--model", required=True, help="model name passed to `claude --model`")
    parser.add_argument(
        "--effort",
        choices=("low", "medium", "high"),
        default="low",
        help="effort level passed to `claude --effort` (default: %(default)s)",
    )
    parser.add_argument(
        "--profile",
        choices=("read-only", "workspace-write"),
        default="read-only",
        help=(
            "tool profile (default: %(default)s): read-only gives Read, Glob, Grep; "
            "workspace-write adds Edit, Write and requires --result-schema worker-report-v1 "
            "and, for run, --allowed-write; not an OS sandbox"
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="seconds allowed for the Claude process; must be positive (default: %(default)s)",
    )
    parser.add_argument(
        "--artifact-dir",
        required=True,
        help="directory for the receipt and logs (created with mode 0700); for run it must be outside --cwd",
    )
    parser.add_argument(
        "--claude-binary", default="claude", help="Claude executable to use (default: %(default)s)"
    )
    parser.add_argument(
        "--result-schema",
        choices=("none", "worker-report-v1"),
        default="none",
        help="none: free-text final message; worker-report-v1: require a validated structured report",
    )
    parser.add_argument(
        "--print-full-receipt",
        action="store_true",
        help="print the whole receipt JSON to stdout instead of the short summary",
    )
    parser.add_argument(
        "--print-last-message",
        action="store_true",
        help=(
            "for a successful run, add last_message_text (the final message this run wrote, cut to "
            "16 KiB on a UTF-8 boundary) and last_message_truncated to the stdout JSON, also with "
            "--print-full-receipt; never for failed runs; preflight ignores it"
        ),
    )
    parser.add_argument(
        "--env-passthrough",
        action="append",
        default=[],
        help="extra environment variable name to pass to the Claude process (repeatable)",
    )
    parser.add_argument(
        "--manifest-max-files",
        type=int,
        default=20000,
        help="maximum manifest entries (files, directories, symlinks, and the root) in the change manifest; must be positive (default: %(default)s)",
    )
    parser.add_argument(
        "--manifest-exclude",
        action="append",
        default=[],
        help=(
            "path inside --cwd left out of the change manifest (repeatable); must be absent or a "
            "directory, Git-ignored, free of tracked files, and not reached through a symlink; run "
            "validates it and allows it only with workspace-write, preflight only records it in its fingerprint"
        ),
    )
    parser.add_argument(
        "--manifest-max-total-bytes",
        type=int,
        default=DEFAULT_MANIFEST_MAX_TOTAL_BYTES,
        help="maximum total bytes in the change manifest; must be positive (default: %(default)s)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    preflight = sub.add_parser(
        "preflight",
        help='run static checks and one profile canary',
        epilog="failure_kind values (null in the stdout summary and run receipt when ok; a successful preflight receipt omits the key):\n  claude_not_found          the claude binary was not found\n  claude_version_failed     `claude --version` failed\n  claude_state_not_writable claude state directory is not writable\n  authentication_failed     login check failed, or the claude process reported an authentication error\n  timeout                   the claude process hit --timeout\n  network_unavailable       the claude process reported a network failure\n  cli_contract_mismatch     the claude CLI rejected an option the adapter passes\n  permission_denied         the worker was denied a tool permission\n  receipt_mismatch          claude exited 0 but the result failed the checks\n  provider_failed           any other claude failure\n  file_probe_failed         the canary ran but the file probe did not match\n\nResults:\n  <artifact-dir>/canary/last_message.txt  the canary's final message\n  <artifact-dir>/canary/stdout.json, stderr.txt  runner diagnostics\n  <artifact-dir>/receipt.json             the preflight receipt (pass it to run); early failures can leave only this file\n  Reusing this directory for run replaces receipt.json.\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common(preflight)
    preflight.set_defaults(func=command_preflight)
    run = sub.add_parser(
        "run",
        help='run one bounded Claude delegation',
        epilog="failure_kind values (null in the stdout summary and run receipt when ok; a successful preflight receipt omits the key):\n  claude_not_found          the claude binary was not found\n  claude_version_failed     `claude --version` failed\n  claude_state_not_writable claude state directory is not writable\n  authentication_failed     login check failed, or the claude process reported an authentication error\n  artifact_dir_inside_cwd   --artifact-dir is inside --cwd (stdout only, no receipt.json)\n  preflight_required        preflight receipt missing, failed, stale, or for different settings\n  cwd_invalid               --cwd is not a directory\n  git_baseline_unavailable  --cwd is not a Git repository with a HEAD commit, or a Git probe of it failed\n  invalid_manifest_exclusion  bad --manifest-exclude, or used without write mode\n  manifest_unavailable      the filesystem manifest could not be built\n  worktree_not_clean        --cwd has uncommitted changes before the run\n  invalid_write_allowlist   bad --allowed-write path\n  write_allowlist_required  write mode without any --allowed-write\n  task_contract_invalid     task inputs invalid (profile, targets, or mission)\n  scope_violation           the run worked but the scope check failed: changes outside the allowed paths, HEAD or Git metadata changed, reported files mismatch, or scope evidence unavailable\n  timeout                   the claude process hit --timeout\n  network_unavailable       the claude process reported a network failure\n  cli_contract_mismatch     the claude CLI rejected an option the adapter passes\n  permission_denied         the worker was denied a tool permission\n  receipt_mismatch          claude exited 0 but the result failed the checks\n  provider_failed           any other claude failure\n\nResults:\n  <artifact-dir>/run/last_message.txt  the worker's final message\n  <artifact-dir>/run/stdout.json, stderr.txt  runner diagnostics\n  <artifact-dir>/receipt.json          the run receipt; early failures can leave only this file\n  stdout                               a JSON summary; with --print-last-message a successful run adds last_message_text (at most 16 KiB, cut on a UTF-8 boundary) and last_message_truncated\n  Reusing the preflight artifact directory replaces its receipt.json.\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common(run)
    run.add_argument(
        "--cwd",
        required=True,
        help="Git repository (with a HEAD commit and a clean worktree) the worker runs in",
    )
    run.add_argument(
        "--task-profile",
        metavar="{inspect,review}",
        help="closed read-only task over --target paths: inspect or review; not combinable with a mission",
    )
    run.add_argument(
        "--target",
        action="append",
        default=[],
        help="path inside --cwd for the closed task profile (repeatable)",
    )
    run.add_argument(
        "--mission-file",
        help="regular file outside --cwd holding the coordinator-written mission text",
    )
    run.add_argument(
        "--mission-stdin",
        action="store_true",
        help="read the mission text from standard input instead of --mission-file",
    )
    run.add_argument(
        "--allowed-write",
        action="append",
        default=[],
        help="path inside --cwd the worker may change (repeatable); write mode with a mission only",
    )
    run.add_argument(
        "--preflight-receipt",
        help="receipt.json from a successful preflight with the same settings; run refuses without it",
    )
    run.add_argument(
        "--preflight-max-age",
        type=int,
        default=1800,
        help="maximum age in seconds of the preflight receipt (default: %(default)s)",
    )
    run.add_argument(
        "--expected-exact",
        help="require the worker's final message, stripped of surrounding whitespace, to equal this text exactly (this value is not stripped)",
    )
    run.set_defaults(func=command_run)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.timeout <= 0:
        raise SystemExit("--timeout must be positive")
    if args.manifest_max_files <= 0:
        raise SystemExit("--manifest-max-files must be positive")
    if args.manifest_max_total_bytes <= 0:
        raise SystemExit("--manifest-max-total-bytes must be positive")
    if args.profile == "workspace-write" and args.result_schema != "worker-report-v1":
        raise SystemExit("workspace-write requires --result-schema worker-report-v1")
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
