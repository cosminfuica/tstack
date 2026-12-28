"""Install reviewed tstack releases. No fetch, dependency installation or agent calls."""

from __future__ import annotations

import fcntl
import hashlib
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home().resolve()
STATE = HOME / ".local/share/tstack"
CURRENT = STATE / "current"
FILES = (
    "autonomy.md",
    "skills/full-stop/SKILL.md",
    "skills/full-stop/agents/openai.yaml",
    "skills/full-send/SKILL.md",
    "skills/full-send/agents/openai.yaml",
    "skills/babysit-pr/SKILL.md",
    "skills/babysit-pr/scripts/pr-wait",
    "skills/leaving-pr-comments/SKILL.md",
    "skills/leaving-pr-comments/agents/openai.yaml",
)
OMO_FILES = (
    "prompts/workflow-audit.md",
    "skills/workflow-audit/SKILL.md",
    "skills/workflow-audit/history.mjs",
    "skills/workflow-audit/history.test.mjs",
)
LEGACY_RELEASE = (*FILES, "scripts/tstack.py", "scripts/check-hosts")
RELEASE = (*LEGACY_RELEASE, *OMO_FILES)


class Conflict(Exception):
    """The operation cannot safely continue."""


def release_id(source: Path, files: tuple[str, ...] = RELEASE) -> str:
    digest = hashlib.sha256()
    for name in files:
        path = source / name
        if path.resolve() != path or not path.is_file():
            raise Conflict(f"Expected a regular release file: {path}")
        data = path.read_bytes()
        if not data:
            raise Conflict(f"Empty release file: {path}")
        if (
            name.startswith("skills/full-")
            and name.endswith("SKILL.md")
            and b"~/.agents/autonomy.md" not in data
        ):
            raise Conflict(f"Missing shared policy reference in {path}")
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def verified_snapshot(path: Path) -> Path:
    release = path.resolve(strict=True)
    if release.parent != STATE / "versions":
        raise Conflict(f"Unexpected snapshot location: {release}")
    # Old snapshots hashed the delivery files only. A partial new install is not legacy.
    legacy = not any(os.path.lexists(release / name) for name in OMO_FILES)
    if release.name != release_id(release, LEGACY_RELEASE if legacy else RELEASE):
        raise Conflict(f"Invalid installed snapshot: {release}")
    return release


def installed() -> Path | None:
    if not CURRENT.is_symlink():
        if CURRENT.exists():
            raise Conflict(f"Unexpected file at {CURRENT}")
        return None
    return verified_snapshot(CURRENT)


def snapshot() -> Path:
    version = release_id(ROOT)
    releases = STATE / "versions"
    releases.mkdir(exist_ok=True)
    dest = releases / version
    if not dest.exists():
        with TemporaryDirectory(dir=releases) as work:
            stage = Path(work) / "snapshot"
            for name in RELEASE:
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                _ = path.write_bytes((ROOT / name).read_bytes())
            if release_id(stage) != version:
                raise Conflict("Source changed during installation")
            _ = stage.rename(dest)
    if dest.is_symlink() or release_id(dest) != version:
        raise Conflict(f"Corrupt snapshot: {dest}")
    return dest


def targets(source: Path) -> list[tuple[str, Path]]:
    managed = [
        (name, HOME / folder / name)
        for name in FILES
        for folder in ((".agents",) if name == "autonomy.md" else (".agents", ".claude"))
    ]
    if (source / OMO_FILES[0]).exists():
        managed.extend((name, HOME / ".omo/agent" / name) for name in OMO_FILES)
    return managed


def existing(path: Path) -> bytes | None:
    if path.resolve() != path:
        raise Conflict(f"Refusing a linked path: {path}")
    if not path.exists():
        return None
    if not path.is_file():
        raise Conflict(f"Not a regular file: {path}")
    return path.read_bytes()


def publish(path: Path, data: bytes, previous: bytes | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as work:
        staged = Path(work) / "new"
        _ = staged.write_bytes(data)
        staged.chmod(0o755 if path.name == "pr-wait" else 0o644)
        if existing(path) != previous:
            raise Conflict(f"Changed during install: {path}")
        if previous is None:
            os.link(staged, path)
        else:
            _ = staged.replace(path)


def run(action: str, rollback: Path | None = None) -> None:
    prior = installed()
    if action != "install" and prior is None:
        raise Conflict("No installed snapshot. Review the checkout and install first.")
    if rollback is not None:
        source = verified_snapshot(rollback)
    elif action == "install":
        source = snapshot()
    else:
        source = CURRENT.resolve(strict=True)
        if action == "check" and release_id(ROOT) != source.name:
            raise Conflict("Checkout differs from installed release; review before installing.")

    pending: list[tuple[Path, bytes, bytes | None]] = []
    conflicts: list[str] = []
    for name, path in targets(source):
        data = (source / name).read_bytes()
        old = existing(path)
        if old == data:
            if path.name == "pr-wait" and not os.access(path, os.X_OK):
                conflicts.append(f"Not executable: {path}")
            continue
        if old is not None and (not prior or old != existing(prior / name)):
            conflicts.append(f"Preserved local change: {path}")
        elif action == "check":
            conflicts.append(f"Missing: {path}")
        else:
            pending.append((path, data, old))
    if conflicts:
        raise Conflict("\n".join(conflicts))

    written: list[tuple[Path, bytes, bytes | None]] = []
    try:
        for path, data, old in pending:
            publish(path, data, old)
            written.append((path, data, old))
        if action in ("install", "rollback") and prior != source:
            with TemporaryDirectory(dir=STATE) as work:
                link = Path(work) / "current"
                link.symlink_to(source)
                _ = link.replace(CURRENT)
    except (OSError, Conflict, RuntimeError):
        for path, data, old in reversed(written):
            if existing(path) == data:
                if old is None:
                    path.unlink()
                else:
                    publish(path, old, data)
        raise
    if prior and prior != source:
        print(f"Previous release: {prior}")
    print(f"{action}: {source.name[:12]}, {len(pending)} files written")


def main() -> int:
    args = sys.argv[1:]
    rollback = Path(args[1]) if len(args) == 2 and args[0] == "rollback" else None
    if rollback is None and (len(args) != 1 or args[0] not in ("install", "check", "repair")):
        print("usage: python3 scripts/tstack.py install|check|repair|rollback PATH", file=sys.stderr)
        return 2
    try:
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        if STATE.resolve() != STATE or (STATE / "versions").is_symlink():
            raise Conflict(f"Refusing linked snapshot directory: {STATE}")
        with (STATE / "install.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(args[0], rollback)
    except (OSError, Conflict, RuntimeError) as error:
        print(f"tstack: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
