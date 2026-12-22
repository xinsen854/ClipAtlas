import shutil

import pytest
from fastapi.testclient import TestClient

from clipatlas.main import create_app


@pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='FFmpeg required for bundled samples')
def test_examples_are_local_repeatable_and_searchable_without_key(tmp_path, monkeypatch):
    monkeypatch.setenv('CLIPATLAS_LIBRARY_DB', str(tmp_path / 'library.sqlite3'))
    monkeypatch.setenv('CLIPATLAS_PROJECT_DB', str(tmp_path / 'projects.sqlite3'))
    monkeypatch.setenv('CLIPATLAS_LIBRARY_CACHE_ROOT', str(tmp_path / 'cache'))
    app = create_app()
    with TestClient(app) as client:
        first = client.post('/api/v1/examples/import')
        assert first.status_code == 200, first.text
        project_id = first.json()['project_id']
        assert client.post('/api/v1/examples/import').json()['project_id'] == project_id
        items = client.get('/api/v1/library/items', params={'project_id': project_id}).json()
        assert len(items) == 3 and all(item['status'] == 'COMPLETED' for item in items)
        hits = client.get('/api/v1/search/local', params={'q': '白色方块', 'project_id': project_id}).json()
        assert len(hits) == 2
        assert all(hit['annotation']['origin'] == 'human' for hit in hits)
        assert all(hit['embedding_dimensions'] == 0 for hit in hits)
        other = client.post('/api/v1/projects', json={'name': '隔离项目'}).json()['id']
        assert client.get('/api/v1/search/local', params={'q': '白色', 'project_id': other}).json() == []

@pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='FFmpeg required')
async def test_examples_reparse_migrate_and_delete(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from uuid import UUID
    from pathlib import Path
    from clipatlas.api.routes.examples import import_examples
    from clipatlas.library.cache_location import move_library_cache
    from clipatlas.settings.store import SettingsStore
    monkeypatch.chdir(tmp_path)
    for key in list(__import__('os').environ):
        if key.startswith('CLIPATLAS_') or key == 'DASHSCOPE_API_KEY':
            monkeypatch.delenv(key)
    app = create_app()
    state = app.state
    project = await import_examples(SimpleNamespace(app=app))
    item = state.library_store.list_items(limit=1)[0]
    cache = state.library_maintenance.cache_root.resolve()
    frames = cache / str(item.id) / 'frames'
    initial = len(list(frames.rglob('*.jpg')))
    assert initial == 3
    for _ in range(2):
        await state.library_worker.reparse_item(item.id)
        assert state.library_store.get_item(item.id).status == 'COMPLETED'
        assert len(list(frames.rglob('*.jpg'))) == initial > 0
    move_library_cache(state.library_maintenance.db_path, cache, tmp_path/'new',
                       SettingsStore(tmp_path/'settings.json', environment={}))
    import sqlite3
    maintenance = state.project_maintenance
    keys = [project['project_id'], str(state.project_store.create('keep').id)]
    for key in keys:
        with sqlite3.connect(maintenance.databases['director']) as db:
            db.execute("INSERT INTO auto_director_outlines VALUES (?,?,1,'draft','{}','now',NULL)", (key,key))
        with sqlite3.connect(maintenance.databases['finecut']) as db:
            db.execute("INSERT INTO timeline_documents VALUES (?,?,'{}')", (key,key))
    maintenance.delete(UUID(keys[0]))
    for store, table in [('finecut','timeline_documents'), ('director','auto_director_outlines')]:
        with sqlite3.connect(maintenance.databases[store]) as db:
            assert db.execute(f'SELECT project_id FROM {table}').fetchall() == [(keys[1],)]
    assert Path(item.source_path).exists()
    assert not state.library_store.list_roots(enabled_only=True)
