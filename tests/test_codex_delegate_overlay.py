"""Real-Git tests for the Codex delegate's --review-source overlay mode.

Every test builds its own source repository under pytest's tmp_path, runs a
fake `codex` (real `git`), and never points the helper at this repository.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = ROOT / "skills" / "vibe-orchestrate" / "scripts"
if not SCRIPT_DIR.is_dir():
    SCRIPT_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import codex_delegate as M  # noqa: E402

SCRIPT = (SCRIPT_DIR / "codex_delegate.py").resolve()
MISSION = "Review the uncommitted changes in this checkout and report findings.\n"
FAKE_ENV_NAMES = (
    "FAKE_CODEX_PROMPT_CAPTURE",
    "FAKE_CODEX_TREE_CAPTURE",
    "FAKE_CODEX_WRITE",
    "FAKE_CODEX_FAIL",
    "FAKE_CODEX_SLEEP",
    "FAKE_CODEX_PID_FILE",
    "FAKE_CODEX_MESSAGE",
    "FAKE_CODEX_MESSAGE_REPEAT",
    "FAKE_CODEX_ESCAPE",
    "FAKE_CODEX_GIT_REF",
)
PASSTHROUGH = [flag for name in FAKE_ENV_NAMES for flag in ("--env-passthrough", name)]

FAKE_CODEX = r'''#!/usr/bin/env python3
import json, os, pathlib, shutil, subprocess, sys, time
a = sys.argv[1:]
if a == ['--version']:
    print('codex-cli fake-1.0'); raise SystemExit(0)
if a == ['login', 'status']:
    print('Logged in using fake auth'); raise SystemExit(0)
def value(flag): return a[a.index(flag) + 1]
out = pathlib.Path(value('-o'))
prompt = sys.stdin.read()
cwd = pathlib.Path.cwd()
env = os.environ
read_only = value('-s') == 'read-only'
report = {'files': [], 'compile': {'status': 'SKIPPED', 'detail': 'fake'}, 'decisions': [], 'blockers': []}
if (cwd / 'probe-marker.txt').exists():
    if not read_only and 'create probe-output.txt' in prompt:
        (cwd / 'probe-output.txt').write_text('CODEX_CANARY_WRITE\n')
        report['files'] = ['probe-output.txt']
    message = json.dumps(report) if '--output-schema' in a else 'CODEX_DELEGATE_READY'
else:
    if env.get('FAKE_CODEX_PROMPT_CAPTURE'):
        pathlib.Path(env['FAKE_CODEX_PROMPT_CAPTURE']).write_text(prompt)
    if env.get('FAKE_CODEX_TREE_CAPTURE'):
        shutil.copytree(cwd, env['FAKE_CODEX_TREE_CAPTURE'], symlinks=True,
                        ignore=lambda d, names: ['.git'] if pathlib.Path(d) == cwd else [])
    if env.get('FAKE_CODEX_WRITE') == '1':
        (cwd / 'review-notes.txt').write_text('written by the reviewer\n')
        report['files'] = ['review-notes.txt']
    if env.get('FAKE_CODEX_GIT_REF') == '1':
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'update-ref',
                        'refs/heads/reviewer-made', 'HEAD'], check=True)
    if env.get('FAKE_CODEX_ESCAPE'):
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'],
                                 start_new_session=True)
        pathlib.Path(env['FAKE_CODEX_ESCAPE']).write_text(str(child.pid))
    if env.get('FAKE_CODEX_SLEEP'):
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        pathlib.Path(env['FAKE_CODEX_PID_FILE']).write_text(f'{os.getpid()} {child.pid}')
        time.sleep(float(env['FAKE_CODEX_SLEEP']))
    if env.get('FAKE_CODEX_FAIL') == '1':
        print('fake provider failure', file=sys.stderr)
        raise SystemExit(1)
    if '--output-schema' in a:
        message = json.dumps(report)
    else:
        message = env.get('FAKE_CODEX_MESSAGE', 'Review: no findings.') * int(env.get('FAKE_CODEX_MESSAGE_REPEAT', '1'))
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(message, encoding='utf-8')
print(json.dumps({'type': 'thread.started', 'thread_id': 'fake-thread'}))
print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 7, 'output_tokens': 3}}))
'''


def base_env(tmp_path: Path) -> dict[str, str]:
    """Environment with a fake codex first on PATH and an isolated Git config."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    codex = bin_dir / "codex"
    codex.write_text(FAKE_CODEX, encoding="utf-8")
    codex.chmod(0o755)
    codex_home = tmp_path / "codex-home"
    codex_home.mkdir()
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text(
        "[user]\n\tname = Overlay Test\n\temail = overlay@example.invalid\n"
        "[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
    )
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("GIT_", "FAKE_CODEX_"))
    }
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["CODEX_HOME"] = str(codex_home)
    env["GIT_CONFIG_GLOBAL"] = str(gitconfig)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


