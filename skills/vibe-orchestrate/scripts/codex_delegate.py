#!/usr/bin/env python3
"""Bounded Codex CLI delegation adapter for external workers.

The adapter never elevates itself. It fails before a model call when Codex
runtime state is not writable and records structured receipts. Tasks arrive
either as a closed read-only profile over validated target paths, or as a
coordinator-authored mission wrapped in a hardened envelope; write access
requires the workspace-write sandbox plus an explicit write allowlist that is
reconciled against observed filesystem and Git changes after the run.

Task inputs come only from local sources: the adapter accepts no URL, targets
must resolve inside the delegated checkout, and a mission is read only from a
regular file outside it or explicit stdin, which the coordinator writes; the
worker runs with web search disabled and, under workspace-write, network
access off.

A read-only review of a repository's uncommitted changes (--review-source)
runs in a disposable checkout the adapter builds from HEAD plus the
working-tree changes; the source repository itself is only read.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import errno
import hashlib
import importlib.util
import json
import os
import secrets
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Iterator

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
    probe_writable_directory,
    resolve_run_task,
    sha256_file,
    utc_epoch,
    render_adapter_canary_prompt,
    canary_file_probe,
    canary_probe_schema_ok,
    validate_worker_report,
    vcs_degraded_scope_ok,
    worker_report_schema,
    write_json,
)

ADAPTER_SCHEMA = 12
ENV_RUNNER_PREFIXES = ("CODEX_", "OPENAI_")
DEFAULT_MANIFEST_MAX_TOTAL_BYTES = 536870912
TARGET_DIGEST_VERSION = 1
PROCESS_GROUP_GRACE_SECONDS = 5.0
PROCESS_POLL_SECONDS = 0.05
PRIVATE_KEY_OPENER = b"-----BEGIN "
PRIVATE_KEY_HEADER = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
# An unfinished header at the end of a chunk, which the next chunk may complete.
PRIVATE_KEY_PARTIAL = re.compile(rb"-----BEGIN [A-Z0-9 ]*(?:PRIVATE KEY-{1,4})?\Z")
# A PuTTY private key file (.ppk) starts a line with this; the newline is part of the needle.
PUTTY_KEY_LINE = b"\nPuTTY-User-Key-File-"
MAX_REASON_PATHS = 20
# Repository-location variables (`git rev-parse --local-env-vars`): an
# inherited GIT_DIR or GIT_INDEX_FILE would point source and checkout Git
# commands at a different repository, so review-source Git calls drop them.
GIT_REPOSITORY_ENV_VARS = frozenset(
    {
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_CONFIG",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_OBJECT_DIRECTORY",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_IMPLICIT_WORK_TREE",
        "GIT_GRAFT_FILE",
        "GIT_INDEX_FILE",
        "GIT_NO_REPLACE_OBJECTS",
        "GIT_REPLACE_REF_BASE",
        "GIT_PREFIX",
        "GIT_SHALLOW_FILE",
        "GIT_COMMON_DIR",
    }
)
# Read-only source probes: no fsmonitor daemon writes, and `git diff` must not
# auto-refresh the index (GIT_OPTIONAL_LOCKS=0 alone does not stop that).
SOURCE_GIT_CONFIG = ("-c", "core.fsmonitor=false")
SOURCE_DIFF_CONFIG = ("-c", "diff.autoRefreshIndex=false")
# Checkout-side Git gets these through the environment, so the shared probes
# that take only an environment run no hook or monitor and write no reflog.
CHECKOUT_GIT_CONFIG = (
    ("core.hooksPath", os.devnull),
    ("core.fsmonitor", "false"),
    ("core.logAllRefUpdates", "false"),
)
REMOTE_CONFIG_SECTION = re.compile(
    rb"^[ \t]*\[[ \t]*remote[ \t.\"\]]", re.IGNORECASE | re.MULTILINE
)
MINIMAL_FEATURES = (
    "apps",
    "plugins",
    "remote_plugin",
    "plugin_sharing",
    "in_app_browser",
    "browser_use",
    "browser_use_full_cdp_access",
    "browser_use_external",
    "computer_use",
    "image_generation",
    "workspace_dependencies",
    "skill_mcp_dependency_install",
    "skill_search",
    "memories",
    "hooks",
    "goals",
)


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser().resolve()


def codex_version(binary: str) -> tuple[str | None, str | None]:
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


def login_status(binary: str) -> tuple[bool, str, int | None]:
    try:
        result = subprocess.run(
            [binary, "login", "status"], capture_output=True, encoding="utf-8", errors="replace", timeout=15, check=False
        )
    except subprocess.TimeoutExpired as exc:
        return False, f"login status timed out: {exc}", None
    except OSError as exc:
        return False, str(exc), None
    output = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
    return result.returncode == 0, output[:4096], result.returncode


def parse_jsonl(path: Path) -> dict[str, Any]:
    thread_id = None
    usage = None
    event_types: list[str] = []
    turn_completed = False
    turn_failed = False
    if not path.is_file():
        return {
            "thread_id": None,
            "usage": None,
            "event_types": [],
            "turn_completed": False,
            "turn_failed": False,
        }
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        event_type = event.get("type")
        if isinstance(event_type, str):
            event_types.append(event_type)
        if event_type == "thread.started":
            candidate = event.get("thread_id")
            if not isinstance(candidate, str):
                thread = event.get("thread")
                candidate = thread.get("id") if isinstance(thread, dict) else None
            if isinstance(candidate, str):
                thread_id = candidate
        elif event_type == "turn.completed":
            turn_completed = True
            if isinstance(event.get("usage"), dict):
                usage = event["usage"]
        elif event_type == "turn.failed":
            turn_failed = True
    return {
        "thread_id": thread_id,
        "usage": usage,
        "event_types": event_types,
        "turn_completed": turn_completed,
        "turn_failed": turn_failed,
    }


def classify_failure(stderr: str, *, timed_out: bool, exit_code: int | None, receipt_ok: bool) -> str:
    text = stderr.lower()
    if timed_out:
        return "timeout"
    if "failed to initialize in-process app-server client" in text and "read-only file system" in text:
        return "codex_state_not_writable"
    if "could not resolve host" in text or "operation not permitted" in text or "connect failed" in text:
        return "network_unavailable"
    if "not logged in" in text or "authentication" in text or "unauthorized" in text:
        return "authentication_failed"
    if (
        "unexpected argument" in text
        or "strict-config" in text
        or "unknown feature" in text
        or "unrecognized feature" in text
    ):
        return "cli_contract_mismatch"
    if exit_code == 0 and not receipt_ok:
        return "receipt_mismatch"
    return "provider_failed"


def windows_sandbox_config(args: argparse.Namespace) -> list[str]:
    if sys.platform != "win32":
        return []
    config = ['windows.sandbox="unelevated"', "features.prefer_mxc=true"]
    if args.sandbox == "workspace-write":
        config += [
            "sandbox_workspace_write.exclude_tmpdir_env_var=true",
            "sandbox_workspace_write.exclude_slash_tmp=true",
        ]
    return config


def record_workspace_temp_error(
    report: dict[str, Any], phase: str, path: Path | None, error: OSError,
) -> None:
    report.setdefault("workspace_temp_errors", []).append({
        "phase": phase,
        "path": str(path) if path is not None else None,
        "reason": str(error),
    })
    if not report.get("failure_kind"):
        report["failure_kind"] = "workspace_temp_failed"
        report["reason"] = f"Windows temporary directory {phase} failed: {error}"
    report["ok"] = False


@contextmanager
def checked_windows_temp(
    report: dict[str, Any],
    *,
    prefix: str,
    cwd: Path | None = None,
) -> Iterator[Path | None]:
    directory = None
    path = None
    try:
        try:
            directory = tempfile.TemporaryDirectory(prefix=prefix, dir=cwd)
            path = Path(directory.name)
            if cwd is not None:
                (path / ".gitignore").write_text("*\n", encoding="utf-8")
        except OSError as exc:
            record_workspace_temp_error(report, "setup", path, exc)
            yield None
        else:
            yield path
    finally:
        if directory is not None:
            try:
                directory.cleanup()
            except OSError as exc:
                record_workspace_temp_error(report, "cleanup", path, exc)


@contextmanager
def windows_workspace_temp(
    args: argparse.Namespace, cwd: Path, report: dict[str, Any],
) -> Iterator[Path | None]:
    if sys.platform != "win32" or args.sandbox != "workspace-write":
        yield None
        return
    with checked_windows_temp(report, prefix=".vibe-orchestrate-tmp-", cwd=cwd) as directory:
        yield directory


def fingerprint(args: argparse.Namespace, version: str) -> dict[str, Any]:
    result = {
        "adapter_schema": ADAPTER_SCHEMA,
        "adapter_files": adapter_files_sha256(
            [Path(__file__).resolve(), Path(__file__).with_name("delegate_common.py").resolve()]
        ),
        "codex_version": version,
        "model": args.model,
        "reasoning_effort": args.reasoning_effort,
        "sandbox": args.sandbox,
        "runtime_profile": "minimal",
        "result_schema": args.result_schema,
        "user_config": "disabled",
        "rules_profile": "disabled",
        "project_instructions": "disabled",
        "web_search": "disabled",
        "workspace_write_network": "disabled",
        "write_allowlist_required": args.sandbox == "workspace-write",
        "env_passthrough": sorted(set(args.env_passthrough)),
        "external_task_contract": EXTERNAL_TASK_CONTRACT,
        "mission_contract": MISSION_CONTRACT,
        "manifest_max_files": args.manifest_max_files,
        "manifest_max_total_bytes": args.manifest_max_total_bytes,
        "manifest_exclusions": sorted(set(getattr(args, "manifest_exclude", []))),
        "codex_home": str(codex_home()),
    }
    if sys.platform == "win32":
        result["windows_env_names"] = sorted(WINDOWS_ENV_PASSTHROUGH_NAMES)
        result["windows_sandbox_config"] = windows_sandbox_config(args)
    return result


def build_argv(
    args: argparse.Namespace,
    *,
    output_last: Path,
    output_schema: Path | None,
    ephemeral: bool,
) -> list[str]:
    argv = [args.codex_binary, "-a", "never"]
    for feature in MINIMAL_FEATURES:
        argv += ["--disable", feature]
    argv.append("exec")
    argv += ["-s", args.sandbox, "-o", str(output_last.resolve()), "--json", "--skip-git-repo-check"]
    if ephemeral:
        argv.append("--ephemeral")
    argv += ["--strict-config", "--ignore-user-config", "--ignore-rules"]
    argv += ["--model", args.model, "-c", f'model_reasoning_effort="{args.reasoning_effort}"']
    argv += [
        "-c", "features.multi_agent=false",
        "-c", "agents.enabled=false",
        "-c", 'web_search="disabled"',
        "-c", "project_doc_max_bytes=0",
        "-c", "project_doc_fallback_filenames=[]",
    ]
    if args.sandbox == "workspace-write":
        argv += ["-c", "sandbox_workspace_write.network_access=false"]
    for setting in windows_sandbox_config(args):
        argv += ["-c", setting]
    if output_schema is not None:
        argv += ["--output-schema", str(output_schema.resolve())]
    argv.append("-")
    return argv


def result_schema(args: argparse.Namespace) -> dict[str, Any] | None:
    return worker_report_schema() if args.result_schema == "worker-report-v1" else None


def validate_structured_last(args: argparse.Namespace, last: str) -> tuple[bool, Any | None]:
    if args.result_schema == "none":
        return True, None
    try:
        value = json.loads(last)
    except json.JSONDecodeError:
        return False, None
    return validate_worker_report(value), value


def _drain_stream(stream: Any, chunks: list[bytes]) -> None:
    try:
        for chunk in iter(lambda: stream.read1(65536), b""):
            chunks.append(chunk)
    except (OSError, ValueError):
        pass


def _feed_stream(stream: Any, payload: bytes) -> None:
    try:
        stream.write(payload)
    except (BrokenPipeError, OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except (BrokenPipeError, OSError, ValueError):
            pass


def _signal_group(pgid: int, signum: int) -> bool:
    try:
        os.killpg(pgid, signum)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def _group_gone(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def _wait_group_gone(proc: subprocess.Popen[bytes], pgid: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        proc.poll()
        if proc.returncode is not None and _group_gone(pgid):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.02)


def _terminate_group(
    proc: subprocess.Popen[bytes], pgid: int, grace_seconds: float
) -> tuple[bool, bool, bool]:
    """SIGTERM the group, wait, then SIGKILL; return (term_sent, kill_sent, gone)."""
    term_sent = _signal_group(pgid, signal.SIGTERM)
    if _wait_group_gone(proc, pgid, grace_seconds):
        return term_sent, False, True
    kill_sent = _signal_group(pgid, signal.SIGKILL)
    return term_sent, kill_sent, _wait_group_gone(proc, pgid, grace_seconds)


def run_in_process_group(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    input_text: str,
    timeout: float,
    grace_seconds: float | None = None,
) -> dict[str, Any]:
    """Run the worker in its own process group and confirm the whole group exits.

    SIGTERM and SIGINT sent to the helper while the worker runs are recorded
    and end the worker instead of the helper; the previous handlers are
    restored once the group is gone or given up on.
    """
    if grace_seconds is None:
        grace_seconds = PROCESS_GROUP_GRACE_SECONDS
    received: list[int] = []

    def on_signal(signum: int, _frame: Any) -> None:
        received.append(signum)

    previous: dict[int, Any] = {}
    handlers_installed = True
    try:
        for signum in (signal.SIGTERM, signal.SIGINT):
            previous[signum] = signal.signal(signum, on_signal)
    except ValueError:
        handlers_installed = False
    unsettled_pgid: int | None = None
    try:
        try:
            proc = subprocess.Popen(
                argv,
                cwd=cwd,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except OSError as exc:
            return {
                "exit_code": None,
                "stdout": "",
                "stderr": f"{type(exc).__name__}: {exc}",
                "timed_out": False,
                "process": {
                    "process_group": True,
                    "started": False,
                    "end_reason": "not_started",
                    "signal_received": (
                        signal.Signals(received[0]).name if received else None
                    ),
                    "exit_confirmed": True,
                    "signal_handlers_installed": handlers_installed,
                },
            }
        pgid = proc.pid
        unsettled_pgid = pgid
        stdout_chunks: list[bytes] = []
        stderr_chunks: list[bytes] = []
        threads = [
            threading.Thread(target=_drain_stream, args=(proc.stdout, stdout_chunks), daemon=True),
            threading.Thread(target=_drain_stream, args=(proc.stderr, stderr_chunks), daemon=True),
        ]
        feeder = threading.Thread(
            target=_feed_stream, args=(proc.stdin, input_text.encode("utf-8")), daemon=True
        )
        for thread in (*threads, feeder):
            thread.start()
        deadline = time.monotonic() + timeout
        end_reason = "exited"
        while proc.poll() is None:
            if received:
                end_reason = "signal"
                break
            if time.monotonic() >= deadline:
                end_reason = "timeout"
                break
            time.sleep(PROCESS_POLL_SECONDS)
        lingering = False
        term_sent = kill_sent = False
        if end_reason != "exited":
            term_sent, kill_sent, gone = _terminate_group(proc, pgid, grace_seconds)
        else:
            gone = _group_gone(pgid)
            if not gone:
                lingering = True
                term_sent, kill_sent, gone = _terminate_group(proc, pgid, grace_seconds)
        unsettled_pgid = None
        join_deadline = time.monotonic() + grace_seconds
        for thread in (*threads, feeder):
            thread.join(timeout=max(0.0, join_deadline - time.monotonic()))
        streams_closed = not any(thread.is_alive() for thread in threads)
        leader_reaped = proc.poll() is not None
        if received and end_reason == "exited":
            end_reason = "signal"
        return {
            "exit_code": proc.returncode if end_reason == "exited" else None,
            "stdout": b"".join(stdout_chunks).decode("utf-8", "replace"),
            "stderr": b"".join(stderr_chunks).decode("utf-8", "replace"),
            "timed_out": end_reason == "timeout",
            "process": {
                "process_group": True,
                "started": True,
                "pgid": pgid,
                "end_reason": end_reason,
                "signal_received": signal.Signals(received[0]).name if received else None,
                "signals_received": len(received),
                "returncode": proc.returncode,
                "lingering_group_terminated": lingering,
                "sigterm_sent": term_sent,
                "sigkill_sent": kill_sent,
                "grace_seconds": grace_seconds,
                "streams_closed": streams_closed,
                "exit_confirmed": bool(leader_reaped and gone and streams_closed),
                "signal_handlers_installed": handlers_installed,
            },
        }
    finally:
        if unsettled_pgid is not None:
            _signal_group(unsettled_pgid, signal.SIGKILL)
        for signum, handler in previous.items():
            signal.signal(signum, handler if handler is not None else signal.SIG_DFL)


def _invoke_adapter_prompt(
    args: argparse.Namespace,
    *,
    prompt: AdapterPrompt,
    cwd: Path,
    artifact_dir: Path,
    expected_exact: str | None,
    ephemeral: bool,
    process_group: bool = False,
    workspace_temp: Path | None = None,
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
    stdout_path = artifact_dir / "stdout.jsonl"
    stderr_path = artifact_dir / "stderr.txt"
    output_last = artifact_dir / "last_message.txt"
    schema = result_schema(args)
    schema_path = artifact_dir / "output_schema.json" if schema is not None else None
    if schema_path is not None:
        write_json(schema_path, schema)
    argv = build_argv(
        args,
        output_last=output_last,
        output_schema=schema_path,
        ephemeral=ephemeral,
    )
    env = minimal_child_env(ENV_RUNNER_PREFIXES, args.env_passthrough)
    env["PWD"] = str(cwd.resolve())
    if workspace_temp is not None:
        env["TEMP"] = env["TMP"] = str(workspace_temp.resolve())
    started = time.monotonic()
    timed_out = False
    exit_code: int | None
    stdout = ""
    stderr = ""
    process: dict[str, Any] | None = None
    if process_group:
        outcome = run_in_process_group(
            argv, cwd=cwd, env=env, input_text=prompt_text, timeout=args.timeout
        )
        exit_code = outcome["exit_code"]
        stdout = outcome["stdout"]
        stderr = outcome["stderr"]
        timed_out = outcome["timed_out"]
        process = outcome["process"]
    else:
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
    interrupted = bool(process and process.get("signal_received"))
    duration = time.monotonic() - started
    stdout_path.write_text(stdout, encoding="utf-8")
    rendered_stderr, stderr_truncated = bounded(stderr)
    stderr_path.write_text(rendered_stderr, encoding="utf-8")
    last = output_last.read_text(encoding="utf-8", errors="replace") if output_last.is_file() else ""
    events = parse_jsonl(stdout_path)
    structured_ok, structured_value = validate_structured_last(args, last)
    expected_ok = expected_exact is None or last.strip() == expected_exact
    receipt_ok = (
        exit_code == 0
        and not timed_out
        and not interrupted
        and bool(last.strip())
        and events["turn_completed"]
        and not events["turn_failed"]
        and expected_ok
        and structured_ok
    )
    if receipt_ok:
        failure_kind = None
    elif interrupted:
        failure_kind = "interrupted"
    else:
        failure_kind = classify_failure(
            stderr, timed_out=timed_out, exit_code=exit_code, receipt_ok=receipt_ok
        )
    extra: dict[str, Any] = {"process": process} if process is not None else {}
    if workspace_temp is not None:
        extra["workspace_temp"] = str(workspace_temp.resolve())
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
        "structured_result": structured_value,
        "last_message": {
            "path": str(output_last),
            "present": output_last.is_file(),
            "bytes": len(last.encode("utf-8")),
            "matched": expected_ok,
        },
        "stdout_jsonl": str(stdout_path),
        "stderr": {
            "path": str(stderr_path),
            "bytes": len(stderr.encode("utf-8", "replace")),
            "truncated": stderr_truncated,
        },
        **events,
        **extra,
    }


def static_preflight(args: argparse.Namespace) -> tuple[dict[str, Any], str | None]:
    binary = shutil.which(args.codex_binary)
    if binary is None:
        return {"ok": False, "failure_kind": "codex_not_found"}, None
    version, version_error = codex_version(binary)
    if version is None:
        return {"ok": False, "failure_kind": "codex_version_failed", "reason": version_error}, None
    home = codex_home()
    writable, write_error = probe_writable_directory(home)
    if not writable:
        return {
            "ok": False,
            "failure_kind": "codex_state_not_writable",
            "codex_version": version,
            "codex_home": str(home),
            "reason": write_error,
            "next_action": "rerun the same adapter command through the host's explicit escalation path",
        }, version
    auth_ok, auth_output, auth_exit = login_status(binary)
    if not auth_ok:
        return {
            "ok": False,
            "failure_kind": "authentication_failed",
            "codex_version": version,
            "codex_home": str(home),
            "login_status": auth_output,
            "login_exit_code": auth_exit,
        }, version
    return {
        "ok": True,
        "codex_version": version,
        "codex_home": str(home),
        "login_status": auth_output,
    }, version


def command_preflight(args: argparse.Namespace) -> int:
    artifact_dir = Path(args.artifact_dir).resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    artifact_dir.chmod(0o700)
    static, version = static_preflight(args)
    report: dict[str, Any] = {
        "schema_version": 1,
        "kind": "codex_delegate_preflight",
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
    prefix = "vibe-orchestrate-codex-canary-"
    canary_dir = (
        checked_windows_temp(report, prefix=prefix)
        if sys.platform == "win32" else tempfile.TemporaryDirectory(prefix=prefix)
    )
    with canary_dir as tmp:
        if tmp is not None:
            _run_preflight_canary(args, Path(tmp), artifact_dir, report)
    receipt_path = artifact_dir / "receipt.json"
    write_json(receipt_path, report)
    print_receipt(args, receipt_path, report)
    return 0 if report["ok"] else 3


def _run_preflight_canary(
    args: argparse.Namespace, cwd: Path, artifact_dir: Path, report: dict[str, Any],
) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=cwd, check=True)
    marker = cwd / "probe-marker.txt"
    marker_value = secrets.token_hex(32)
    marker.write_text(marker_value, encoding="utf-8")
    write_capable = args.sandbox == "workspace-write"
    prompt = render_adapter_canary_prompt("codex", args.result_schema, write_capable)
    expected = None if args.result_schema == "worker-report-v1" else marker_value
    with windows_workspace_temp(args, cwd, report) as workspace_temp:
        if report.get("workspace_temp_errors"):
            return
        invocation = _invoke_adapter_prompt(
            args,
            prompt=prompt,
            cwd=cwd,
            artifact_dir=artifact_dir / "canary",
            expected_exact=expected,
            ephemeral=True,
            workspace_temp=workspace_temp,
        )
        file_probe_ok = canary_file_probe(
            cwd, marker_value, "codex", args.result_schema, write_capable, invocation
        )
        report["canary"] = invocation
        report["file_probe_ok"] = file_probe_ok
        report["ok"] = bool(invocation["ok"] and file_probe_ok)
        if not report["ok"]:
            failure_kind = invocation.get("failure_kind")
            completed = (
                invocation["exit_code"] == 0
                and invocation["turn_completed"]
                and not invocation["turn_failed"]
            )
            if (
                completed and not file_probe_ok
                and failure_kind in (None, "receipt_mismatch")
                and canary_probe_schema_ok("codex", args.result_schema, marker_value, invocation)
            ):
                failure_kind = "file_probe_failed"
            report["failure_kind"] = failure_kind or "file_probe_failed"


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
    if receipt.get("kind") != "codex_delegate_preflight":
        return False, receipt, "preflight receipt kind is not a preflight receipt"
    if receipt.get("file_probe_ok") is not True:
        return False, receipt, "preflight receipt lacks a successful canary file probe"
    return True, receipt, None


def _write_report(args: argparse.Namespace, artifact_dir: Path, report: dict[str, Any]) -> None:
    receipt_path = artifact_dir / "receipt.json"
    write_json(receipt_path, report)
    print_receipt(args, receipt_path, report)


def _print_setup_failure(failure_kind: str, reason: str) -> int:
    """Report a failure found before --artifact-dir may be created (no receipt)."""
    print(json.dumps({
        "ok": False,
        "failure_kind": failure_kind,
        "receipt": None,
        "reason": reason,
    }))
    return 2


def stale_result_error(artifact_dir: Path) -> str | None:
    path = artifact_dir / "run" / "last_message.txt"
    if os.path.lexists(path):
        return f"{path} already exists from an earlier run; use a fresh --artifact-dir"
    return None


def _reconcile_scope(
    args: argparse.Namespace,
    report: dict[str, Any],
    invocation: dict[str, Any],
    cwd: Path,
    *,
    before_head: str | None,
    before_git_metadata: dict[str, str | None] | None,
    before_manifest: dict[str, str],
    manifest_exclusions: list[str] | None,
    allowed: list[str] | None,
    git_env: dict[str, str] | None = None,
    track_changed_paths: bool = True,
) -> None:
    """Record the post-run scope check and set ok and failure_kind on the report.

    An invocation failure stays the primary failure kind; scope_violation is
    used only when the invocation itself succeeded.
    """
    after_head = git_head(cwd, env=git_env)
    after_changed = git_changed_paths(cwd) if track_changed_paths else None
    after_git_metadata = git_metadata_snapshot(cwd, env=git_env)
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
    if args.sandbox == "workspace-write":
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


class OverlayError(Exception):
    """The working-tree overlay could not be applied to the review checkout."""


@dataclass(frozen=True)
class ReviewSourceLocation:
    toplevel: Path
    git_dir: Path
    common_dir: Path


@dataclass
class ReviewSourceInspection:
    root: Path
    pinned_head: str
    tracked: dict[str, str]
    untracked: list[str]
    excluded: list[str]
    states: dict[str, tuple[Any, ...]]

    @property
    def changed_paths(self) -> list[str]:
        return sorted(set(self.tracked) | set(self.untracked))

    @property
    def overlay_paths(self) -> list[str]:
        excluded = set(self.excluded)
        return [path for path in self.changed_paths if path not in excluded]

    def status(self, path: str) -> str:
        return self.tracked.get(path, "untracked")

    def overlay_entry(self, path: str) -> dict[str, Any]:
        """The receipt entry for one overlaid path: its status and the recorded state."""
        kind, executable, digest = self.states[path]
        if kind == "absent":
            return {
                "path": path, "status": self.status(path),
                "type": "deleted", "executable": None, "sha256": None,
            }
        return {
            "path": path, "status": self.status(path),
            "type": kind, "executable": executable, "sha256": digest,
        }


def review_git_env() -> dict[str, str]:
    """Environment for read-only Git commands against the review source.

    Inherited GIT_TRACE* targets are dropped and Trace2 is switched off, also
    against a target set in Git configuration, so a trace file cannot land in
    the source; replace refs are ignored, so the source is classified against
    the same HEAD commit the clone receives.
    """
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in GIT_REPOSITORY_ENV_VARS and not name.startswith("GIT_TRACE")
    }
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    for name in ("GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF"):
        env[name] = "0"
    return env


def checkout_git_env() -> dict[str, str]:
    """Environment for Git commands that build or probe the review checkout.

    No inherited GIT_* variable (such as GIT_TEMPLATE_DIR) and no global or
    system configuration reaches these commands, so no configured hook,
    monitor, or smudge/process filter runs user code or reaches the network
    while the checkout is built or inspected, and no reflog records the
    user's identity or the source location. Replace refs are ignored here as
    on the source side.
    """
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_CONFIG_COUNT"] = str(len(CHECKOUT_GIT_CONFIG))
    for index, (key, value) in enumerate(CHECKOUT_GIT_CONFIG):
        env[f"GIT_CONFIG_KEY_{index}"] = key
        env[f"GIT_CONFIG_VALUE_{index}"] = value
    return env


def source_git(
    source: Path, *arguments: str, input_bytes: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    """Run one read-only Git command against the review source."""
    return subprocess.run(
        ["git", *SOURCE_GIT_CONFIG, *arguments],
        cwd=source,
        env=review_git_env(),
        input=input_bytes,
        capture_output=True,
        check=False,
    )


def _checkout_git(checkout: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *arguments], cwd=checkout, env=checkout_git_env(), capture_output=True, check=False
    )


def _git_error(result: subprocess.CompletedProcess[bytes]) -> str:
    text = result.stderr.decode("utf-8", "replace").strip()
    return bounded(text, 2048)[0] or f"exit {result.returncode}"


def _split_z(payload: bytes) -> list[bytes]:
    return [item for item in payload.split(b"\0") if item]


def _name_paths(paths: list[str]) -> str:
    shown = json.dumps(paths[:MAX_REASON_PATHS], ensure_ascii=False)
    extra = len(paths) - MAX_REASON_PATHS
    return shown + (f" and {extra} more" if extra > 0 else "")


def _source_head(root: Path) -> str | None:
    result = source_git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    if result.returncode != 0:
        return None
    return result.stdout.decode("ascii", "replace").strip() or None


def review_source_mode_error(args: argparse.Namespace) -> str | None:
    if getattr(args, "cwd", None):
        return "--review-source replaces --cwd; give only one of them"
    if args.task_profile or args.target:
        return (
            "--review-source takes a free-text mission (--mission-file or --mission-stdin), "
            "not --task-profile or --target"
        )
    if args.sandbox != "read-only":
        return "--review-source requires --sandbox read-only"
    if args.allowed_write:
        return "--review-source is read-only and takes no --allowed-write"
    if not (args.mission_file or args.mission_stdin):
        return "--review-source requires --mission-file or --mission-stdin"
    return None


def locate_review_source(path: Path) -> tuple[ReviewSourceLocation | None, str | None]:
    resolved = path.resolve()
    if not resolved.is_dir():
        return None, f"--review-source is not a directory: {path}"
    result = source_git(
        resolved,
        "rev-parse",
        "--is-inside-work-tree",
        "--show-toplevel",
        "--absolute-git-dir",
        "--git-common-dir",
    )
    if result.returncode != 0:
        return None, f"--review-source is not a Git working tree: {_git_error(result)}"
    lines = [os.fsdecode(line) for line in result.stdout.splitlines()]
    if len(lines) != 4 or lines[0] != "true":
        return None, "--review-source is not a Git working tree"
    toplevel = Path(lines[1]).resolve()
    if toplevel != resolved:
        return None, f"--review-source must be the top level of its working tree: {toplevel}"
    common = Path(lines[3])
    common_dir = (common if common.is_absolute() else resolved / common).resolve()
    return ReviewSourceLocation(toplevel, Path(lines[2]).resolve(), common_dir), None


def review_source_placement_error(
    location: ReviewSourceLocation,
    artifact_dir: Path,
    mission_file: str | None,
    runner_home: Path | None = None,
) -> str | None:
    roots = (
        ("working tree", location.toplevel),
        ("Git directory", location.git_dir),
        ("common Git directory", location.common_dir),
    )
    candidates = [("--artifact-dir", artifact_dir)]
    if mission_file:
        candidates.append(("--mission-file", Path(mission_file).resolve()))
    if runner_home is not None:
        candidates.append(("CODEX_HOME", runner_home))
    for label, candidate in candidates:
        for name, root in roots:
            if candidate == root or root in candidate.parents:
                return f"{label} must lie outside the review source {name} ({root})"
    return None


ABSENT_STATE: tuple[Any, ...] = ("absent", False, None)


def _is_symlink_at(dir_fd: int, name: str) -> bool:
    try:
        return stat.S_ISLNK(os.stat(name, dir_fd=dir_fd, follow_symlinks=False).st_mode)
    except OSError:
        return False


def _open_parent_dir(root: Path, rel: str) -> tuple[int | None, str, str | None]:
    """Open the directory holding rel without following a symlink below root.

    Returns (directory fd, final name, problem); problem is None, "absent"
    (a parent is missing or not a directory), "parent-symlink", or
    "unreadable". The caller closes the fd.
    """
    parts = PurePosixPath(rel).parts
    if not parts:
        return None, "", "absent"
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return None, parts[-1], "unreadable"
    for part in parts[:-1]:
        try:
            next_fd = os.open(
                part, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0), dir_fd=fd
            )
        except OSError as exc:
            if _is_symlink_at(fd, part):
                problem = "parent-symlink"
            elif exc.errno in (errno.ENOENT, errno.ENOTDIR):
                problem = "absent"
            else:
                problem = "unreadable"
            os.close(fd)
            return None, parts[-1], problem
        os.close(fd)
        fd = next_fd
    return fd, parts[-1], None


def _open_regular_at(dir_fd: int, name: str) -> int | None:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(name, flags, dir_fd=dir_fd)
    except OSError:
        return None
    try:
        regular = stat.S_ISREG(os.fstat(fd).st_mode)
    except OSError:
        regular = False
    if not regular:
        os.close(fd)
        return None
    return fd


class _KeyHeaderScan:
    """Look for a private-key header anywhere in bytes fed in order, in bounded memory.

    A header is PRIVATE_KEY_HEADER (PEM) or a line starting with a PuTTY key
    file's first field.
    """

    def __init__(self) -> None:
        self.found = False
        # A newline before the first byte lets a PuTTY key line match at the file start.
        self._tail = b"\n"

    def update(self, chunk: bytes) -> None:
        if self.found:
            return
        data = self._tail + chunk
        if PRIVATE_KEY_HEADER.search(data) or PUTTY_KEY_LINE in data:
            self.found = True
            self._tail = b""
            return
        keep = max(len(PRIVATE_KEY_OPENER), len(PUTTY_KEY_LINE)) - 1
        start = max(len(data) - keep, 0)
        partial = PRIVATE_KEY_PARTIAL.search(data)
        if partial is not None and partial.start() < start:
            start = partial.start()
        tail = data[start:]
        if len(tail) > 64:
            # The opener and a long run of [A-Z0-9 ]: only the run's end can complete it.
            tail = tail[: len(PRIVATE_KEY_OPENER)] + tail[-32:]
        self._tail = tail


def _hash_regular_at(dir_fd: int, name: str, scan: _KeyHeaderScan | None = None) -> str | None:
    fd = _open_regular_at(dir_fd, name)
    if fd is None:
        return None
    digest = hashlib.sha256()
    try:
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            if scan is not None:
                scan.update(chunk)
    except OSError:
        return None
    finally:
        os.close(fd)
    return digest.hexdigest()


def path_state(root: Path, rel: str, scan: _KeyHeaderScan | None = None) -> tuple[Any, ...]:
    """Return (type, executable bit, SHA-256 of bytes or link target) of one path.

    No path component is followed through a symlink: a symlinked parent gives
    the "parent-symlink" type, and a final symlink is described by its target
    text. A scan given here sees exactly the bytes of a regular file that are
    hashed.
    """
    fd, name, problem = _open_parent_dir(root, rel)
    if problem == "absent":
        return ABSENT_STATE
    if problem is not None or fd is None:
        return (problem, False, None)
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
        if stat.S_ISLNK(info.st_mode):
            target = os.fsencode(os.readlink(name, dir_fd=fd))
            return ("symlink", False, hashlib.sha256(target).hexdigest())
        if stat.S_ISREG(info.st_mode):
            return ("file", bool(info.st_mode & stat.S_IXUSR), _hash_regular_at(fd, name, scan))
        if stat.S_ISDIR(info.st_mode):
            return ("dir", False, None)
        return ("other", False, None)
    except (FileNotFoundError, NotADirectoryError):
        return ABSENT_STATE
    except OSError:
        return ("unreadable", False, None)
    finally:
        os.close(fd)


def symlinked_parent(root: Path, rel: str) -> str | None:
    """Return the first parent of rel inside root that is a symlink, if any."""
    parts = PurePosixPath(rel).parts
    current = root
    for index, part in enumerate(parts[:-1], start=1):
        current = current / part
        try:
            info = os.lstat(current)
        except OSError:
            return None
        if stat.S_ISLNK(info.st_mode):
            return "/".join(parts[:index])
        if not stat.S_ISDIR(info.st_mode):
            return None
    return None


def deletion_only(tracked: dict[str, str], untracked: set[str], path: str) -> bool:
    """A tracked deletion is applied as a deletion whatever is on disk.

    Only a non-ignored untracked file at the same path, which goes through
    the sensitive scan, puts working-tree bytes back at that path.
    """
    return tracked.get(path) == "D" and path not in untracked


def credential_like_name(name: str) -> bool:
    lowered = name.lower()
    if lowered == ".env" or lowered.startswith(".env."):
        return not lowered.endswith((".example", ".sample", ".template"))
    return (
        lowered in (".npmrc", ".pypirc", ".netrc")
        or lowered.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", "credentials"))
        or lowered.endswith((".pem", ".key", ".ppk"))
    )


def scanned_path_state(root: Path, rel: str) -> tuple[tuple[Any, ...], bool]:
    """Return path_state(root, rel) and whether the bytes it hashed hold a private-key header.

    The header can sit anywhere in the file; a file that could not be read
    completely has no hash, which the caller refuses as not readable.
    """
    scan = _KeyHeaderScan()
    state = path_state(root, rel, scan)
    return state, state[0] == "file" and state[2] is not None and scan.found


def has_private_key_header(root: Path, rel: str) -> bool:
    return scanned_path_state(root, rel)[1]


def _resolves_outside(root_real: str, link: Path) -> bool:
    target = os.path.realpath(link)
    return not (target == root_real or target.startswith(root_real.rstrip(os.sep) + os.sep))


def enumerate_source_changes(
    root: Path,
) -> tuple[dict[str, str] | None, list[str] | None, str | None]:
    """List tracked changes against HEAD (renames split) and untracked, non-ignored files."""
    diff = source_git(
        root, *SOURCE_DIFF_CONFIG, "diff", "--no-renames", "--name-status", "-z", "HEAD"
    )
    if diff.returncode != 0:
        return None, None, f"git diff failed: {_git_error(diff)}"
    tokens = _split_z(diff.stdout)
    if len(tokens) % 2:
        return None, None, "unexpected git diff --name-status output"
    tracked = {
        os.fsdecode(tokens[index + 1]): tokens[index].decode("ascii", "replace")
        for index in range(0, len(tokens), 2)
    }
    others = source_git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if others.returncode != 0:
        return None, None, f"git ls-files --others failed: {_git_error(others)}"
    untracked = sorted({os.fsdecode(item) for item in _split_z(others.stdout)})
    return tracked, untracked, None


def _gitlink_paths(root: Path) -> tuple[set[str] | None, str | None]:
    links: set[str] = set()
    for arguments in (("ls-files", "--stage", "-z"), ("ls-tree", "-r", "-z", "HEAD")):
        result = source_git(root, *arguments)
        if result.returncode != 0:
            return None, f"git {arguments[0]} failed: {_git_error(result)}"
        for record in _split_z(result.stdout):
            meta, separator, path = record.partition(b"\t")
            if separator and meta.startswith(b"160000 "):
                links.add(os.fsdecode(path))
    return links, None


def _filter_attributes(root: Path, paths: list[str]) -> tuple[dict[str, str] | None, str | None]:
    if not paths:
        return {}, None
    payload = b"".join(os.fsencode(path) + b"\0" for path in paths)
    result = source_git(root, "check-attr", "filter", "-z", "--stdin", input_bytes=payload)
    if result.returncode != 0:
        return None, f"git check-attr failed: {_git_error(result)}"
    tokens = result.stdout.split(b"\0")
    if tokens and tokens[-1] == b"":
        tokens.pop()
    if len(tokens) % 3:
        return None, "unexpected git check-attr output"
    found: dict[str, str] = {}
    for index in range(0, len(tokens), 3):
        value = tokens[index + 2].decode("utf-8", "replace")
        if value not in ("unspecified", "unset", ""):
            found[os.fsdecode(tokens[index])] = value
    return found, None


def inspect_review_source(
    root: Path, excludes: list[str]
) -> tuple[ReviewSourceInspection | None, str | None, str | None, dict[str, Any]]:
    """Pin HEAD, enumerate the overlay, and apply the refusal rules.

    Returns (inspection, failure_kind, reason, receipt details); reasons name
    paths but never file contents.
    """
    details: dict[str, Any] = {}
    pinned = _source_head(root)
    if pinned is None:
        return None, "review_source_invalid", "--review-source has no HEAD commit", details
    details["pinned_head"] = pinned
    unmerged = source_git(root, "ls-files", "--unmerged", "-z")
    if unmerged.returncode != 0:
        return None, "git_baseline_unavailable", f"git ls-files -u failed: {_git_error(unmerged)}", details
    if unmerged.stdout:
        paths = sorted(
            {os.fsdecode(record.partition(b"\t")[2]) for record in _split_z(unmerged.stdout)}
        )
        details["unmerged_paths"] = paths
        return None, "review_source_conflicted", (
            "the source index has unmerged entries: " + _name_paths(paths)
        ), details
    tracked, untracked, error = enumerate_source_changes(root)
    if tracked is None or untracked is None:
        return None, "git_baseline_unavailable", error, details
    changed = sorted(set(tracked) | set(untracked))
    excluded = sorted(set(excludes))
    unknown = [path for path in excluded if path not in set(changed)]
    if unknown:
        return None, "review_source_invalid", (
            "--overlay-exclude must name a changed path exactly: " + _name_paths(unknown)
        ), details
    gitlinks, error = _gitlink_paths(root)
    if gitlinks is None:
        return None, "git_baseline_unavailable", error, details
    attributes, error = _filter_attributes(root, [path for path in changed if not path.endswith("/")])
    if attributes is None:
        return None, "git_baseline_unavailable", error, details
    root_real = os.path.realpath(root)
    untracked_set = set(untracked)
    excluded_set = set(excluded)
    # New relative to HEAD: untracked, or added to the index (staged, force-added,
    # intent-to-add, or a rename target). Modified tracked paths are not scanned.
    new_paths = [
        path
        for path in changed
        if (path in untracked_set or tracked.get(path) == "A") and path not in excluded_set
    ]
    new_set = set(new_paths)
    key_headers: set[str] = set()
    states: dict[str, tuple[Any, ...]] = {}
    problems: list[dict[str, str]] = []
    for path in changed:
        if path.endswith("/"):
            problems.append({"path": path, "problem": "nested Git repository"})
            continue
        linked = symlinked_parent(root, path)
        if linked is not None:
            problems.append({"path": path, "problem": f"parent directory {linked} is a symlink"})
            continue
        if deletion_only(tracked, untracked_set, path):
            state = ABSENT_STATE
        elif path not in new_set:
            state = path_state(root, path)
        else:
            state, key_header = scanned_path_state(root, path)
            if key_header:
                key_headers.add(path)
        states[path] = state
        ancestors = [str(parent) for parent in PurePosixPath(path).parents if str(parent) != "."]
        if path in gitlinks:
            problem = "submodule (gitlink) change"
        elif any(ancestor in gitlinks for ancestor in ancestors):
            problem = "inside a submodule"
        elif path in attributes:
            problem = f"filter attribute {attributes[path]!r}"
        elif state[0] == "symlink" and _resolves_outside(root_real, root / path):
            problem = "symlink target resolves outside the working tree"
        elif state[0] == "dir":
            problem = "directory in the working tree (submodule or nested repository)"
        elif state[0] == "other":
            problem = "not a regular file or symlink"
        elif state[0] == "unreadable" or (state[0] == "file" and state[2] is None):
            problem = "not readable"
        elif state[0] == "parent-symlink":
            problem = "a parent directory is a symlink"
        else:
            continue
        problems.append({"path": path, "problem": problem})
    if problems:
        details["unsupported_paths"] = problems
        return None, "review_source_unsupported", "unsupported changed paths: " + "; ".join(
            f"{item['path']} ({item['problem']})" for item in problems[:MAX_REASON_PATHS]
        ), details
    sensitive: list[dict[str, str]] = []
    for path in new_paths:
        if credential_like_name(PurePosixPath(path).name):
            sensitive.append({"path": path, "match": "credential-like name"})
        elif path in key_headers:
            sensitive.append({"path": path, "match": "private key header"})
    if sensitive:
        details["sensitive_paths"] = sensitive
        return None, "review_source_sensitive", (
            "credential-like new files would be copied (leave one out with "
            "--overlay-exclude): " + _name_paths([item["path"] for item in sensitive])
        ), details
    return ReviewSourceInspection(
        root=root,
        pinned_head=pinned,
        tracked=tracked,
        untracked=untracked,
        excluded=excluded,
        states=states,
    ), None, None, details


def exclusion_note(excluded: list[str]) -> str | None:
    if not excluded:
        return None
    return (
        "these changed paths were left out of the review checkout, so they show their "
        "HEAD state there, or are absent if HEAD lacks them: "
        + json.dumps(excluded, ensure_ascii=True, separators=(",", ":"))
    )


def checkout_source_traces(checkout: Path) -> list[str]:
    """List what in the checkout's .git could still name the user, a source branch,
    or the source location."""
    git_dir = checkout / ".git"
    traces: list[str] = []
    if os.path.lexists(git_dir / "logs"):
        traces.append("a logs directory (reflog)")
    kinds = ("heads", "remotes")
    for kind in kinds:
        directory = git_dir / "refs" / kind
        if os.path.islink(directory) or (
            os.path.lexists(directory) and not os.path.isdir(directory)
        ):
            traces.append(f"a loose refs/{kind} entry")
            continue
        for dirpath, dirnames, filenames in os.walk(directory):
            linked = [name for name in dirnames if os.path.islink(os.path.join(dirpath, name))]
            if filenames or linked:
                traces.append(f"a loose refs/{kind} entry")
                break
    try:
        packed = (git_dir / "packed-refs").read_bytes()
    except FileNotFoundError:
        packed = b""
    except OSError as exc:
        traces.append(f"an unreadable packed-refs file ({exc})")
        packed = b""
    packed_names = [line.partition(b" ")[2] for line in packed.splitlines()]
    for kind in kinds:
        if any(name.startswith(b"refs/" + kind.encode() + b"/") for name in packed_names):
            traces.append(f"a packed refs/{kind} entry")
    try:
        config = (git_dir / "config").read_bytes()
    except OSError as exc:
        traces.append(f"an unreadable .git/config ({exc})")
    else:
        if REMOTE_CONFIG_SECTION.search(config):
            traces.append("a remote section in .git/config")
    return traces


def build_review_checkout(source: Path, checkout: Path, pinned: str) -> tuple[str | None, str | None]:
    """Clone the pinned HEAD into checkout without sharing objects with the source.

    The clone copies no template, and no reflog, local branch, remote-tracking
    ref, or remote configuration is left behind. Returns (failed stage, reason); the
    stage is None on success and "verify" when the clone exists but does not
    match the pinned state.
    """
    template = checkout.parent / "git-template"
    try:
        os.mkdir(template, 0o700)
    except OSError as exc:
        return "clone", f"cannot create an empty Git template directory: {exc}"
    try:
        clone = subprocess.run(
            [
                "git", "-c", "advice.detachedHead=false", "clone", "--quiet",
                f"--template={template}", "--no-local", "--depth", "1", "--no-tags",
                "--single-branch", source.as_uri(), str(checkout),
            ],
            cwd=checkout.parent,
            env=checkout_git_env(),
            capture_output=True,
            check=False,
        )
    finally:
        try:
            os.rmdir(template)
        except OSError:
            pass
    if clone.returncode != 0:
        return "clone", f"git clone failed: {_git_error(clone)}"
    detach = _checkout_git(
        checkout, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", pinned
    )
    if detach.returncode != 0:
        return "checkout", f"git checkout of the pinned HEAD failed: {_git_error(detach)}"
    remote = _checkout_git(checkout, "remote", "remove", "origin")
    if remote.returncode != 0:
        return "remote", f"git remote remove origin failed: {_git_error(remote)}"
    # `remote remove` leaves the clone's origin/HEAD symref behind, dangling.
    origin_head = _checkout_git(
        checkout, "update-ref", "--no-deref", "-d", "refs/remotes/origin/HEAD"
    )
    if origin_head.returncode != 0:
        return "remote", (
            f"git update-ref -d refs/remotes/origin/HEAD failed: {_git_error(origin_head)}"
        )
    # HEAD is detached; the branch the clone created would name a source branch.
    branches = _checkout_git(checkout, "for-each-ref", "--format=%(refname)", "refs/heads/")
    if branches.returncode != 0:
        return "branch", f"git for-each-ref refs/heads/ failed: {_git_error(branches)}"
    for ref in branches.stdout.splitlines():
        deleted = _checkout_git(checkout, "update-ref", "--no-deref", "-d", os.fsdecode(ref))
        if deleted.returncode != 0:
            return "branch", f"git update-ref -d of a local branch failed: {_git_error(deleted)}"
    if os.path.lexists(checkout / ".git" / "objects" / "info" / "alternates"):
        return "verify", "the checkout has objects/info/alternates"
    traces = checkout_source_traces(checkout)
    if traces:
        return "verify", "the checkout keeps " + "; ".join(traces)
    head = _checkout_git(checkout, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    actual = head.stdout.decode("ascii", "replace").strip() if head.returncode == 0 else ""
    if actual != pinned:
        return "verify", f"checkout HEAD {actual or 'missing'} differs from the pinned HEAD {pinned}"
    return None, None


def _overlay_parts(rel: str) -> tuple[str, ...]:
    parts = PurePosixPath(rel).parts
    if (
        not parts
        or rel.startswith("/")
        or any(part in ("", ".", "..") for part in parts)
        or parts[0] == ".git"
    ):
        raise OverlayError(f"unsafe overlay path: {rel!r}")
    return parts


def _checkout_parent(checkout: Path, rel: str, *, create: bool) -> Path | None:
    """Return the checkout directory holding rel, never passing through a symlink."""
    parts = _overlay_parts(rel)
    current = checkout
    for part in parts[:-1]:
        current = current / part
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            if not create:
                return None
            os.mkdir(current, 0o755)
            continue
        if not stat.S_ISDIR(info.st_mode):
            raise OverlayError(f"a parent of {rel!r} is not a directory in the checkout")
    return current


def _remove_checkout_entry(destination: Path, rel: str) -> None:
    try:
        info = os.lstat(destination)
    except FileNotFoundError:
        return
    if stat.S_ISDIR(info.st_mode):
        try:
            os.rmdir(destination)
        except OSError as exc:
            raise OverlayError(f"{rel!r} is a non-empty directory in the checkout") from exc
    else:
        os.unlink(destination)


def _prune_empty_parents(checkout: Path, rel: str) -> None:
    parts = _overlay_parts(rel)
    for depth in range(len(parts) - 1, 0, -1):
        try:
            os.rmdir(checkout.joinpath(*parts[:depth]))
        except OSError:
            break


def _copy_into_checkout(source: Path, checkout: Path, rel: str) -> None:
    """Copy one working-tree entry, reading the source without following symlinks."""
    dir_fd, name, problem = _open_parent_dir(source, rel)
    if problem == "absent":
        return  # vanished after enumeration; verification reports the mismatch
    if problem is not None or dir_fd is None:
        raise OverlayError(f"cannot read {rel!r} without following a symlink ({problem})")
    try:
        try:
            info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
        except (FileNotFoundError, NotADirectoryError):
            return
        parent = _checkout_parent(checkout, rel, create=True)
        if parent is None:
            raise OverlayError(f"cannot create the parent directories of {rel!r}")
        destination = parent / PurePosixPath(rel).name
        _remove_checkout_entry(destination, rel)
        if stat.S_ISLNK(info.st_mode):
            os.symlink(os.readlink(name, dir_fd=dir_fd), destination)
            return
        if not stat.S_ISREG(info.st_mode):
            raise OverlayError(f"{rel!r} is not a regular file or symlink")
        mode = 0o755 if info.st_mode & stat.S_IXUSR else 0o644
        source_fd = _open_regular_at(dir_fd, name)
        if source_fd is None:
            raise OverlayError(f"cannot read {rel!r} as a regular file")
        with os.fdopen(source_fd, "rb") as reader:
            target_fd = os.open(
                destination,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                mode,
            )
            with os.fdopen(target_fd, "wb") as writer:
                shutil.copyfileobj(reader, writer, 1024 * 1024)
        os.chmod(destination, mode)
    finally:
        os.close(dir_fd)


def apply_overlay(source: Path, checkout: Path, inspection: ReviewSourceInspection) -> None:
    """Delete removed paths, then copy changed and untracked working-tree entries."""
    paths = inspection.overlay_paths
    for rel in paths:
        if inspection.states[rel][0] == "absent":
            parent = _checkout_parent(checkout, rel, create=False)
            if parent is not None:
                _remove_checkout_entry(parent / PurePosixPath(rel).name, rel)
                _prune_empty_parents(checkout, rel)
    for rel in paths:
        if inspection.states[rel][0] != "absent":
            _copy_into_checkout(source, checkout, rel)


def verify_overlay(
    source: Path, checkout: Path, inspection: ReviewSourceInspection
) -> list[str]:
    """Compare the checkout with the recorded state, and the source now with the enumeration.

    The checkout is held to the state recorded at inspection, which the
    receipt lists; the source is rechecked separately, so neither side is
    judged against a live read of the other.
    """
    problems: list[str] = []
    head_now = _source_head(source)
    if head_now != inspection.pinned_head:
        problems.append(
            f"source HEAD moved from {inspection.pinned_head} to {head_now or 'nothing'}"
        )
    untracked_set = set(inspection.untracked)

    def source_state(rel: str) -> tuple[Any, ...]:
        if deletion_only(inspection.tracked, untracked_set, rel):
            return ABSENT_STATE
        return path_state(source, rel)

    for rel in inspection.overlay_paths:
        if path_state(checkout, rel) != inspection.states[rel]:
            problems.append(f"checkout differs from the recorded source state: {rel}")
    tracked, untracked, error = enumerate_source_changes(source)
    if tracked is None or untracked is None:
        problems.append(f"could not enumerate the source changes again: {error}")
        return problems
    if tracked != inspection.tracked or untracked != inspection.untracked:
        problems.append("the source's changed paths differ from the first enumeration")
    for rel in inspection.changed_paths:
        if source_state(rel) != inspection.states.get(rel):
            problems.append(f"source changed since enumeration: {rel}")
    return problems


def unsafe_checkout_symlinks(checkout: Path) -> list[dict[str, str]]:
    """List checkout symlinks, from HEAD or the overlay, that could lead out of it.

    A symlink is unsafe when its target is absolute or when it resolves
    outside the checkout; the top-level .git is not walked.
    """
    checkout_real = os.path.realpath(checkout)
    problems: list[dict[str, str]] = []
    pending: list[tuple[str, str]] = [(str(checkout), "")]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as iterator:
            for entry in iterator:
                if not prefix and entry.name == ".git":
                    continue
                rel = prefix + entry.name
                if entry.is_symlink():
                    if os.path.isabs(os.readlink(entry.path)):
                        problem = "symlink in the checkout has an absolute target"
                    elif _resolves_outside(checkout_real, Path(entry.path)):
                        problem = "symlink in the checkout resolves outside the checkout"
                    else:
                        continue
                    problems.append({"path": rel, "problem": problem})
                elif entry.is_dir(follow_symlinks=False):
                    pending.append((entry.path, rel + "/"))
    return sorted(problems, key=lambda item: item["path"])


def target_digest(root: Path) -> tuple[str, int]:
    """Return the version-1 target digest of a tree and its entry count.

    Entries are (relative path, type, executable bit, SHA-256 of the file bytes
    or the symlink target) for every file and symlink outside the top-level
    .git, sorted by path bytes. Inodes and timestamps are left out, so an
    identical tree in another directory has the same digest.
    """
    entries: list[tuple[bytes, bytes]] = []
    pending: list[tuple[str, bytes]] = [(str(root), b"")]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as iterator:
            for entry in iterator:
                name = os.fsencode(entry.name)
                if not prefix and name == b".git":
                    continue
                rel = prefix + name
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    pending.append((entry.path, rel + b"/"))
                elif stat.S_ISLNK(info.st_mode):
                    link = hashlib.sha256(os.fsencode(os.readlink(entry.path))).hexdigest()
                    entries.append((rel, b"symlink\0" + b"0\0" + link.encode("ascii")))
                elif stat.S_ISREG(info.st_mode):
                    executable = b"1" if info.st_mode & stat.S_IXUSR else b"0"
                    content = sha256_file(Path(entry.path)).encode("ascii")
                    entries.append((rel, b"file\0" + executable + b"\0" + content))
                else:
                    raise OverlayError(f"unsupported entry in the tree: {os.fsdecode(rel)!r}")
    digest = hashlib.sha256(b"vibe-orchestrate-target-digest-v1\n")
    for rel, record in sorted(entries):
        digest.update(rel + b"\0" + record + b"\n")
    return digest.hexdigest(), len(entries)


def _keep_checkout(checkout: Path, quarantine: Path, reason: str) -> dict[str, Any]:
    if not os.path.lexists(checkout):
        return {"path": str(checkout), "disposition": "not_created", "reason": reason}
    try:
        os.rename(checkout, quarantine)
    except OSError as exc:
        return {
            "path": str(checkout),
            "disposition": "quarantine_failed",
            "reason": reason,
            "error": f"{type(exc).__name__}: {exc}",
        }
    return {
        "path": str(checkout),
        "disposition": "quarantined",
        "quarantine_path": str(quarantine),
        "reason": reason,
    }


def _finish_review_run(
    args: argparse.Namespace,
    artifact_dir: Path,
    report: dict[str, Any],
    review: dict[str, Any],
    checkout: Path,
    quarantine: Path,
    keep_reason: str | None,
    delete_reason: str | None = None,
) -> None:
    """Write the receipt, then delete the checkout, or quarantine it when kept."""
    if keep_reason is not None:
        review["checkout"] = _keep_checkout(checkout, quarantine, keep_reason)
    elif not os.path.lexists(checkout):
        review["checkout"] = {"path": str(checkout), "disposition": "not_created"}
    else:
        reason = {"reason": delete_reason} if delete_reason else {}
        review["checkout"] = {"path": str(checkout), "disposition": "pending_delete", **reason}
        write_json(artifact_dir / "receipt.json", report)
        try:
            shutil.rmtree(checkout)
        except OSError as exc:
            review["checkout"] = {
                "path": str(checkout),
                "disposition": "delete_failed",
                **reason,
                "error": f"{type(exc).__name__}: {exc}",
            }
        else:
            review["checkout"] = {"path": str(checkout), "disposition": "deleted", **reason}
    _write_report(args, artifact_dir, report)


def _review_in_checkout(
    args: argparse.Namespace,
    artifact_dir: Path,
    report: dict[str, Any],
    review: dict[str, Any],
    inspection: ReviewSourceInspection,
    checkout: Path,
    prompt: AdapterPrompt,
) -> tuple[int, str | None, str | None]:
    """Build, overlay, verify, and run.

    Returns (exit status, reason to keep the checkout, reason recorded when it
    is deleted).
    """
    root = inspection.root
    failed_stage, reason = build_review_checkout(root, checkout, inspection.pinned_head)
    if failed_stage is not None:
        moved = _source_head(root) != inspection.pinned_head
        report.update({
            "failure_kind": (
                "review_source_changed"
                if failed_stage == "verify" or moved
                else "git_baseline_unavailable"
            ),
            "reason": reason,
        })
        return 2, f"checkout build failed at the {failed_stage} step", None
    try:
        apply_overlay(root, checkout, inspection)
    except (OverlayError, OSError) as exc:
        problems = [f"the overlay could not be applied: {exc}"]
    else:
        problems = verify_overlay(root, checkout, inspection)
    review["verification"] = {"ok": not problems, "problems": problems}
    if problems:
        report.update({
            "failure_kind": "review_source_changed",
            "reason": "; ".join(problems[:MAX_REASON_PATHS]),
        })
        return 2, "the overlay did not verify against the source", None
    unsafe_links = unsafe_checkout_symlinks(checkout)
    if unsafe_links:
        review["unsupported_paths"] = unsafe_links
        report.update({
            "failure_kind": "review_source_unsupported",
            "reason": "unsupported symlinks in the review checkout: " + "; ".join(
                f"{item['path']} ({item['problem']})" for item in unsafe_links[:MAX_REASON_PATHS]
            ),
        })
        return 2, None, "the checkout has unsupported symlinks; the worker never ran"
    try:
        digest, entry_count = target_digest(checkout)
    except (OverlayError, OSError) as exc:
        report.update({"failure_kind": "manifest_unavailable", "reason": f"target digest: {exc}"})
        return 2, "the target digest could not be computed", None
    review["target_digest_version"] = TARGET_DIGEST_VERSION
    review["target_digest"] = digest
    review["target_entries"] = entry_count
    git_env = checkout_git_env()
    before_head = git_head(checkout, env=git_env)
    before_git_metadata = git_metadata_snapshot(checkout, env=git_env)
    if before_head is None or before_git_metadata is None:
        report.update({
            "failure_kind": "git_baseline_unavailable",
            "reason": "a Git probe of the review checkout failed",
        })
        return 2, None, None
    before_manifest, manifest_error = filesystem_manifest(
        checkout, args.manifest_max_files, args.manifest_max_total_bytes, []
    )
    if before_manifest is None:
        report.update({"failure_kind": "manifest_unavailable", "reason": manifest_error})
        return 2, None, None
    invocation = _invoke_adapter_prompt(
        args,
        prompt=prompt,
        cwd=checkout,
        artifact_dir=artifact_dir / "run",
        expected_exact=args.expected_exact,
        ephemeral=True,
        process_group=True,
    )
    report["preflight_receipt"] = str(Path(args.preflight_receipt).resolve())
    report["invocation"] = invocation
    _reconcile_scope(
        args,
        report,
        invocation,
        checkout,
        before_head=before_head,
        before_git_metadata=before_git_metadata,
        before_manifest=before_manifest,
        manifest_exclusions=[],
        allowed=[],
        git_env=git_env,
        track_changed_paths=False,
    )
    process = invocation.get("process") or {}
    keep_reasons: list[str] = []
    if not report["change_manifest"]["scope_ok"]:
        # Kept as evidence, whichever failure kind is primary.
        keep_reasons.append("the post-run scope check failed")
    if not process.get("exit_confirmed", True):
        keep_reasons.append("the runner's exit could not be confirmed")
        report["ok"] = False
        if invocation["ok"]:
            report["failure_kind"] = "runner_exit_unconfirmed"
    keep_reason = "; ".join(keep_reasons) or None
    signal_name = process.get("signal_received")
    if signal_name:
        return 128 + int(signal.Signals[signal_name]), keep_reason, None
    return (0 if report["ok"] else 5), keep_reason, None


def review_artifact_dir(value: str) -> tuple[Path | None, str | None]:
    """Resolve --artifact-dir's parent but not the directory itself, which must not exist."""
    raw = Path(os.path.abspath(value))
    if raw.name in ("", ".", ".."):
        return None, f"--artifact-dir must name a new directory: {value!r}"
    try:
        parent = raw.parent.resolve(strict=True)
    except OSError:
        return None, f"the parent of --artifact-dir must exist: {raw.parent}"
    if not parent.is_dir():
        return None, f"the parent of --artifact-dir is not a directory: {parent}"
    return parent / raw.name, None


