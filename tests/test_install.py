"""Exercise the public installer in a temporary home, never the developer's."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CURRENT = Path(".local/share/tstack/current")
STOP = Path("skills/full-stop/SKILL.md")
SEND = Path("skills/full-send/SKILL.md")
AUDIT = Path("skills/workflow-audit")
PROMPT = Path("prompts/workflow-audit.md")


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def run(action: str, root: Path = ROOT, *, fails: bool = False) -> str:
    result = subprocess.run(
        [sys.executable, "-I", str(root / "scripts/tstack.py"), action],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == int(fails), result.stderr
    return result.stderr if fails else result.stdout


def test_install_and_repair_do_not_depend_on_the_checkout(home: Path) -> None:
    _ = run("install")
    release = (home / CURRENT).resolve()
    for folder in (".claude", ".agents"):
        for skill in (STOP, SEND):
            assert (home / folder / skill).read_bytes() == (ROOT / skill).read_bytes()
        assert os.access(home / folder / "skills/babysit-pr/scripts/pr-wait", os.X_OK)
    policy = home / ".agents/autonomy.md"
    assert policy.read_bytes() == (ROOT / "autonomy.md").read_bytes()
    original = policy.stat().st_ino
    _ = run("install")
    assert policy.stat().st_ino == original
    (home / ".claude" / SEND).unlink()
    policy.unlink()
    _ = run("check", fails=True)
    _ = run("repair", release)
    _ = run("check")


def test_audit_is_global_to_omo_and_repair_preserves_edits(home: Path) -> None:
    _ = run("install")
    omo = home / ".omo/agent"
    for name in (PROMPT, AUDIT / "SKILL.md", AUDIT / "history.mjs", AUDIT / "history.test.mjs"):
        assert (omo / name).read_bytes() == (ROOT / name).read_bytes()
    assert not (home / ".agents" / AUDIT).exists()
    assert not (home / ".claude" / AUDIT).exists()
    (omo / PROMPT).unlink()
    _ = run("check", fails=True)
    _ = run("repair", home / CURRENT)
    assert (omo / PROMPT).read_bytes() == (ROOT / PROMPT).read_bytes()
    _ = (omo / PROMPT).write_text("local customization")
    _ = run("repair", fails=True)
    assert (omo / PROMPT).read_text() == "local customization"


def test_upgrade_legacy_snapshot_without_claiming_unmanaged_files(home: Path) -> None:
    # The original installer hashes this ordered layout, before OmO files existed.
    legacy = home / "legacy"
    digest = hashlib.sha256()
    for name in (
        "autonomy.md",
        "skills/full-stop/SKILL.md",
        "skills/full-stop/agents/openai.yaml",
        "skills/full-send/SKILL.md",
        "skills/full-send/agents/openai.yaml",
        "skills/babysit-pr/SKILL.md",
        "skills/babysit-pr/scripts/pr-wait",
        "skills/leaving-pr-comments/SKILL.md",
        "skills/leaving-pr-comments/agents/openai.yaml",
        "scripts/tstack.py",
        "scripts/check-hosts",
    ):
        dest = legacy / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = (ROOT / name).read_bytes()
        _ = dest.write_bytes(data)
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    old = home / CURRENT.parent / "versions" / digest.hexdigest()
    old.parent.mkdir(parents=True)
    _ = legacy.rename(old)
    (home / CURRENT).symlink_to(old)
    prompt = home / ".omo/agent" / PROMPT
    prompt.parent.mkdir(parents=True)
    _ = prompt.write_text("custom")
    assert str(prompt) in run("install", fails=True)
    assert prompt.read_text() == "custom"
    prompt.unlink()
    _ = run("install")
    _ = run("check")
    assert prompt.read_bytes() == (ROOT / PROMPT).read_bytes()
    _ = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts/tstack.py"), "rollback", str(old)],
        check=True,
        timeout=10,
    )
    assert (home / CURRENT).resolve() == old
    assert prompt.is_file()
    _ = run("install")
    (home / CURRENT / PROMPT).unlink()
    _ = run("repair", fails=True)


def test_update_preserves_local_edits_before_changing_any_target(home: Path) -> None:
    _ = run("install")
    release = (home / CURRENT).resolve()
    edited = home / ".claude" / SEND
    _ = edited.write_text("owner edits")
    other = home / ".agents" / STOP
    other.unlink()
    for action in ("install", "repair"):
        assert str(edited) in run(action, fails=True)
        assert not other.exists()
        assert edited.read_text() == "owner edits"
        assert (home / CURRENT).resolve() == release


def test_repair_rejects_tampered_snapshot(home: Path) -> None:
    _ = run("install")
    _ = (home / CURRENT / SEND).write_text("unexpected content")
    target = home / ".agents" / SEND
    target.unlink()
    _ = run("repair", fails=True)
    assert not target.exists()


def test_refuse_a_symlink_in_install_destination(home: Path) -> None:
    elsewhere = home / "other"
    elsewhere.mkdir()
    (home / ".claude").symlink_to(elsewhere)
    _ = run("install", fails=True)
    assert not (home / ".agents/autonomy.md").exists()
    assert not list(elsewhere.iterdir())


def test_upstream_replacement_cannot_drop_the_policy_reference(home: Path) -> None:
    _ = run("install")
    release = (home / CURRENT).resolve()
    candidate = shutil.copytree(release, home / "candidate")
    _ = (candidate / STOP).write_text("unmodified upstream skill")
    _ = run("install", candidate, fails=True)
    _ = run("check")
    assert (home / CURRENT).resolve() == release


def test_explicit_update_and_rollback_preserve_both_versions(home: Path) -> None:
    _ = run("install")
    old = (home / CURRENT).resolve()
    candidate = shutil.copytree(old, home / "candidate")
    policy = home / ".agents/autonomy.md"
    initial = policy.read_bytes()
    _ = (candidate / "autonomy.md").write_bytes(initial + b"\nNew rules.\n")
    _ = run("check", candidate, fails=True)
    assert policy.read_bytes() == initial
    _ = run("install", candidate)
    new = (home / CURRENT).resolve()
    assert new != old
    assert policy.read_bytes() == (candidate / "autonomy.md").read_bytes()
    _ = run("install", old)
    assert policy.read_bytes() == initial
    assert (new / "autonomy.md").read_bytes() == initial + b"\nNew rules.\n"


def test_host_changes_and_failed_forced_checks_invalidate_cache(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = run("install")
    (home / ".agents/verification/autonomy").mkdir(parents=True)
    tools = home / "bin"
    tools.mkdir()
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")
    report = dict.fromkeys(("active", "controls", "policy", "journal"), True)
    notice = json.dumps({"method": "notify", "message": json.dumps(report)})
    commands = [
        {"name": "workflow-audit", "source": "prompt", "syntax": "slash"},
        {"name": "skill:workflow-audit", "source": "skill", "syntax": "dollar"},
    ]
    response_ok = json.dumps({"id": "check", "success": True, "data": {"commands": commands}})
    for name, response in {
        "bun": 'test ! -f "$HOME/broken"',
        "codex": 'echo "~/.agents/autonomy.md"',
        "claude": 'echo "$HOME/.agents/autonomy.md"',
        "omo": f"read -r request\nprintf '%s\\n' '{notice}' '{response_ok}'",
        "t3": "exit 0",
    }.items():
        binary = tools / name
        _ = binary.write_text(f"#!/bin/bash\n{response}\n")
        binary.chmod(0o755)

    def check(*args: str) -> int:
        return subprocess.run(
            ["bash", str(home / CURRENT / "scripts/check-hosts"), *args],
            timeout=10,
            check=False,
        ).returncode

    assert check() == 0
    (home / "broken").touch()
    assert check() == 0
    assert check("--force") != 0
    assert check() != 0
    (home / "broken").unlink()
    assert check() == 0
    (home / "broken").touch()
    _ = (tools / "t3").write_text("#!/bin/bash\n# new client\nexit 0\n")
    assert check() != 0
    (home / "broken").unlink()
    _ = (tools / "omo").write_text(f"#!/bin/bash\nread -r request\nprintf '%s\\n' '{notice}'\n")
    assert check() != 0
