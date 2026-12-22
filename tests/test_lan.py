from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from clipatlas.lan import create_gateway
from clipatlas.lan_files import LocalFiles, fingerprint, source_path
from clipatlas.lan_library import validate_data_root


def test_local_files_match_renamed_copy_by_content(tmp_path: Path) -> None:
    host = tmp_path / "host"
    client = tmp_path / "client"
    host.mkdir()
    client.mkdir()
    original = host / "泰钜700.mp4"
    copy = client / "同事重命名.mp4"
    content = (b"video-content-" * 100_000) + b"end"
    original.write_bytes(content)
    copy.write_bytes(content)

    files = LocalFiles()
    assert files.scan(str(client))["count"] == 1
    result = files.match({
        "filename": original.name,
        "size": original.stat().st_size,
        "fingerprint": fingerprint(original),
    })
    assert result["status"] == "matched"
    assert result["candidates"][0]["name"] == "同事重命名.mp4"
    assert result["candidates"][0]["verified"] is True


def test_source_path_decodes_chinese_file_uri() -> None:
    path = source_path("file:///D:/BaiduNetdiskDownload/%E6%B3%B0%E9%92%9C700.mp4")
    assert path.name == "泰钜700.mp4"


def test_client_rejects_non_local_host_header() -> None:
    with TestClient(create_gateway(), base_url="http://127.0.0.1") as client:
        assert client.get("/lan/folder").status_code == 200
        assert client.get("/lan/folder", headers={"host": "attacker.example"}).status_code == 403


def test_standalone_data_root_validation(tmp_path: Path) -> None:
    (tmp_path / "projects").mkdir()
    (tmp_path / "library").mkdir()
    (tmp_path / "projects" / "projects.sqlite3").touch()
    (tmp_path / "library" / "library.sqlite3").touch()
    assert validate_data_root(tmp_path) == tmp_path.resolve()


