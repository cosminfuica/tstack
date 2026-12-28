"""Exercise the public installer in a temporary home, never the developer's."""

from __future__ import annotations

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
    for name, response in {
        "bun": 'test ! -f "$HOME/broken"',
        "codex": 'echo "~/.agents/autonomy.md"',
        "claude": 'echo "$HOME/.agents/autonomy.md"',
        "omo": f"read -r request\nprintf '%s\\n' '{notice}'",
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
