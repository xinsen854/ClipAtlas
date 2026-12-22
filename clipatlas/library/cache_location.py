"""Move existing cache and frame references together, without rebuilding indexes."""

import logging
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname
from uuid import uuid4

from pydantic import BaseModel

from clipatlas.library.backups import discard_snapshot, finish_snapshot, snapshot
from clipatlas.managed_files import remove_tree, validate_tree
from clipatlas.settings.models import SettingsPatch
from clipatlas.settings.store import SettingsStore

logger = logging.getLogger(__name__)


class CacheMoveResult(BaseModel):
    previous_path: str
    path: str
    files_moved: int
    backup_path: str | None = None
    restart_required: bool
    warning: str | None = None


def move_library_cache(db_path: Path, old_root: Path, destination: Path,
                       settings: SettingsStore) -> CacheMoveResult:
    old_root = old_root.absolute()
    destination = destination.expanduser().absolute()
    if destination == old_root:
        return CacheMoveResult(previous_path=str(old_root), path=str(old_root),
                               files_moved=0, restart_required=False)
    if settings.public_snapshot().library_cache_root.source == 'environment':
        raise ValueError('缓存位置由环境变量管理，请先移除该环境变量再通过页面迁移')
    validate_tree(old_root, old_root)
    validate_tree(destination, destination)
    if (old_root.is_relative_to(destination) or destination.is_relative_to(old_root)
            or db_path.resolve().is_relative_to(destination)):
        raise ValueError('新旧缓存目录不能互相包含，也不能包含数据库')
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('请选择一个空目录，避免覆盖其他文件')
    legacy = old_root / 'examples-v1'
    preserve_samples = (legacy / 'project.json').is_file()
    with closing(sqlite3.connect(db_path)) as c:
        if c.execute("SELECT 1 FROM library_items WHERE status IN ('PROBING','SCENE_DETECTION','FRAME_EXTRACTION') LIMIT 1").fetchone():
            raise ValueError('素材正在处理，请完成后再迁移缓存')
        sources = [Path(row[0]).resolve() for row in c.execute('SELECT source_path FROM library_items')]
        for (uri,) in c.execute('SELECT source_uri FROM catalog_videos'):
            parsed = urlparse(uri)
            if parsed.scheme == 'file':
                sources.append(Path(url2pathname(parsed.path)).resolve())
        if any(source.is_relative_to(destination) or
               (source.is_relative_to(old_root) and not (preserve_samples and source.is_relative_to(legacy)))
               for source in sources):
            raise ValueError('缓存目录包含原始素材，拒绝迁移或删除原文件')
    token = uuid4().hex
    stage = destination.parent/f'.clipatlas-cache-move-{token}'
    validate_tree(destination.parent, stage)
    destination.parent.mkdir(parents=True, exist_ok=True)
    backup = snapshot(db_path, "cache-move", token)
    moved = saved_setting = writing_setting = committing = False
    destination_existed = destination.exists()
    files = 0
    c = None
    try:
        old_setting = settings.read_persisted().library_cache_root
        c = sqlite3.connect(db_path, timeout=10)
        if old_root.exists():
            def skip_samples(folder, names):
                return {'examples-v1'} if preserve_samples and Path(folder) == old_root else set()
            shutil.copytree(old_root, stage, ignore=skip_samples)
            for source in old_root.rglob('*'):
                if preserve_samples and source.is_relative_to(legacy):
                    continue
                if source.is_file():
                    copied = stage/source.relative_to(old_root)
                    if not copied.is_file() or copied.stat().st_size != source.stat().st_size:
                        raise OSError('缓存复制校验失败')
                    files += 1
        else:
            stage.mkdir()
        validate_tree(destination.parent, stage)
        if destination.exists():
            destination.rmdir()  # only an empty user-selected destination can be replaced
        stage.rename(destination)
        moved = True
        c.execute('BEGIN IMMEDIATE')
        rows = c.execute('SELECT rowid,uri FROM catalog_segment_frames').fetchall()
        for rowid, uri in rows:
            parsed = urlparse(uri)
            if parsed.scheme != 'file' or parsed.netloc not in ('', 'localhost'):
                continue
            path = Path(url2pathname(parsed.path)).resolve()
            if path.is_relative_to(old_root):
                replacement = (destination/path.relative_to(old_root)).as_uri()
                c.execute('UPDATE catalog_segment_frames SET uri=? WHERE rowid=?', (replacement,rowid))
        if c.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('缓存迁移后的外键检查失败')
        writing_setting = True
        settings.update(SettingsPatch(library_cache_root=str(destination)))
        saved_setting = True
        committing = True
        c.commit()
    except BaseException as original:
        # Every rollback step runs independently: one failing step must not
        # skip the rest or mask the original error, otherwise settings, DB
        # frame URIs and the directories end up pointing at each other.
        errors: list[str] = []

        def step(label, action):
            try:
                action()
            except BaseException as exc:  # keep rolling back the other steps
                errors.append(f"{label}失败：{exc}")
                logger.error("Cache move rollback step %s failed: %s", label, exc)

        if c is not None:
            step("回滚数据库事务", c.rollback)
            step("关闭数据库连接", c.close)
            c = None
        uncertain = committing
        if writing_setting and not saved_setting:
            try:
                uncertain = settings.read_persisted().library_cache_root != old_setting
            except Exception:
                uncertain = True
        if saved_setting or uncertain:
            step("恢复缓存目录设置",
                 lambda: settings.update(SettingsPatch(library_cache_root=old_setting)))
        if uncertain:
            errors.append("写入结果不确定，已保留新旧缓存，请核对设置和数据库后再清理")
        if moved and not errors:
            step("移除新缓存目录", lambda: remove_tree(destination.parent, destination))
        else:
            step("移除暂存目录",
                 lambda: stage.exists() and remove_tree(destination.parent, stage))
        if destination_existed:
            step("恢复空目标目录",
                 lambda: destination.exists()
                 or destination.mkdir(parents=True, exist_ok=True))
        if errors:
            # Rollback is incomplete, so keep the snapshot for manual
            # recovery; it stays protected and can be cleared explicitly
            # from the settings page once the state is reconciled.
            original.add_note(
                "缓存迁移回滚未完全成功（" + "；".join(errors)
                + f"）；数据库备份保留在 {backup} 以便手动恢复")
        else:
            # Handled failure, clean rollback: the snapshot must not linger
            # as a protected whole-database copy nobody can clean up.
            warning = discard_snapshot(backup)
            if warning:
                original.add_note(warning)
        raise
    finally:
        if c is not None:
            c.close()
    warning = None
    try:
        if preserve_samples:
            # Never remove the original sample folder or rewrite saved timeline URIs.
            for child in old_root.iterdir():
                if child == legacy:
                    continue
                if child.is_dir():
                    remove_tree(old_root, child)
                else:
                    child.unlink()
        else:
            remove_tree(old_root, old_root)
    except (OSError, ValueError):
        warning = f'迁移成功，但旧目录部分文件被占用，请重启后检查：{old_root}'
    backup, cleanup = finish_snapshot(db_path, backup, "cache-move")
    warning = "；".join(filter(None, (warning, cleanup))) or None
    return CacheMoveResult(previous_path=str(old_root), path=str(destination),
                           files_moved=files, backup_path=str(backup),
                           restart_required=True, warning=warning)