def command_run_review_source(args: argparse.Namespace) -> int:
    if sys.platform == "win32":
        return _print_setup_failure(
            "review_source_platform_unsupported", "--review-source is unsupported on Windows"
        )
    mode_error = review_source_mode_error(args)
    if mode_error:
        return _print_setup_failure("review_source_invalid", mode_error)
    artifact_dir, artifact_error = review_artifact_dir(args.artifact_dir)
    if artifact_dir is None:
        return _print_setup_failure("review_source_invalid", artifact_error or "bad --artifact-dir")
    location, location_error = locate_review_source(Path(args.review_source))
    if location is None:
        return _print_setup_failure(
            "review_source_invalid", location_error or "--review-source is not usable"
        )
    placement_error = review_source_placement_error(
        location, artifact_dir, args.mission_file, codex_home()
    )
    if placement_error:
        return _print_setup_failure("review_source_invalid", placement_error)
    try:
        os.mkdir(artifact_dir, 0o700)
    except FileExistsError:
        return _print_setup_failure(
            "review_source_invalid",
            f"--artifact-dir already exists: {artifact_dir}; a review-source run needs a new directory",
        )
    except OSError as exc:
        return _print_setup_failure(
            "review_source_invalid", f"cannot create --artifact-dir {artifact_dir}: {exc}"
        )
    artifact_dir.chmod(0o700)
    report: dict[str, Any] = {
        "schema_version": 1,
        "kind": "codex_delegate_run",
        "created_at_epoch": utc_epoch(),
        "ok": False,
    }
    # The artifact directory was just created, so no earlier result can be in it.
    checkout = artifact_dir / "checkout"
    quarantine = artifact_dir / "checkout.quarantine"
    static, version = static_preflight(args)
    report["static"] = static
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
    if getattr(args, "manifest_exclude", []):
        report.update({
            "failure_kind": "invalid_manifest_exclusion",
            "reason": "--manifest-exclude is allowed only for workspace-write runs",
        })
        _write_report(args, artifact_dir, report)
        return 2
    root = location.toplevel
    review: dict[str, Any] = {
        "source": str(root),
        "git_dir": str(location.git_dir),
        "common_git_dir": str(location.common_dir),
    }
    report["review_source"] = review
    inspection, failure_kind, reason, details = inspect_review_source(
        root, list(getattr(args, "overlay_exclude", []) or [])
    )
    review.update(details)
    if inspection is None:
        report.update({"failure_kind": failure_kind, "reason": reason})
        _write_report(args, artifact_dir, report)
        return 2
    review["overlaid_paths"] = [inspection.overlay_entry(path) for path in inspection.overlay_paths]
    review["excluded_paths"] = [
        {"path": path, "status": inspection.status(path)} for path in inspection.excluded
    ]
    prompt, task_contract, task_error = resolve_run_task(
        args,
        root,
        artifact_dir,
        write_capable=False,
        allowed=[],
        adapter_note=exclusion_note(inspection.excluded),
    )
    if task_error or prompt is None or task_contract is None:
        report.update({"failure_kind": "task_contract_invalid", "reason": task_error})
        _write_report(args, artifact_dir, report)
        return 2
    report["task_contract"] = task_contract
    review["mission_sha256"] = task_contract.get("mission_sha256")
    try:
        exit_status, keep_reason, delete_reason = _review_in_checkout(
            args, artifact_dir, report, review, inspection, checkout, prompt
        )
    except BaseException as exc:
        review["checkout"] = _keep_checkout(
            checkout, quarantine, f"the helper stopped with {type(exc).__name__}"
        )
        report["helper_error"] = f"{type(exc).__name__}: {exc}"
        try:
            write_json(artifact_dir / "receipt.json", report)
        except OSError:
            pass
        raise
    _finish_review_run(
        args, artifact_dir, report, review, checkout, quarantine, keep_reason, delete_reason
    )
    return exit_status