def git(env: dict[str, str], cwd: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=cwd, env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def snapshot(root: Path) -> dict[str, tuple]:
    """Type, mode, size, mtime, and content hash of every entry, .git included."""
    entries: dict[str, tuple] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        directory = Path(dirpath)
        for path in [directory, *(directory / name for name in dirnames + filenames)]:
            rel = path.relative_to(root).as_posix()
            if rel in entries:
                continue
            info = os.lstat(path)
            if stat.S_ISLNK(info.st_mode):
                payload = os.readlink(path)
            elif stat.S_ISREG(info.st_mode):
                payload = hashlib.sha256(path.read_bytes()).hexdigest()
            else:
                payload = None
            entries[rel] = (
                stat.S_IFMT(info.st_mode),
                info.st_mode & 0o7777,
                info.st_size,
                info.st_mtime_ns,
                payload,
            )
    return entries


def make_source(env: dict[str, str], tmp_path: Path) -> Path:
    """A repository with a modification, deletion, renames, untracked and ignored files."""
    src = tmp_path / "source"
    src.mkdir()
    git(env, src, "init", "-q")
    files = {
        "keep.txt": "unchanged\n",
        "modify.txt": "before\n",
        "delete.txt": "to be deleted\n",
        "rename-old.txt": "renamed with git mv\n",
        "moved-old.txt": "renamed with plain mv\n",
        "staged.txt": "head\n",
        "tool.sh": "#!/bin/sh\necho tool\n",
        ".gitignore": ".env\n",
    }
    for name, text in files.items():
        (src / name).write_text(text, encoding="utf-8")
    os.symlink("keep.txt", src / "link-in")
    git(env, src, "add", "-A")
    git(env, src, "commit", "-q", "-m", "initial")
    (src / "modify.txt").write_text("after\n", encoding="utf-8")
    (src / "delete.txt").unlink()
    git(env, src, "mv", "rename-old.txt", "rename-new.txt")
    (src / "moved-old.txt").rename(src / "moved-new.txt")
    (src / "staged.txt").write_text("staged\n", encoding="utf-8")
    git(env, src, "add", "staged.txt")
    (src / "staged.txt").write_text("worktree\n", encoding="utf-8")
    (src / "tool.sh").chmod(0o755)
    (src / "new-file.txt").write_text("brand new\n", encoding="utf-8")
    (src / "docs").mkdir()
    (src / "docs" / "guide.md").write_text("# guide\n", encoding="utf-8")
    os.symlink("keep.txt", src / "new-link")
    (src / ".env").write_text("API_TOKEN=ignored-secret-value\n", encoding="utf-8")
    # Stat-dirty but byte-identical: a plain `git diff` would rewrite .git/index here.
    os.utime(src / "keep.txt", ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
    return src


def clean_repo(env: dict[str, str], path: Path) -> Path:
    path.mkdir()
    git(env, path, "init", "-q")
    (path / "input.txt").write_text("input\n", encoding="utf-8")
    git(env, path, "add", "-A")
    git(env, path, "commit", "-q", "-m", "initial")
    return path


def wait_for(predicate, timeout: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


def pid_gone(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    try:
        status = Path(f"/proc/{pid}/stat").read_text().split(")")[-1].split()[0]
    except OSError:
        return True
    return status == "Z"


@dataclass
class Harness:
    root: Path
    env: dict[str, str]
    preflight: dict[str, Path]

    def argv(self, subcommand: str, *extra: str, sandbox: str = "read-only") -> list[str]:
        schema = "worker-report-v1" if sandbox == "workspace-write" else "none"
        return [
            sys.executable, "-I", "-B", str(SCRIPT), subcommand,
            "--model", "fake-model", "--sandbox", sandbox, "--result-schema", schema,
            *PASSTHROUGH, *extra,
        ]

    def make_preflight(self, sandbox: str = "read-only") -> Path:
        if sandbox not in self.preflight:
            artifact = self.root / f"preflight-{sandbox}"
            completed = subprocess.run(
                self.argv("preflight", "--artifact-dir", str(artifact), sandbox=sandbox),
                env=self.env, capture_output=True, text=True, timeout=60,
            )
            assert completed.returncode == 0, completed.stdout + completed.stderr
            self.preflight[sandbox] = artifact / "receipt.json"
        return self.preflight[sandbox]

    def mission(self) -> Path:
        path = self.root / "mission.md"
        if not path.exists():
            path.write_text(MISSION, encoding="utf-8")
        return path

    def run_args(self, artifact: Path, *extra: str, sandbox: str = "read-only") -> list[str]:
        return self.argv(
            "run", "--artifact-dir", str(artifact),
            "--preflight-receipt", str(self.make_preflight(sandbox)), *extra, sandbox=sandbox,
        )

    def review(
        self,
        name: str,
        source: Path,
        *extra: str,
        fake: dict[str, str] | None = None,
        mission: bool = True,
        sandbox: str = "read-only",
    ) -> tuple[subprocess.CompletedProcess[str], Path]:
        artifact = self.root / f"run-{name}"
        args = ["--review-source", str(source)]
        if mission:
            args += ["--mission-file", str(self.mission())]
        env = {**self.env, **(fake or {})}
        completed = subprocess.run(
            self.run_args(artifact, *args, *extra, sandbox=sandbox),
            env=env, capture_output=True, text=True, timeout=120,
        )
        return completed, artifact

    def cwd_run(
        self,
        name: str,
        cwd: Path,
        *extra: str,
        fake: dict[str, str] | None = None,
        sandbox: str = "read-only",
    ) -> tuple[subprocess.CompletedProcess[str], Path]:
        artifact = self.root / f"run-{name}"
        env = {**self.env, **(fake or {})}
        completed = subprocess.run(
            self.run_args(artifact, "--cwd", str(cwd), *extra, sandbox=sandbox),
            env=env, capture_output=True, text=True, timeout=120,
        )
        return completed, artifact


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    root = tmp_path.resolve()
    return Harness(root, base_env(root), {})


def receipt_of(artifact: Path) -> dict:
    return json.loads((artifact / "receipt.json").read_text(encoding="utf-8"))


def test_review_checkout_holds_working_tree_state_and_source_is_untouched(harness: Harness):
    src = make_source(harness.env, harness.root)
    pinned = git(harness.env, src, "rev-parse", "HEAD").strip()
    before = snapshot(src)
    tree = harness.root / "captured-tree"
    prompt = harness.root / "captured-prompt.txt"
    completed, artifact = harness.review(
        "success", src, "--print-last-message",
        fake={"FAKE_CODEX_TREE_CAPTURE": str(tree), "FAKE_CODEX_PROMPT_CAPTURE": str(prompt)},
    )
    receipt = receipt_of(artifact)
    assert completed.returncode == 0, completed.stdout + completed.stderr + json.dumps(receipt)
    assert snapshot(src) == before

    assert (tree / "modify.txt").read_text() == "after\n"
    assert (tree / "new-file.txt").read_text() == "brand new\n"
    assert (tree / "docs" / "guide.md").read_text() == "# guide\n"
    assert (tree / "rename-new.txt").read_text() == "renamed with git mv\n"
    assert (tree / "moved-new.txt").read_text() == "renamed with plain mv\n"
    assert (tree / "staged.txt").read_text() == "worktree\n"
    assert (tree / "keep.txt").read_text() == "unchanged\n"
    assert os.stat(tree / "tool.sh").st_mode & stat.S_IXUSR
    assert os.readlink(tree / "new-link") == "keep.txt"
    assert os.readlink(tree / "link-in") == "keep.txt"
    for absent in ("delete.txt", "rename-old.txt", "moved-old.txt", ".env"):
        assert not os.path.lexists(tree / absent), absent

    review = receipt["review_source"]
    assert review["pinned_head"] == pinned
    assert review["source"] == str(src.resolve())
    overlaid = {item["path"]: item["status"] for item in review["overlaid_paths"]}
    required = {
        "modify.txt": "M",
        "delete.txt": "D",
        "rename-old.txt": "D",
        "rename-new.txt": "A",
        "moved-old.txt": "D",
        "moved-new.txt": "untracked",
        "staged.txt": "M",
        "tool.sh": "M",
        "new-file.txt": "untracked",
        "docs/guide.md": "untracked",
        "new-link": "untracked",
    }
    assert {path: overlaid[path] for path in required} == required
    assert set(overlaid) - set(required) <= {"keep.txt"}  # stat-only change, same bytes
    assert review["excluded_paths"] == []
    assert review["mission_sha256"] == hashlib.sha256(MISSION.encode()).hexdigest()
    assert review["target_digest_version"] == 1
    assert review["target_digest"] == M.target_digest(tree)[0]
    assert review["verification"] == {"ok": True, "problems": []}
    assert review["checkout"]["disposition"] == "deleted"
    assert not (artifact / "checkout").exists()
    assert not (artifact / "checkout.quarantine").exists()

    invocation = receipt["invocation"]
    assert invocation["cwd"] == str(artifact / "checkout")
    assert invocation["process"]["process_group"] is True
    assert invocation["process"]["end_reason"] == "exited"
    assert invocation["process"]["exit_confirmed"] is True
    assert receipt["change_manifest"]["scope_ok"] is True
    assert receipt["change_manifest"]["actual_changed_paths"] == []
    received = prompt.read_text(encoding="utf-8")
    assert MISSION.strip() in received
    assert "Adapter note:" not in received
    summary = json.loads(completed.stdout)
    assert summary["ok"] is True
    assert summary["last_message_text"] == "Review: no findings."
    assert summary["last_message_truncated"] is False
    assert summary["last_message"] == str(artifact / "run" / "last_message.txt")


def test_target_digest_is_reproducible_and_content_sensitive(tmp_path: Path):
    tree = tmp_path / "tree"
    (tree / "sub").mkdir(parents=True)
    (tree / "a.txt").write_text("alpha\n")
    (tree / "sub" / "b.sh").write_text("#!/bin/sh\n")
    (tree / "sub" / "b.sh").chmod(0o755)
    os.symlink("a.txt", tree / "link")
    (tree / ".git").mkdir()
    (tree / ".git" / "HEAD").write_text("ignored\n")
    digest, count = M.target_digest(tree)
    assert count == 3
    copy = tmp_path / "elsewhere" / "copy"
    shutil.copytree(tree, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    assert M.target_digest(copy)[0] == digest
    (copy / "sub" / "b.sh").chmod(0o644)
    assert M.target_digest(copy)[0] != digest
    (copy / "sub" / "b.sh").chmod(0o755)
    (copy / "a.txt").write_text("alpha!\n")
    assert M.target_digest(copy)[0] != digest


@pytest.mark.parametrize("failure", ["runner_failure", "timeout"])
def test_failed_and_timed_out_runs_leave_source_untouched(harness: Harness, failure: str):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    pid_file = harness.root / "pids.txt"
    if failure == "runner_failure":
        completed, artifact = harness.review("fail", src, fake={"FAKE_CODEX_FAIL": "1"})
    else:
        completed, artifact = harness.review(
            "timeout", src, "--timeout", "2",
            fake={"FAKE_CODEX_SLEEP": "30", "FAKE_CODEX_PID_FILE": str(pid_file)},
        )
    receipt = receipt_of(artifact)
    assert completed.returncode == 5, json.dumps(receipt)
    assert snapshot(src) == before
    assert receipt["review_source"]["checkout"]["disposition"] == "deleted"
    assert not (artifact / "checkout").exists()
    process = receipt["invocation"]["process"]
    assert process["exit_confirmed"] is True
    if failure == "runner_failure":
        assert receipt["failure_kind"] == "provider_failed"
        assert process["end_reason"] == "exited"
    else:
        assert receipt["failure_kind"] == "timeout"
        assert receipt["invocation"]["timed_out"] is True
        assert process["end_reason"] == "timeout"
        assert process["sigterm_sent"] is True
        leader, child = (int(value) for value in pid_file.read_text().split())
        assert wait_for(lambda: pid_gone(leader) and pid_gone(child))
    assert "last_message_text" not in json.loads(completed.stdout)


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT])
def test_signal_to_helper_stops_the_runner_group(harness: Harness, signum: int):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    pid_file = harness.root / "pids.txt"
    artifact = harness.root / f"run-signal-{signum}"
    env = {**harness.env, "FAKE_CODEX_SLEEP": "60", "FAKE_CODEX_PID_FILE": str(pid_file)}
    helper = subprocess.Popen(
        harness.run_args(
            artifact, "--review-source", str(src), "--mission-file", str(harness.mission()),
            "--print-last-message",
        ),
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert wait_for(pid_file.exists), "the fake runner never started"
        helper.send_signal(signum)
        stdout, stderr = helper.communicate(timeout=60)
    finally:
        if helper.poll() is None:
            helper.kill()
    assert helper.returncode == 128 + signum, stdout + stderr
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "interrupted"
    process = receipt["invocation"]["process"]
    assert process["signal_received"] == signal.Signals(signum).name
    assert process["end_reason"] == "signal"
    assert process["sigterm_sent"] is True
    assert process["exit_confirmed"] is True
    leader, child = (int(value) for value in pid_file.read_text().split())
    assert wait_for(lambda: pid_gone(leader) and pid_gone(child))
    assert receipt["review_source"]["checkout"]["disposition"] == "deleted"
    assert not (artifact / "checkout").exists()
    assert snapshot(src) == before
    assert "last_message_text" not in json.loads(stdout)


def test_process_group_escalates_to_sigkill_and_restores_handlers(tmp_path: Path):
    before = {signum: signal.getsignal(signum) for signum in (signal.SIGTERM, signal.SIGINT)}
    ignore_term = (
        "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
        "print('started', flush=True); time.sleep(30)"
    )
    outcome = M.run_in_process_group(
        [sys.executable, "-c", ignore_term], cwd=tmp_path, env=dict(os.environ),
        input_text="", timeout=1.5, grace_seconds=0.5,
    )
    process = outcome["process"]
    assert outcome["timed_out"] is True and outcome["exit_code"] is None
    assert process["sigterm_sent"] is True and process["sigkill_sent"] is True
    assert process["returncode"] == -signal.SIGKILL
    assert process["exit_confirmed"] is True
    assert "started" in outcome["stdout"]
    assert {signum: signal.getsignal(signum) for signum in before} == before

    pid_file = tmp_path / "background.pid"
    leave_child = (
        "import subprocess, sys; child = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(30)'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
        f"open({str(pid_file)!r}, 'w').write(str(child.pid)); print('done')"
    )
    outcome = M.run_in_process_group(
        [sys.executable, "-c", leave_child], cwd=tmp_path, env=dict(os.environ),
        input_text="", timeout=20, grace_seconds=2,
    )
    process = outcome["process"]
    assert outcome["exit_code"] == 0 and process["end_reason"] == "exited"
    assert process["lingering_group_terminated"] is True
    assert process["exit_confirmed"] is True
    assert wait_for(lambda: pid_gone(int(pid_file.read_text())))


def test_unmerged_index_is_refused_before_building(harness: Harness):
    env = harness.env
    src = clean_repo(env, harness.root / "conflicted")
    git(env, src, "checkout", "-q", "-b", "other")
    (src / "input.txt").write_text("other\n")
    git(env, src, "commit", "-q", "-am", "other")
    git(env, src, "checkout", "-q", "main")
    (src / "input.txt").write_text("main\n")
    git(env, src, "commit", "-q", "-am", "main")
    merge = subprocess.run(
        ["git", "merge", "-q", "other"], cwd=src, env=env, capture_output=True, text=True
    )
    assert merge.returncode != 0
    before = snapshot(src)
    completed, artifact = harness.review("conflicted", src)
    assert completed.returncode == 2
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_conflicted"
    assert receipt["review_source"]["unmerged_paths"] == ["input.txt"]
    assert not os.path.lexists(artifact / "checkout")
    assert snapshot(src) == before


def run_in_process(monkeypatch, capsys, env: dict[str, str], argv: list[str]) -> tuple[int, dict]:
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["codex_delegate.py", *argv])
    status = M.main()
    return status, json.loads(capsys.readouterr().out)


def test_source_change_after_enumeration_quarantines_checkout(harness: Harness, monkeypatch, capsys):
    src = make_source(harness.env, harness.root)
    git_before = snapshot(src / ".git")
    artifact = harness.root / "run-changed"
    argv = harness.run_args(
        artifact, "--review-source", str(src), "--mission-file", str(harness.mission())
    )[4:]
    original = M.apply_overlay

    def overlay_then_edit_source(source, checkout, inspection):
        original(source, checkout, inspection)
        (source / "modify.txt").write_text("edited during the copy\n", encoding="utf-8")

    monkeypatch.setattr(M, "apply_overlay", overlay_then_edit_source)
    status, summary = run_in_process(monkeypatch, capsys, harness.env, argv)
    assert status == 2
    assert summary["failure_kind"] == "review_source_changed"
    receipt = receipt_of(artifact)
    review = receipt["review_source"]
    assert review["verification"]["ok"] is False
    assert any("modify.txt" in problem for problem in review["verification"]["problems"])
    assert "edited during the copy" not in json.dumps(receipt)
    assert review["checkout"]["disposition"] == "quarantined"
    assert not os.path.lexists(artifact / "checkout")
    assert (artifact / "checkout.quarantine" / "modify.txt").read_text() == "after\n"
    assert "invocation" not in receipt
    assert not (artifact / "run" / "last_message.txt").exists()
    assert snapshot(src / ".git") == git_before


def test_unconfirmed_runner_exit_quarantines_checkout(harness: Harness, monkeypatch, capsys):
    src = make_source(harness.env, harness.root)
    escaped_pid_file = harness.root / "escaped.pid"
    artifact = harness.root / "run-escaped"
    argv = harness.run_args(
        artifact, "--review-source", str(src), "--mission-file", str(harness.mission()),
        "--print-last-message",
    )[4:]
    monkeypatch.setattr(M, "PROCESS_GROUP_GRACE_SECONDS", 0.5)
    env = {**harness.env, "FAKE_CODEX_ESCAPE": str(escaped_pid_file)}
    try:
        status, summary = run_in_process(monkeypatch, capsys, env, argv)
    finally:
        if escaped_pid_file.exists():
            try:
                os.kill(int(escaped_pid_file.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass
    receipt = receipt_of(artifact)
    process = receipt["invocation"]["process"]
    assert process["streams_closed"] is False
    assert process["exit_confirmed"] is False
    assert receipt["invocation"]["ok"] is True
    assert status == 5
    assert receipt["ok"] is False
    assert receipt["failure_kind"] == "runner_exit_unconfirmed"
    assert summary["ok"] is False
    assert summary["failure_kind"] == "runner_exit_unconfirmed"
    assert "last_message_text" not in summary
    assert receipt["review_source"]["checkout"]["disposition"] == "quarantined"
    assert "exit could not be confirmed" in receipt["review_source"]["checkout"]["reason"]
    assert (artifact / "checkout.quarantine").is_dir()
    assert not os.path.lexists(artifact / "checkout")


def test_checkout_has_no_alternates_or_hardlinks_to_source_objects(harness: Harness, monkeypatch):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    pinned = git(harness.env, src, "rev-parse", "HEAD").strip()
    checkout = harness.root / "built" / "checkout"
    checkout.parent.mkdir()

    def object_inodes(repo: Path) -> set[tuple[int, int]]:
        found = set()
        for dirpath, _dirs, files in os.walk(repo / ".git" / "objects"):
            for name in files:
                info = os.lstat(Path(dirpath) / name)
                found.add((info.st_dev, info.st_ino))
        return found

    for name in list(os.environ):
        monkeypatch.delenv(name)
    for name, value in harness.env.items():
        monkeypatch.setenv(name, value)
    stage, reason = M.build_review_checkout(src.resolve(), checkout, pinned)
    assert stage is None, reason
    assert not os.path.lexists(checkout / ".git" / "objects" / "info" / "alternates")
    assert git(harness.env, checkout, "rev-parse", "HEAD").strip() == pinned
    assert git(harness.env, checkout, "remote").strip() == ""
    source_inodes = object_inodes(src)
    assert source_inodes and object_inodes(checkout)
    assert not (object_inodes(checkout) & source_inodes)
    assert snapshot(src) == before
    # Control: a plain local clone hardlinks objects, so the inode check can see sharing.
    control = harness.root / "control"
    git(harness.env, harness.root, "clone", "-q", str(src), str(control))
    if not (object_inodes(control) & source_inodes):
        pytest.skip("this filesystem does not hardlink local clones; control unavailable")


def test_outward_symlink_is_unsupported(harness: Harness):
    src = clean_repo(harness.env, harness.root / "symlinked")
    (harness.root / "outside.txt").write_text("outside the source\n")
    os.symlink("../outside.txt", src / "escape")
    before = snapshot(src)
    completed, artifact = harness.review("outward", src)
    assert completed.returncode == 2
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_unsupported"
    assert "escape" in receipt["reason"]
    assert receipt["review_source"]["unsupported_paths"] == [
        {"path": "escape", "problem": "symlink target resolves outside the working tree"}
    ]
    assert not os.path.lexists(artifact / "checkout")
    assert snapshot(src) == before


@pytest.mark.parametrize("case", ["untracked-absolute-to-ignored-env", "head-absolute-outside", "head-relative-outward"])
def test_checkout_symlinks_that_can_leave_it_are_refused(harness: Harness, case: str):
    env = harness.env
    secret = "SECRET_TOKEN=leak-check-value"
    src = clean_repo(env, harness.root / f"links-{case}")
    outside = harness.root / "outside.txt"
    outside.write_text("outside the repository\n")
    if case == "untracked-absolute-to-ignored-env":
        (src / ".gitignore").write_text(".env\n")
        (src / ".env").write_text(secret + "\n")
        os.symlink(str(src / ".env"), src / "env-link")
        expected = {"path": "env-link", "problem": "symlink in the checkout has an absolute target"}
    elif case == "head-absolute-outside":
        os.symlink(str(outside), src / "abs-out")
        git(env, src, "add", "abs-out")
        git(env, src, "commit", "-q", "-m", "absolute link")
        expected = {"path": "abs-out", "problem": "symlink in the checkout has an absolute target"}
    else:
        (src / "sub").mkdir()
        os.symlink("../../outside.txt", src / "sub" / "up-and-out")
        git(env, src, "add", "sub")
        git(env, src, "commit", "-q", "-m", "relative outward link")
        expected = {
            "path": "sub/up-and-out",
            "problem": "symlink in the checkout resolves outside the checkout",
        }
    before = snapshot(src)
    prompt = harness.root / f"prompt-{case}.txt"
    completed, artifact = harness.review(
        case, src, "--print-last-message", fake={"FAKE_CODEX_PROMPT_CAPTURE": str(prompt)}
    )
    assert completed.returncode == 2, completed.stdout + completed.stderr
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_unsupported"
    assert receipt["review_source"]["unsupported_paths"] == [expected]
    assert expected["path"] in receipt["reason"]
    checkout = receipt["review_source"]["checkout"]
    assert checkout["disposition"] == "deleted"
    assert "unsupported symlinks" in checkout["reason"]
    assert not os.path.lexists(artifact / "checkout")
    assert not os.path.lexists(artifact / "checkout.quarantine")
    assert "invocation" not in receipt and "target_digest" not in receipt["review_source"]
    assert not prompt.exists()
    summary = json.loads(completed.stdout)
    assert summary["failure_kind"] == "review_source_unsupported"
    assert "last_message_text" not in summary
    assert "leak-check-value" not in completed.stdout + completed.stderr
    for dirpath, _dirs, files in os.walk(artifact):
        for name in files:
            assert b"leak-check-value" not in (Path(dirpath) / name).read_bytes(), name
    assert snapshot(src) == before


def test_relative_in_tree_symlinks_still_work(harness: Harness):
    env = harness.env
    src = clean_repo(env, harness.root / "relative-links")
    (src / "sub").mkdir()
    os.symlink("../input.txt", src / "sub" / "up")
    git(env, src, "add", "sub")
    git(env, src, "commit", "-q", "-m", "in-tree link")
    os.symlink("input.txt", src / "rel-link")
    os.symlink("missing.txt", src / "sub" / "dangling")
    before = snapshot(src)
    tree = harness.root / "relative-tree"
    completed, artifact = harness.review(
        "relative-links", src, fake={"FAKE_CODEX_TREE_CAPTURE": str(tree)}
    )
    receipt = receipt_of(artifact)
    assert completed.returncode == 0, json.dumps(receipt)
    assert os.readlink(tree / "sub" / "up") == "../input.txt"
    assert os.readlink(tree / "rel-link") == "input.txt"
    assert os.readlink(tree / "sub" / "dangling") == "missing.txt"
    assert receipt["review_source"]["checkout"] == {
        "path": str(artifact / "checkout"), "disposition": "deleted"
    }
    assert snapshot(src) == before


def test_checkout_build_ignores_global_hooks_and_filters(harness: Harness):
    root = harness.root
    hook_marker = root / "hook-ran"
    smudge_marker = root / "smudge-ran"
    hooks = root / "global-hooks"
    hooks.mkdir()
    hook = hooks / "post-checkout"
    hook.write_text(f"#!/bin/sh\necho ran >> '{hook_marker}'\n", encoding="utf-8")
    hook.chmod(0o755)
    smudge = root / "smudge.sh"
    smudge.write_text(
        f"#!/bin/sh\necho ran >> '{smudge_marker}'\nexec sed s/raw/SMUDGED/\n", encoding="utf-8"
    )
    smudge.chmod(0o755)
    config = root / "hooked-gitconfig"
    config.write_text(
        "[user]\n\tname = Overlay Test\n\temail = overlay@example.invalid\n"
        "[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n"
        f"[core]\n\thooksPath = {hooks}\n"
        f"[filter \"mark\"]\n\tsmudge = {smudge}\n\tclean = cat\n",
        encoding="utf-8",
    )
    env = {**harness.env, "GIT_CONFIG_GLOBAL": str(config)}
    src = root / "filtered"
    src.mkdir()
    git(env, src, "init", "-q")
    (src / ".gitattributes").write_text("*.dat filter=mark\n")
    (src / "data.dat").write_text("raw bytes\n")
    git(env, src, "add", "-A")
    git(env, src, "commit", "-q", "-m", "filtered file")
    (src / "notes.txt").write_text("untracked note\n")
    # Control: an ordinary clone with this global config runs both the hook and the filter.
    control = root / "control-clone"
    git(env, root, "clone", "-q", src.as_uri(), str(control))
    assert hook_marker.exists() and smudge_marker.exists()
    assert (control / "data.dat").read_text() == "SMUDGED bytes\n"
    hook_marker.unlink()
    smudge_marker.unlink()

    before = snapshot(src)
    tree = root / "filtered-tree"
    completed, artifact = harness.review(
        "global-config", src,
        fake={"GIT_CONFIG_GLOBAL": str(config), "FAKE_CODEX_TREE_CAPTURE": str(tree)},
    )
    receipt = receipt_of(artifact)
    assert completed.returncode == 0, json.dumps(receipt)
    assert not hook_marker.exists()
    assert not smudge_marker.exists()
    assert (tree / "data.dat").read_text() == "raw bytes\n"
    assert (tree / "notes.txt").read_text() == "untracked note\n"
    assert snapshot(src) == before


def test_gitlink_filter_and_nested_repository_paths_are_unsupported(harness: Harness):
    env = harness.env
    src = clean_repo(env, harness.root / "special")
    (src / ".gitattributes").write_text("*.bin filter=lfs\n")
    (src / "blob.bin").write_text("pointer v1\n")
    git(env, src, "add", "-A")
    git(env, src, "commit", "-q", "-m", "attributes")
    (src / "blob.bin").write_text("pointer v2\n")
    head = git(env, src, "rev-parse", "HEAD").strip()
    git(env, src, "update-index", "--add", "--cacheinfo", f"160000,{head},vendored")
    (src / "vendored").mkdir()  # an uninitialized submodule leaves an empty directory
    nested = src / "nested"
    nested.mkdir()
    git(env, nested, "init", "-q")
    (nested / "inner.txt").write_text("inner\n")
    before = snapshot(src)
    completed, artifact = harness.review("special", src, "--overlay-exclude", "blob.bin")
    assert completed.returncode == 2
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_unsupported"
    problems = {item["path"]: item["problem"] for item in receipt["review_source"]["unsupported_paths"]}
    assert problems == {
        "blob.bin": "filter attribute 'lfs'",
        "nested/": "nested Git repository",
        "vendored": "submodule (gitlink) change",
    }
    for path in problems:
        assert path in receipt["reason"]
    assert not os.path.lexists(artifact / "checkout")
    assert snapshot(src) == before


def test_credential_like_untracked_files_are_refused(harness: Harness):
    src = clean_repo(harness.env, harness.root / "secrets")
    (src / ".env").write_text("API_TOKEN=do-not-send\n")
    (src / ".env.example").write_text("API_TOKEN=\n")
    (src / "notes.txt").write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n")
    before = snapshot(src)
    completed, artifact = harness.review("sensitive", src)
    assert completed.returncode == 2
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_sensitive"
    assert receipt["review_source"]["sensitive_paths"] == [
        {"path": ".env", "match": "credential-like name"},
        {"path": "notes.txt", "match": "private key header"},
    ]
    assert "do-not-send" not in completed.stdout + json.dumps(receipt)
    assert "abc" not in receipt["reason"]
    assert not os.path.lexists(artifact / "checkout")
    assert snapshot(src) == before

    tree = harness.root / "excluded-tree"
    completed, artifact = harness.review(
        "sensitive-excluded", src, "--overlay-exclude", ".env", "--overlay-exclude", "notes.txt",
        fake={"FAKE_CODEX_TREE_CAPTURE": str(tree)},
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert (tree / ".env.example").read_text() == "API_TOKEN=\n"
    assert not os.path.lexists(tree / ".env")
    assert not os.path.lexists(tree / "notes.txt")
    assert snapshot(src) == before


@pytest.mark.parametrize(
    "name,expected",
    [
        (".env", True), (".env.local", True), (".ENV.production", True),
        (".env.example", False), (".env.local.sample", False), (".env.template", False),
        ("server.pem", True), ("tls.key", True), ("id_rsa", True), ("id_ed25519.pub", True),
        ("id_ecdsa", True), ("id_dsa", True), (".npmrc", True), (".pypirc", True),
        (".netrc", True), ("credentials.json", True), ("README.md", False),
        ("environment.txt", False), ("keys.txt", False),
    ],
)
def test_credential_like_name_patterns(name: str, expected: bool):
    assert M.credential_like_name(name) is expected


def test_overlay_exclude_keeps_head_state_and_is_named_to_the_worker(harness: Harness):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    tree = harness.root / "tree"
    prompt = harness.root / "prompt.txt"
    completed, artifact = harness.review(
        "exclude", src, "--overlay-exclude", "modify.txt", "--overlay-exclude", "delete.txt",
        fake={"FAKE_CODEX_TREE_CAPTURE": str(tree), "FAKE_CODEX_PROMPT_CAPTURE": str(prompt)},
    )
    receipt = receipt_of(artifact)
    assert completed.returncode == 0, json.dumps(receipt)
    assert (tree / "modify.txt").read_text() == "before\n"
    assert (tree / "delete.txt").read_text() == "to be deleted\n"
    assert (tree / "new-file.txt").read_text() == "brand new\n"
    review = receipt["review_source"]
    assert review["excluded_paths"] == [
        {"path": "delete.txt", "status": "D"},
        {"path": "modify.txt", "status": "M"},
    ]
    overlaid = {item["path"] for item in review["overlaid_paths"]}
    assert not overlaid & {"modify.txt", "delete.txt"}
    received = prompt.read_text(encoding="utf-8")
    note = next(line for line in received.splitlines() if line.startswith("Adapter note:"))
    assert '["delete.txt","modify.txt"]' in note
    assert "HEAD state" in note
    assert received.index("Adapter note:") < received.index("<<<mission ")
    assert snapshot(src) == before

    completed, artifact = harness.review("exclude-unknown", src, "--overlay-exclude", "keep-nothing.txt")
    assert completed.returncode == 2
    assert receipt_of(artifact)["failure_kind"] == "review_source_invalid"
    assert "keep-nothing.txt" in receipt_of(artifact)["reason"]


@pytest.mark.parametrize("fail", [False, True])
def test_reviewer_write_is_a_scope_violation(harness: Harness, fail: bool):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    fake = {"FAKE_CODEX_WRITE": "1"}
    if fail:
        fake["FAKE_CODEX_FAIL"] = "1"
    completed, artifact = harness.review(f"write-{fail}", src, fake=fake)
    assert completed.returncode == 5
    receipt = receipt_of(artifact)
    assert receipt["change_manifest"]["scope_ok"] is False
    assert receipt["change_manifest"]["actual_changed_paths"] == ["review-notes.txt"]
    assert receipt["failure_kind"] == ("provider_failed" if fail else "scope_violation")
    assert json.loads(completed.stdout)["scope_ok"] is False
    assert not os.path.lexists(src / "review-notes.txt")
    assert snapshot(src) == before


def test_reviewer_git_metadata_change_is_a_scope_violation(harness: Harness):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    completed, artifact = harness.review("git-ref", src, fake={"FAKE_CODEX_GIT_REF": "1"})
    assert completed.returncode == 5
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "scope_violation"
    assert receipt["change_manifest"]["git_metadata_unchanged"] is False
    assert receipt["change_manifest"]["actual_changed_paths"] == []
    assert json.loads(completed.stdout)["scope_ok"] is False
    assert snapshot(src) == before


def test_review_source_rejects_invalid_combinations_before_any_work(harness: Harness):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    cases = {
        "profile": ["--task-profile", "review", "--target", "modify.txt"],
        "no-mission": [],
        "allowed-write": ["--mission-file", str(harness.mission()), "--allowed-write", "x.txt"],
    }
    for name, extra in cases.items():
        artifact = harness.root / f"invalid-{name}"
        completed = subprocess.run(
            harness.run_args(artifact, "--review-source", str(src), *extra),
            env=harness.env, capture_output=True, text=True, timeout=60,
        )
        assert completed.returncode == 2, name
        summary = json.loads(completed.stdout)
        assert summary["failure_kind"] == "review_source_invalid", name
        assert summary["receipt"] is None
        assert not artifact.exists(), name

    completed, artifact = harness.review("write-mode", src, sandbox="workspace-write")
    assert completed.returncode == 2
    assert json.loads(completed.stdout)["failure_kind"] == "review_source_invalid"
    assert "read-only" in json.loads(completed.stdout)["reason"]
    assert not artifact.exists()

    inside = {
        "artifact-in-tree": (src / "artifacts", None),
        "artifact-in-git-dir": (src / ".git" / "artifacts", None),
        "mission-in-tree": (harness.root / "artifacts-ok", src / "mission.md"),
    }
    (src / "mission.md").write_text(MISSION)
    before = snapshot(src)
    for name, (artifact, mission) in inside.items():
        extra = ["--mission-file", str(mission or harness.mission())]
        completed = subprocess.run(
            harness.run_args(artifact, "--review-source", str(src), *extra),
            env=harness.env, capture_output=True, text=True, timeout=60,
        )
        assert completed.returncode == 2, name
        summary = json.loads(completed.stdout)
        assert summary["failure_kind"] == "review_source_invalid", name
        assert "must lie outside the review source" in summary["reason"]
        assert not artifact.exists(), name
    assert snapshot(src) == before

    subdir = harness.root / "invalid-subdir"
    completed = subprocess.run(
        harness.run_args(subdir, "--review-source", str(src / "docs"), "--mission-file", str(harness.mission())),
        env=harness.env, capture_output=True, text=True, timeout=60,
    )
    assert json.loads(completed.stdout)["failure_kind"] == "review_source_invalid"
    assert "top level" in json.loads(completed.stdout)["reason"]

    clean = clean_repo(harness.env, harness.root / "clean-for-exclude")
    completed, artifact = harness.cwd_run("exclude-with-cwd", clean, "--overlay-exclude", "input.txt")
    assert completed.returncode == 2
    assert json.loads(completed.stdout)["failure_kind"] == "review_source_invalid"
    assert not artifact.exists()

    both = subprocess.run(
        harness.run_args(harness.root / "both", "--cwd", str(clean), "--review-source", str(src)),
        env=harness.env, capture_output=True, text=True, timeout=60,
    )
    assert both.returncode == 2
    assert "not allowed with argument" in both.stderr
    neither = subprocess.run(
        harness.run_args(harness.root / "neither", "--mission-file", str(harness.mission())),
        env=harness.env, capture_output=True, text=True, timeout=60,
    )
    assert neither.returncode == 2
    assert "one of the arguments --cwd --review-source is required" in neither.stderr


@pytest.mark.parametrize("sandbox", ["read-only", "workspace-write"])
def test_dirty_cwd_is_still_refused(harness: Harness, sandbox: str):
    work = clean_repo(harness.env, harness.root / f"dirty-{sandbox}")
    (work / "input.txt").write_text("dirty\n")
    extra = ["--mission-file", str(harness.mission())]
    if sandbox == "workspace-write":
        extra += ["--allowed-write", "result.txt"]
    completed, artifact = harness.cwd_run(f"dirty-{sandbox}", work, *extra, sandbox=sandbox)
    assert completed.returncode == 2, completed.stdout + completed.stderr
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "worktree_not_clean"
    assert receipt["baseline_changed_paths"] == ["input.txt"]


@pytest.mark.parametrize("mode", ["cwd", "review-source"])
def test_stale_last_message_is_refused_before_the_runner(harness: Harness, mode: str):
    prompt = harness.root / "prompt.txt"
    artifact = harness.root / f"run-stale-{mode}"
    stale = artifact / "run" / "last_message.txt"
    stale.parent.mkdir(parents=True)
    stale.write_text("an older review\n")
    fake = {"FAKE_CODEX_PROMPT_CAPTURE": str(prompt)}
    if mode == "cwd":
        work = clean_repo(harness.env, harness.root / "stale-work")
        completed, artifact = harness.cwd_run(
            f"stale-{mode}", work, "--mission-file", str(harness.mission()),
            "--print-last-message", fake=fake,
        )
    else:
        src = make_source(harness.env, harness.root)
        completed, artifact = harness.review(f"stale-{mode}", src, "--print-last-message", fake=fake)
        assert not os.path.lexists(artifact / "checkout")
    assert completed.returncode == 2
    summary = json.loads(completed.stdout)
    assert "last_message_text" not in summary
    if mode == "cwd":
        assert summary["failure_kind"] == "stale_result_file"
        assert receipt_of(artifact)["failure_kind"] == "stale_result_file"
    else:
        # A review-source run needs a new --artifact-dir, so a reused one is refused earlier.
        assert summary["failure_kind"] == "review_source_invalid"
        assert "already exists" in summary["reason"]
        assert sorted(path.name for path in artifact.rglob("*")) == ["last_message.txt", "run"]
    assert stale.read_text() == "an older review\n"
    assert not prompt.exists()


def test_print_last_message_only_for_successful_runs(harness: Harness):
    work = clean_repo(harness.env, harness.root / "work")
    mission = ["--mission-file", str(harness.mission())]

    completed, artifact = harness.cwd_run("plain", work, *mission)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    summary = json.loads(completed.stdout)
    assert "last_message_text" not in summary and "last_message_truncated" not in summary
    assert summary["last_message"] == str(artifact / "run" / "last_message.txt")

    long_text = {"FAKE_CODEX_MESSAGE": "é" * 3 + "レビュー", "FAKE_CODEX_MESSAGE_REPEAT": "3000"}
    completed, artifact = harness.cwd_run("long", work, *mission, "--print-last-message", fake=long_text)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    summary = json.loads(completed.stdout)
    assert summary["last_message_truncated"] is True
    body = summary["last_message_text"]
    assert len(body.encode("utf-8")) <= 16 * 1024
    assert body.startswith("éééレビュー")
    assert body.endswith("[...truncated...]\n")
    assert "�" not in body
    assert summary["last_message"] == str(artifact / "run" / "last_message.txt")
    assert len((artifact / "run" / "last_message.txt").read_bytes()) > 16 * 1024

    completed, artifact = harness.cwd_run(
        "failed", work, *mission, "--print-last-message", fake={"FAKE_CODEX_FAIL": "1"}
    )
    assert completed.returncode == 5
    assert "last_message_text" not in json.loads(completed.stdout)

    completed, artifact = harness.cwd_run(
        "full", work, *mission, "--print-last-message", "--print-full-receipt"
    )
    full = json.loads(completed.stdout)
    assert full["last_message_text"] == "Review: no findings."
    assert full["last_message_truncated"] is False
    stored = receipt_of(artifact)
    assert {key: value for key, value in full.items() if not key.startswith("last_message_")} == stored
    assert "last_message_text" not in stored

    completed, artifact = harness.cwd_run("full-plain", work, *mission, "--print-full-receipt")
    assert json.loads(completed.stdout) == receipt_of(artifact)

    preflight_artifact = harness.root / "preflight-with-flag"
    completed = subprocess.run(
        harness.argv("preflight", "--artifact-dir", str(preflight_artifact), "--print-last-message"),
        env=harness.env, capture_output=True, text=True, timeout=60,
    )
    assert completed.returncode == 0, completed.stderr
    summary = json.loads(completed.stdout)
    assert summary["ok"] is True
    assert "last_message_text" not in summary


def assert_absent_everywhere(needles: list[str], completed, *roots: Path) -> None:
    for needle in needles:
        assert needle not in completed.stdout + completed.stderr
        for root in roots:
            for dirpath, _dirs, files in os.walk(root):
                for name in files:
                    path = Path(dirpath) / name
                    if not path.is_symlink():
                        assert needle.encode() not in path.read_bytes(), (needle, path)


def test_index_removed_file_on_disk_is_deleted_not_copied(harness: Harness):
    env = harness.env
    src = clean_repo(env, harness.root / "rm-cached")
    (src / ".env").write_text("API_TOKEN=committed-secret-value\n")
    git(env, src, "add", ".env")
    git(env, src, "commit", "-q", "-m", "tracked env")
    git(env, src, "rm", "-q", "--cached", ".env")
    (src / ".gitignore").write_text(".env\n")
    (src / ".env").write_text("API_TOKEN=disk-only-secret-value\n")
    before = snapshot(src)
    tree = harness.root / "rm-cached-tree"
    completed, artifact = harness.review(
        "rm-cached", src, "--print-last-message", fake={"FAKE_CODEX_TREE_CAPTURE": str(tree)}
    )
    receipt = receipt_of(artifact)
    assert completed.returncode == 0, json.dumps(receipt)
    overlaid = {item["path"]: item["status"] for item in receipt["review_source"]["overlaid_paths"]}
    assert overlaid == {".env": "D", ".gitignore": "untracked"}
    assert not os.path.lexists(tree / ".env")
    assert (tree / ".gitignore").read_text() == ".env\n"
    assert_absent_everywhere(
        ["committed-secret-value", "disk-only-secret-value"], completed, artifact, tree
    )
    assert snapshot(src) == before

    # Not ignored, the same file is an untracked addition again and meets the sensitive scan.
    (src / ".gitignore").unlink()
    completed, artifact = harness.review("rm-cached-visible", src)
    assert completed.returncode == 2
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_sensitive"
    assert receipt["review_source"]["sensitive_paths"] == [
        {"path": ".env", "match": "credential-like name"}
    ]
    assert_absent_everywhere(["disk-only-secret-value"], completed, artifact)


@pytest.mark.parametrize("ignored", [False, True])
def test_changed_path_below_a_symlinked_directory_is_refused(harness: Harness, ignored: bool):
    env = harness.env
    src = clean_repo(env, harness.root / f"linked-dir-{ignored}")
    (src / "conf").mkdir()
    (src / "conf" / "app.ini").write_text("tracked setting\n")
    git(env, src, "add", "conf")
    git(env, src, "commit", "-q", "-m", "conf")
    outside = harness.root / f"outside-conf-{ignored}"
    outside.mkdir()
    (outside / "app.ini").write_text("OUTSIDE-ONLY-CONTENT\n")
    shutil.rmtree(src / "conf")
    os.symlink(str(outside), src / "conf")
    if ignored:
        (src / ".gitignore").write_text("conf\n")
    before = snapshot(src)
    completed, artifact = harness.review(f"linked-dir-{ignored}", src)
    assert completed.returncode == 2, completed.stdout + completed.stderr
    receipt = receipt_of(artifact)
    assert receipt["failure_kind"] == "review_source_unsupported"
    problems = {item["path"]: item["problem"] for item in receipt["review_source"]["unsupported_paths"]}
    assert problems["conf/app.ini"] == "parent directory conf is a symlink"
    if not ignored:
        assert problems["conf"] == "symlink target resolves outside the working tree"
    assert "conf/app.ini" in receipt["reason"]
    assert not os.path.lexists(artifact / "checkout")
    assert_absent_everywhere(["OUTSIDE-ONLY-CONTENT"], completed, artifact)
    assert snapshot(src) == before


def test_source_reads_never_follow_a_symlinked_parent(tmp_path: Path):
    root = tmp_path / "root"
    (root / "real").mkdir(parents=True)
    (root / "real" / "ok.txt").write_text("inside\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "f.txt").write_text("-----BEGIN RSA PRIVATE KEY-----\n")
    os.symlink(str(outside), root / "link")
    assert M.symlinked_parent(root, "link/f.txt") == "link"
    assert M.symlinked_parent(root, "real/ok.txt") is None
    assert M.path_state(root, "link/f.txt") == ("parent-symlink", False, None)
    assert M.path_state(root, "real/ok.txt") == (
        "file", False, hashlib.sha256(b"inside\n").hexdigest()
    )
    assert M.has_private_key_header(root, "link/f.txt") is False
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    with pytest.raises(M.OverlayError):
        M._copy_into_checkout(root, checkout, "link/f.txt")
    assert list(checkout.iterdir()) == []


def test_review_source_needs_a_new_artifact_dir_and_outside_codex_home(harness: Harness):
    src = make_source(harness.env, harness.root)
    before = snapshot(src)
    mission = ["--mission-file", str(harness.mission())]

    def refused(artifact: Path, env_extra: dict[str, str] | None = None) -> dict:
        completed = subprocess.run(
            harness.run_args(artifact, "--review-source", str(src), *mission),
            env={**harness.env, **(env_extra or {})}, capture_output=True, text=True, timeout=60,
        )
        assert completed.returncode == 2, completed.stdout + completed.stderr
        summary = json.loads(completed.stdout)
        assert summary["failure_kind"] == "review_source_invalid"
        assert summary["receipt"] is None
        return summary

    existing = harness.root / "existing-artifacts"
    existing.mkdir()
    (existing / "keep.txt").write_text("mine\n")
    existing_before = snapshot(existing)
    assert "already exists" in refused(existing)["reason"]
    assert snapshot(existing) == existing_before

    planted_target = harness.root / "planted-target"
    planted_target.mkdir()
    os.symlink(str(planted_target), harness.root / "planted")
    assert "already exists" in refused(harness.root / "planted")["reason"]
    assert list(planted_target.iterdir()) == []
    os.symlink(str(harness.root / "nowhere"), harness.root / "dangling")
    assert "already exists" in refused(harness.root / "dangling")["reason"]
    assert not os.path.lexists(harness.root / "nowhere")
    assert "parent" in refused(harness.root / "missing-parent" / "artifacts")["reason"]

    for home in (src / ".codex-home", src / ".git" / "codex-home"):
        artifact = harness.root / f"home-{home.parent.name}"
        assert "CODEX_HOME" in refused(artifact, {"CODEX_HOME": str(home)})["reason"]
        assert not artifact.exists()
    assert snapshot(src) == before

    for name in ("sequential-1", "sequential-2"):
        completed, artifact = harness.review(name, src)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert receipt_of(artifact)["ok"] is True
    assert snapshot(src) == before
