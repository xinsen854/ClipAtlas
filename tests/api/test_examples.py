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