def command_run(args: argparse.Namespace) -> int:
    if getattr(args, "review_source", None):
        return command_run_review_source(args)
    if getattr(args, "overlay_exclude", None):
        return _print_setup_failure(
            "review_source_invalid", "--overlay-exclude requires --review-source"
        )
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
    stale_error = stale_result_error(artifact_dir)
    if stale_error:
        _write_report(args, artifact_dir, {
            "schema_version": 1,
            "kind": "codex_delegate_run",
            "created_at_epoch": utc_epoch(),
            "ok": False,
            "failure_kind": "stale_result_file",
            "reason": stale_error,
        })
        return 2
    static, version = static_preflight(args)
    report: dict[str, Any] = {
        "schema_version": 1,
        "kind": "codex_delegate_run",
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
    with windows_workspace_temp(args, cwd, report) as workspace_temp:
        if report.get("workspace_temp_errors"):
            status = 2
        else:
            status = _run_workspace(args, cwd, artifact_dir, report, workspace_temp)
    _write_report(args, artifact_dir, report)
    return 5 if status == 0 and not report["ok"] else status


def _run_workspace(
    args: argparse.Namespace,
    cwd: Path,
    artifact_dir: Path,
    report: dict[str, Any],
    workspace_temp: Path | None,
) -> int:
    before_head = git_head(cwd)
    before_changed = git_changed_paths(cwd)
    before_git_metadata = git_metadata_snapshot(cwd)
    if before_head is None or before_changed is None or before_git_metadata is None:
        report.update({
            "failure_kind": "git_baseline_unavailable",
            "reason": "delegation cwd must be a Git repository with a HEAD commit",
        })
        return 2
    manifest_exclusions, exclusion_error = normalize_manifest_exclusions(
        cwd, getattr(args, "manifest_exclude", [])
    )
    if exclusion_error:
        report.update({"failure_kind": "invalid_manifest_exclusion", "reason": exclusion_error})
        return 2
    if manifest_exclusions and args.sandbox != "workspace-write":
        report.update({
            "failure_kind": "invalid_manifest_exclusion",
            "reason": "--manifest-exclude is allowed only for workspace-write runs",
        })
        return 2
    if workspace_temp is not None:
        manifest_exclusions = sorted([*manifest_exclusions, workspace_temp.name])
    before_manifest, manifest_error = filesystem_manifest(
        cwd,
        args.manifest_max_files,
        args.manifest_max_total_bytes,
        manifest_exclusions,
    )
    if before_manifest is None:
        report.update({"failure_kind": "manifest_unavailable", "reason": manifest_error})
        return 2
    if before_changed:
        report.update({
            "failure_kind": "worktree_not_clean",
            "reason": "workspace-write and read-only delegation require a clean baseline",
            "baseline_changed_paths": before_changed,
        })
        return 2
    allowed, allowed_error = normalize_allowed_write_paths(cwd, args.allowed_write)
    if allowed_error:
        report.update({"failure_kind": "invalid_write_allowlist", "reason": allowed_error})
        return 2
    if args.sandbox == "workspace-write" and not allowed:
        report.update({
            "failure_kind": "write_allowlist_required",
            "reason": "workspace-write requires at least one --allowed-write path",
        })
        return 2
    prompt, task_contract, task_error = resolve_run_task(
        args,
        cwd,
        artifact_dir,
        write_capable=args.sandbox == "workspace-write",
        allowed=allowed or [],
    )
    if task_error or prompt is None:
        report.update({"failure_kind": "task_contract_invalid", "reason": task_error})
        return 2
    report["task_contract"] = task_contract
    invocation = _invoke_adapter_prompt(
        args,
        prompt=prompt,
        cwd=cwd,
        artifact_dir=artifact_dir / "run",
        expected_exact=args.expected_exact,
        ephemeral=True,
        workspace_temp=workspace_temp,
    )
    report["preflight_receipt"] = str(Path(args.preflight_receipt).resolve())
    report["invocation"] = invocation
    _reconcile_scope(
        args,
        report,
        invocation,
        cwd,
        before_head=before_head,
        before_git_metadata=before_git_metadata,
        before_manifest=before_manifest,
        manifest_exclusions=manifest_exclusions,
        allowed=allowed,
    )
    return 0 if report["ok"] else 5


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--model", required=True, help="model name passed to `codex exec --model`")
    parser.add_argument(
        "--reasoning-effort",
        choices=("low", "medium", "high", "xhigh"),
        default="low",
        help="model_reasoning_effort for the worker (default: %(default)s)",
    )
    parser.add_argument(
        "--sandbox",
        choices=("read-only", "workspace-write"),
        default="read-only",
        help=(
            "Codex sandbox mode (default: %(default)s); workspace-write requires "
            "--result-schema worker-report-v1 and, for run, --allowed-write"
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="seconds allowed for the Codex process; must be positive (default: %(default)s)",
    )
    parser.add_argument(
        "--artifact-dir",
        required=True,
        help=(
            "directory for the receipt and logs (created with mode 0700); for run it must be outside "
            "--cwd; with --review-source it must not exist yet (its parent must), lie outside the "
            "source working tree and its Git directories, and it receives the review checkout"
        ),
    )
    parser.add_argument(
        "--codex-binary", default="codex", help="Codex executable to use (default: %(default)s)"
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
        help="extra environment variable name to pass to the Codex process (repeatable)",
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
        help='run static checks and one tool-capable canary',
        epilog="failure_kind values (null in the stdout summary and run receipt when ok; a successful preflight receipt omits the key):\n  codex_not_found           the codex binary was not found\n  codex_version_failed      `codex --version` failed\n  codex_state_not_writable  codex state directory is not writable\n  authentication_failed     login check failed, or the codex process reported an authentication error\n  timeout                   the codex process hit --timeout\n  network_unavailable       the codex process reported a network failure\n  cli_contract_mismatch     the codex CLI rejected an option the adapter passes\n  receipt_mismatch          codex exited 0 but the result failed the checks\n  provider_failed           any other codex failure\n  file_probe_failed         the canary ran but the file probe did not match\n  workspace_temp_failed    Windows temporary directory setup or cleanup failed\n\nResults:\n  <artifact-dir>/canary/last_message.txt  the canary's final message; absent if the runner wrote none\n  <artifact-dir>/canary/stdout.jsonl, stderr.txt  runner diagnostics\n  <artifact-dir>/receipt.json             the preflight receipt (pass it to run); early failures can leave only this file\n  Reusing this directory for run replaces receipt.json.\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common(preflight)
    preflight.set_defaults(func=command_preflight)
    run = sub.add_parser(
        "run",
        help='run one bounded Codex delegation',
        epilog="failure_kind values (null in the stdout summary and run receipt when ok; a successful preflight receipt omits the key):\n  codex_not_found           the codex binary was not found\n  codex_version_failed      `codex --version` failed\n  codex_state_not_writable  codex state directory is not writable\n  authentication_failed     login check failed, or the codex process reported an authentication error\n  artifact_dir_inside_cwd   --artifact-dir is inside --cwd (stdout only, no receipt.json)\n  stale_result_file         <artifact-dir>/run/last_message.txt is left from an earlier --cwd run; use a fresh --artifact-dir (--review-source always needs a new one)\n  preflight_required        preflight receipt missing, failed, stale, or for different settings\n  cwd_invalid               --cwd is not a directory\n  git_baseline_unavailable  --cwd is not a Git repository with a HEAD commit, or a Git probe of it, of the --review-source repository, or of the review checkout failed\n  invalid_manifest_exclusion  bad --manifest-exclude, or used without write mode\n  manifest_unavailable      the filesystem manifest, or the review checkout's target digest, could not be built\n  worktree_not_clean        --cwd has uncommitted changes before the run\n  invalid_write_allowlist   bad --allowed-write path\n  write_allowlist_required  write mode without any --allowed-write\n  task_contract_invalid     task inputs invalid (profile, targets, or mission)\n  review_source_invalid     --review-source misuse: with a task profile, workspace-write, or --allowed-write, or without a mission; not the top level of a Git working tree, or no HEAD commit; --artifact-dir or --mission-file inside its working tree or Git directories; CODEX_HOME inside them; an --artifact-dir that already exists or has no parent directory; an --overlay-exclude that names no changed path or comes without --review-source (stdout only, no receipt.json, when found before --artifact-dir is created)\n  review_source_platform_unsupported  --review-source on Windows (stdout only, no receipt or artifact directory)\n  review_source_conflicted  the --review-source index has unmerged entries\n  review_source_unsupported a changed path is a submodule or inside one, lies below a directory that is a symlink, has a filter attribute (such as Git LFS), is a symlink resolving outside the working tree, or is not a readable regular file or symlink; or a symlink in the built checkout, from HEAD or the overlay, has an absolute target or resolves outside the checkout (the unused checkout is then deleted); the reason names the paths\n  review_source_sensitive   a new file to copy (untracked, or added to the index: staged, force-added, or intent-to-add) has a credential-like name (such as .env, *.pem, *.key, *.ppk, id_rsa) or a private-key header (PEM, or a line starting PuTTY-User-Key-File-) anywhere in it; modified tracked files are not scanned; the reason names the paths, never contents (--overlay-exclude leaves a file out)\n  review_source_changed     the source or the built checkout stopped matching the pinned state (HEAD moved, files changed while copying, or the checkout kept a reflog, a local branch, a remote-tracking ref, or remote configuration); the checkout is kept as checkout.quarantine\n  scope_violation           the run worked but the scope check failed: changes outside the allowed paths, HEAD or Git metadata changed, reported files mismatch, or scope evidence unavailable; a --review-source checkout is then kept as checkout.quarantine, also when another failure kind is primary\n  timeout                   the codex process hit --timeout\n  runner_exit_unconfirmed   the --review-source worker returned but its process group or output pipes did not close (a descendant escaped); the run is not ok and the checkout is kept as checkout.quarantine\n  interrupted               the helper got SIGTERM or SIGINT while a --review-source worker ran; the worker's process group was stopped and the exit status is 128 + the signal number\n  network_unavailable       the codex process reported a network failure\n  cli_contract_mismatch     the codex CLI rejected an option the adapter passes\n  receipt_mismatch          codex exited 0 but the result failed the checks\n  provider_failed           any other codex failure\n  workspace_temp_failed    Windows temporary directory setup or cleanup failed\n\nResults:\n  <artifact-dir>/run/last_message.txt  the worker's final message; absent if the runner wrote none\n  <artifact-dir>/run/stdout.jsonl, stderr.txt  runner diagnostics\n  <artifact-dir>/receipt.json          the run receipt; early failures can leave only this file; with --review-source, review_source.overlaid_paths gives each copied path's status, type (file, symlink, or deleted), executable bit, and sha256 (of the bytes, or of a symlink's target text)\n  <artifact-dir>/checkout             --review-source only: the disposable review checkout, deleted after the receipt is written (once the worker has exited) unless kept as checkout.quarantine\n  <artifact-dir>/checkout.quarantine   --review-source only: a checkout kept because it could not be built or verified, the post-run scope check failed, or the worker's exit was not confirmed; review_source.checkout in the receipt says why\n  stdout                               a JSON summary; with --print-last-message a successful run adds last_message_text (at most 16 KiB, cut on a UTF-8 boundary) and last_message_truncated\n  Reusing the preflight artifact directory replaces its receipt.json.\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common(run)
    workspace = run.add_mutually_exclusive_group(required=True)
    workspace.add_argument(
        "--cwd",
        help=(
            "Git repository (with a HEAD commit and a clean worktree) the worker runs in; "
            "exactly one of --cwd and --review-source"
        ),
    )
    workspace.add_argument(
        "--review-source",
        help=(
            "top level of a Git working tree whose HEAD plus uncommitted working-tree changes "
            "(tracked changes, and untracked files that are not ignored) the worker reviews in a "
            "disposable checkout under --artifact-dir; a path removed from the index is deleted "
            "there even if the file is still on disk; the source repository is only read; needs "
            "--sandbox read-only, --mission-file or --mission-stdin, and CODEX_HOME outside the source"
        ),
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
        help=(
            "regular file outside --cwd, or outside the --review-source working tree and Git "
            "directories, holding the coordinator-written mission text"
        ),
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
        "--overlay-exclude",
        action="append",
        default=[],
        help=(
            "changed path, exactly as Git lists it relative to the --review-source top level, left "
            "out of the review checkout (repeatable): a tracked path keeps its HEAD state, an "
            "untracked file is not copied; listed in the receipt and named to the worker"
        ),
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
    if args.sandbox == "workspace-write" and args.result_schema != "worker-report-v1":
        raise SystemExit("workspace-write requires --result-schema worker-report-v1")
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
