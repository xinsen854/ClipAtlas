"""Rotate only SQLite snapshots marked complete after a successful operation."""

import logging
import re
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

Kind = Literal["cache-move", "reset"]
KEEP = 3
logger = logging.getLogger(__name__)


class BackupInfo(BaseModel):
    directory: str
    count: int
    size_bytes: int
    removable_bytes: int
    protected_count: int
    protected_bytes: int = 0
    warning: str | None = None


def snapshot(db: Path, kind: Kind, token: str) -> Path:
    path = db.with_name(f"{db.name}.bak-{kind}-{token}")
    path.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(path)) as dst:
            src.backup(dst)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


def _scan(db: Path) -> tuple[dict[str, list[tuple[int, Path, int]]],
                              list[tuple[str, Path, int]]]:
    pattern = re.compile(re.escape(db.name) + r"\.bak-(cache-move|reset)-[0-9a-f]{32}(\.complete)?")
    groups: dict[str, list[tuple[int, Path, int]]] = {"cache-move": [], "reset": []}
    protected: list[tuple[str, Path, int]] = []
    if db.parent.exists():
        for path in db.parent.iterdir():
            match = pattern.fullmatch(path.name)
            if not match:
                continue
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                continue
            if not match[2]:
                # Legacy and interrupted operations cannot reliably be distinguished.
                # They stay out of rotation/manual prune unless the user
                # explicitly asks to clear protected backups too.
                protected.append((match[1], path, info.st_size))
                continue
            groups[match[1]].append((info.st_mtime_ns, path, info.st_size))
    for group in groups.values():
        group.sort(reverse=True)
    return groups, protected


def backup_info(db: Path) -> BackupInfo:
    try:
        groups, protected = _scan(db)
    except OSError as exc:
        return BackupInfo(directory=str(db.parent), count=0, size_bytes=0, removable_bytes=0,
                          protected_count=0, warning=f"无法统计数据库备份：{exc}")
    return BackupInfo(
        directory=str(db.parent), protected_count=len(protected),
        protected_bytes=sum(size for _, _, size in protected),
        count=sum(len(group) for group in groups.values()),
        size_bytes=sum(size for group in groups.values() for _, _, size in group),
        removable_bytes=sum(size for group in groups.values() for _, _, size in group[1:]),
    )


def prune(db: Path, *, current: Path | None = None, kind: Kind | None = None,
          include_protected: bool = False) -> str | None:
    """Manual cleanup keeps one per kind; rotation keeps the new snapshot plus two.

    Protected (unfinished/legacy) snapshots are only removed when the user
    explicitly opts in via ``include_protected`` -- that is the cleanup entry
    for backups left behind by a crash, which rotation must never touch.
    """
    try:
        groups, protected = _scan(db)
    except OSError as exc:
        logger.warning("Backup cleanup incomplete: %s", exc)
        return f"部分旧数据库备份未清理：{exc}"
    targets: list[Path] = []
    for name, group in groups.items():
        if kind is not None and name != kind:
            continue
        keep = KEEP - 1 if current is not None else 1
        older = [path for _, path, _ in group if path != current]
        targets.extend(older[keep:])
    if include_protected:
        targets.extend(path for name, path, _ in protected
                       if kind is None or name == kind)
    errors = []
    for path in targets:
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            errors.append(f"{path.name}: {exc}")
    if errors:
        logger.warning("Backup cleanup incomplete: %s", "; ".join(errors))
        return "部分旧数据库备份未清理：" + "；".join(errors)
    return None


def discard_snapshot(path: Path) -> str | None:
    """Delete a snapshot whose operation failed and was rolled back cleanly.

    A handled failure must not leave a protected whole-database copy behind;
    only a crash (where this never runs) leaves one for explicit cleanup.
    Returns a warning string instead of raising so rollback never masks the
    original error.
    """
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Failed-operation backup retained at %s: %s", path, exc)
        return f"失败操作的数据库备份未能删除，保留在 {path}：{exc}"
    return None


def finish_snapshot(db: Path, path: Path, kind: Kind) -> tuple[Path, str | None]:
    try:
        completed = path.rename(path.with_name(path.name + ".complete"))
    except OSError as exc:
        logger.warning("Backup retained outside rotation: %s", exc)
        return path, f"已保留数据库备份，未执行自动清理：{exc}"
    return completed, prune(db, current=completed, kind=kind)
