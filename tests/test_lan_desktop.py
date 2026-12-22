"""LAN desktop launcher checks; tkinter/uvicorn stubbed where unavailable."""
import subprocess
import sys
import types
from pathlib import Path

import pytest


def _import_lan_desktop():
    try:
        import clipatlas.lan_desktop as module

        return module
    except ModuleNotFoundError:
        tkinter = types.ModuleType("tkinter")
        for name in ("filedialog", "messagebox", "ttk"):
            submodule = types.ModuleType(f"tkinter.{name}")
            setattr(tkinter, name, submodule)
            sys.modules[f"tkinter.{name}"] = submodule
        sys.modules.setdefault("tkinter", tkinter)
        uvicorn = types.ModuleType("uvicorn")
        uvicorn.Server = object
        uvicorn.Config = object
        uvicorn.run = lambda *a, **k: None
        sys.modules.setdefault("uvicorn", uvicorn)
        import clipatlas.lan_desktop as module

        return module


lan_desktop = _import_lan_desktop()


def test_make_shortcut_requires_lnk_on_disk(tmp_path: Path, monkeypatch) -> None:
    scripts: list[str] = []

    def fake_run(command, **kwargs):
        scripts.append(command[-1])
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(lan_desktop.subprocess, "run", fake_run)
    target = tmp_path / "ClipAtlas 素材搜索.lnk"
    with pytest.raises(RuntimeError, match="未落盘"):
        lan_desktop.make_shortcut(target, tmp_path / "ClipAtlasSearch.exe", "--client")
    assert "$ErrorActionPreference = 'Stop'" in scripts[0]
    assert "Test-Path -LiteralPath" in scripts[0]


def test_make_shortcut_surfaces_powershell_failure(tmp_path: Path, monkeypatch) -> None:
    def fake_run(command, **kwargs):
        raise subprocess.CalledProcessError(1, command, output="", stderr="Access denied")

    monkeypatch.setattr(lan_desktop.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="Access denied"):
        lan_desktop.make_shortcut(
            tmp_path / "a.lnk", tmp_path / "ClipAtlasSearch.exe", "--host")


def test_make_shortcut_accepts_created_lnk(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "a.lnk"

    def fake_run(command, **kwargs):
        target.write_bytes(b"lnk")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(lan_desktop.subprocess, "run", fake_run)
    lan_desktop.make_shortcut(target, tmp_path / "ClipAtlasSearch.exe", "--client")


def test_host_is_running_checks_data_root_and_version(tmp_path: Path, monkeypatch) -> None:
    from clipatlas import __version__

    payload = {"host": True, "version": __version__, "data_root": str(tmp_path)}

    class FakeResponse:
        status_code = 200

        def json(self):
            return payload

    monkeypatch.setattr(lan_desktop.httpx, "get", lambda *a, **k: FakeResponse())
    assert lan_desktop.host_is_running()
    assert lan_desktop.host_is_running(tmp_path)
    assert not lan_desktop.host_is_running(tmp_path / "other")

    payload = {"host": True, "version": "1.0.4"}  # older build, no data_root
    assert lan_desktop.host_is_running()
    assert not lan_desktop.host_is_running(tmp_path)

@pytest.mark.skipif(sys.platform != 'win32', reason='Native Windows shell')
def test_real_windows_shortcut(tmp_path):
    link = tmp_path / "剪辑师's ClipAtlas.lnk"
    lan_desktop.make_shortcut(link, Path(sys.executable), "--version")
    assert link.is_file() and link.stat().st_size > 0