def test_client_connects_and_matches_local_copy(tmp_path: Path) -> None:
    original = tmp_path / "host-video.mp4"
    local = tmp_path / "renamed-local.mp4"
    original.write_bytes(b"matching-video-content" * 100_000)
    local.write_bytes(original.read_bytes())
    video_id = "11111111-1111-1111-1111-111111111111"

    def remote(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/lan/info":
            return httpx.Response(200, json={
                "service": "clipatlas-lan-search", "name": "LIBRARY-PC",
                "host": True, "online": True,
            })
        if request.url.path == f"/lan/match/{video_id}":
            return httpx.Response(200, json={
                "filename": original.name,
                "size": original.stat().st_size,
                "fingerprint": fingerprint(original),
            })
        return httpx.Response(404)

    app = create_gateway(transport=httpx.MockTransport(remote))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        connected = client.post("/lan/connect", json={"address": "localhost"})
        assert connected.status_code == 200
        key = connected.json()["prefix"].split("/")[2]
        assert client.post("/lan/folder", json={"path": str(tmp_path)}).status_code == 200
        matched = client.post("/lan/local-match", json={
            "connection": key, "video_id": video_id,
        })
        assert matched.status_code == 200
        assert matched.json()["candidates"][0]["verified"] is True


def _lan_app_with_frame(tmp_path: Path, cache_root: Path, *, configured: bool):
    import json
    import sqlite3
    from uuid import uuid4

    from clipatlas.catalog.store import CatalogStore
    from clipatlas.lan_library import create_library_app
    from clipatlas.library.store import LibraryStore

    root = tmp_path / "data"
    (root / "projects").mkdir(parents=True)
    (root / "library").mkdir()
    (root / "projects" / "projects.sqlite3").touch()
    db = root / "library" / "library.sqlite3"
    CatalogStore(db)
    LibraryStore(db)
    frame = cache_root / "frames" / "a.jpg"
    frame.parent.mkdir(parents=True)
    frame.write_bytes(b"frame-bytes")
    video, segment = str(uuid4()), str(uuid4())
    source = tmp_path / "original.mp4"
    source.write_bytes(b"orig")
    with sqlite3.connect(db) as c:
        c.execute("INSERT INTO catalog_videos (id, filename, source_uri, duration_ms, width, height, fps, video_codec, has_audio, created_at) VALUES (?, 'v.mp4', ?, 1000, 10, 10, 1, 'h264', 1, '2026-09-06T00:00:00+00:00')", (video, source.as_uri()))
        c.execute("INSERT INTO catalog_segments VALUES (?,?,0,1000,'scene_detection','2026-09-06T00:00:00+00:00')", (segment, video))
        c.execute("INSERT INTO catalog_segment_frames VALUES (?,0,?)", (segment, frame.as_uri()))
    if configured:
        (root / "config").mkdir()
        (root / "config" / "settings.json").write_text(
            json.dumps({"library_cache_root": str(cache_root)}), encoding="utf-8")
    return create_library_app(root), video


def test_lan_thumbnail_uses_migrated_cache_root_from_settings(tmp_path: Path) -> None:
    app, video = _lan_app_with_frame(tmp_path, tmp_path / "moved-cache", configured=True)
    assert app.state.cache_root == (tmp_path / "moved-cache").resolve()
    response = TestClient(app).get(f"/api/v1/videos/{video}/index-thumbnail?timestamp_ms=0")
    assert response.status_code == 200 and response.content == b"frame-bytes"


def test_lan_thumbnail_defaults_to_data_library_cache(tmp_path: Path) -> None:
    app, video = _lan_app_with_frame(
        tmp_path, tmp_path / "data" / "library-cache", configured=False)
    response = TestClient(app).get(f"/api/v1/videos/{video}/index-thumbnail?timestamp_ms=0")
    assert response.status_code == 200 and response.content == b"frame-bytes"


def test_discover_survives_malformed_udp_replies(monkeypatch) -> None:
    import json as json_module
    import socket as socket_module

    from clipatlas import lan

    replies = [
        b"[1, 2, 3]",
        b"42",
        b'"clipatlas-lan-search"',
        b"not json",
        json_module.dumps(
            {"service": lan.SERVICE, "name": "LIBRARY-PC", "port": lan.PORT}
        ).encode(),
    ]

    class FakeSocket:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def setsockopt(self, *args):
            pass

        def bind(self, *args):
            pass

        def settimeout(self, *args):
            pass

        def sendto(self, *args):
            pass

        def recvfrom(self, _size):
            if replies:
                return replies.pop(0), ("192.168.1.30", lan.DISCOVERY_PORT)
            raise socket_module.timeout

    clock = {"now": 0.0}

    class FakeTime:
        @staticmethod
        def sleep(_seconds):
            clock["now"] += 0.1

        @staticmethod
        def monotonic():
            clock["now"] += 0.1
            return clock["now"]

    monkeypatch.setattr(lan.socket, "socket", lambda *a, **k: FakeSocket())
    monkeypatch.setattr(lan, "time", FakeTime)

    found = lan.discover()

    assert found == [{"name": "LIBRARY-PC", "url": f"http://192.168.1.30:{lan.PORT}"}]


def test_lan_info_reports_data_root_only_to_loopback(tmp_path: Path) -> None:
    from clipatlas import __version__
    from clipatlas.lan import create_gateway, host_info_matches

    app = create_gateway(host=True, data_root=tmp_path)
    with TestClient(app, base_url="http://127.0.0.1",
                    client=("127.0.0.1", 40000)) as client:
        info = client.get("/lan/info").json()
    assert info["data_root"] == str(tmp_path)
    assert info["version"] == __version__
    assert host_info_matches(info, tmp_path)
    assert not host_info_matches(info, tmp_path / "elsewhere")
    # An older host that reports no data_root never counts as switched.
    assert not host_info_matches({**info, "data_root": None}, tmp_path)
    assert not host_info_matches({**info, "version": "1.0.4"}, tmp_path)

    with TestClient(app, base_url="http://192.168.1.30",
                    client=("192.168.1.5", 40000)) as client:
        remote = client.get("/lan/info").json()
    assert "data_root" not in remote


def test_lan_library_health_reports_package_version(tmp_path: Path) -> None:
    from clipatlas import __version__

    app, _video = _lan_app_with_frame(
        tmp_path, tmp_path / "data" / "library-cache", configured=False)
    health = TestClient(app).get("/health").json()
    assert health == {"status": "ok", "service": "clipatlas", "version": __version__}

def test_lan_environment_root_with_special_paths(tmp_path, monkeypatch):
    base = tmp_path/'片库 #01'
    cache = base/'外置 #cache'
    monkeypatch.setenv('CLIPATLAS_LIBRARY_CACHE_ROOT', str(cache))
    app, video = _lan_app_with_frame(base, cache, configured=False)
    assert app.state.cache_root == cache
    assert TestClient(app).get(f'/api/v1/videos/{video}/index-thumbnail?timestamp_ms=0').content == b'frame-bytes'
