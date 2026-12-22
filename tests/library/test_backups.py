import os
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from clipatlas.api.maintenance import install_maintenance_gate
from clipatlas.api.routes.library import router
from clipatlas.library.backups import backup_info, finish_snapshot, snapshot


def make(db, kind, n):
    path = snapshot(db, kind, uuid4().hex)
    os.utime(path, (n, n))
    result, warning = finish_snapshot(db, path, kind)
    assert warning is None
    return result


def test_rotation_isolated_and_manual_cleanup_guarded(tmp_path):
    db = tmp_path / "my.library.db"
    with closing(sqlite3.connect(db)) as src:
        src.execute("CREATE TABLE example(id)")
    old = snapshot(db, "reset", uuid4().hex)
    unrelated = [
        db, old, tmp_path / (db.name + ".bak-reset-not-a-uuid.complete"),
        tmp_path / ("other.bak-reset-" + uuid4().hex + ".complete"),
        tmp_path / (db.name + ".bak-reset-" + uuid4().hex + ".complete.notes"),
    ]
    for path in unrelated[2:]:
        path.write_bytes(b"notes")
    link = tmp_path / (db.name + ".bak-reset-" + uuid4().hex + ".complete")
    try:
        link.symlink_to(unrelated[-1])
    except OSError:
        link = None
    moves = [make(db, "cache-move", t) for t in range(10, 15)]
    resets = [make(db, "reset", t) for t in range(10, 14)]
    for group in (moves, resets):
        assert [p for p in group if p.exists()] == group[-3:]
    info = backup_info(db)
    assert info.count == 6 and info.protected_count == 1
    assert info.removable_bytes == 4 * db.stat().st_size
    app = FastAPI()
    install_maintenance_gate(app)
    app.include_router(router)
    app.state.library_maintenance = SimpleNamespace(db_path=db)
    client = TestClient(app)
    url = "/api/v1/library/backups/prune"
    assert client.post(url, json={}).status_code == 422
    app.state.active_mutations = 1
    body = {"confirm": "PRUNE_LIBRARY_BACKUPS"}
    assert client.post(url, json=body).status_code == 409
    assert client.post("/api/v1/library/reset-analysis", json={}).status_code == 409
    app.state.active_mutations = 0
    assert client.post(url, json=body).json()["count"] == 2
    assert moves[-1].exists() and resets[-1].exists()
    assert all(p.exists() for p in unrelated)
    assert link is None or link.is_symlink()
    # Protected (crash-leftover) backups survive ordinary prune but have an
    # explicit opt-in cleanup entry.
    assert backup_info(db).protected_count == 1
    assert backup_info(db).protected_bytes == old.stat().st_size
    result = client.post(url, json={**body, "include_protected": True}).json()
    assert result["protected_count"] == 0 and result["count"] == 2
    assert not old.exists()
    assert moves[-1].exists() and resets[-1].exists()
    assert all(p.exists() for p in unrelated[2:])
    assert link is None or link.is_symlink()


def test_cleanup_failure_preserves_success_and_warns(tmp_path, monkeypatch):
    db = tmp_path / "library.db"
    with closing(sqlite3.connect(db)) as src:
        src.execute("CREATE TABLE example(id)")
    for t in range(10, 13):
        make(db, "reset", t)
    path = snapshot(db, "reset", uuid4().hex)

    def fail(*args, **kwargs):
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "unlink", fail)
    result, warning = finish_snapshot(db, path, "reset")
    assert result.is_file() and "locked" in warning
