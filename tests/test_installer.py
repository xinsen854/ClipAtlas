import errno
import subprocess
from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("tkinter")
import installer


@pytest.mark.parametrize("name", ["ClipAtlas", "中文 素材", "O'Neil & $media"])
def test_shortcut_target_is_not_interpolated(tmp_path, name):
    target = tmp_path / name
    with patch.object(subprocess, "run") as run:
        installer.InstallerApp._create_shortcuts(None, target)
    args, options = run.call_args
    assert str(target) not in args[0][-1]
    assert options["env"]["CLIPATLAS_SHORTCUT_DIR"] == str(target)
    assert options["check"] and options["timeout"] > 0
    assert "$ErrorActionPreference = 'Stop'" in args[0][-1]


@pytest.mark.parametrize("retry", [True, False])
def test_shortcut_failure_does_not_recopy_or_replace_data(tmp_path, retry):
    app = MagicMock()
    app.app_dir = tmp_path / "src"
    target = tmp_path / "dst"
    for folder in (app.app_dir, target):
        (folder / "data").mkdir(parents=True)
        (folder / "data/user").write_text(folder.name)
    (app.app_dir / "ClipAtlas.exe").write_bytes(b"exe")
    app._create_shortcuts.side_effect = [subprocess.CalledProcessError(1, "ps"), None]
    with patch.object(installer.messagebox, "askretrycancel", return_value=retry) as ask:
        installer.InstallerApp._do_copy(app, target)
    ask.assert_called_once()
    assert app._create_shortcuts.call_count == (2 if retry else 1)
    app._show.assert_called_once_with("done")
    assert (target / "data/user").read_text() == "dst"
    assert (target / "ClipAtlas.exe").read_bytes() == b"exe"


def test_locked_file_returns_to_directory_page(tmp_path):
    app = MagicMock()
    app.app_dir = tmp_path
    (tmp_path / "ClipAtlas.exe").touch()
    with patch.object(installer.shutil, "copy2", side_effect=PermissionError), \
            patch.object(installer.messagebox, "showerror") as error:
        installer.InstallerApp._do_copy(app, tmp_path / "dst")
    error.assert_called_once()
    app._show.assert_called_once_with("dir")
    app._create_shortcuts.assert_not_called()


def _make_install(tmp_path, *, old=True):
    src, dst = tmp_path / "src", tmp_path / "dst"
    (src / "_internal").mkdir(parents=True)
    (src / "ClipAtlas.exe").write_bytes(b"NEW-EXE")
    (src / "_internal" / "a.dll").write_bytes(b"NEW-A")
    (src / "_internal" / "b.dll").write_bytes(b"NEW-B")
    (src / "data").mkdir()
    (src / "data" / "seed").write_text("seed")
    if old:
        (dst / "_internal").mkdir(parents=True)
        (dst / "ClipAtlas.exe").write_bytes(b"OLD-EXE")
        (dst / "_internal" / "a.dll").write_bytes(b"OLD-A")
        (dst / "_internal" / "stale.dll").write_bytes(b"STALE")
        (dst / "data").mkdir()
        (dst / "data" / "user").write_text("mine")
        (dst / "notes.txt").write_text("user file")
    return src, dst


def test_upgrade_replaces_files_removes_stale_and_preserves_data(tmp_path):
    src, dst = _make_install(tmp_path)
    assert installer.install_tree(src, dst) is None
    assert (dst / "ClipAtlas.exe").read_bytes() == b"NEW-EXE"
    assert (dst / "_internal" / "a.dll").read_bytes() == b"NEW-A"
    assert (dst / "_internal" / "b.dll").read_bytes() == b"NEW-B"
    assert not (dst / "_internal" / "stale.dll").exists()
    assert (dst / "data" / "user").read_text() == "mine"
    assert (dst / "data" / "seed").read_text() == "seed"
    assert (dst / "notes.txt").read_text() == "user file"
    assert not list(tmp_path.glob(".dst.*"))  # no staging/rollback leftovers


def test_fresh_install(tmp_path):
    src, dst = _make_install(tmp_path, old=False)
    assert installer.install_tree(src, dst) is None
    assert (dst / "ClipAtlas.exe").read_bytes() == b"NEW-EXE"
    assert (dst / "data" / "seed").read_text() == "seed"
    assert not list(tmp_path.glob(".dst.*"))


def test_locked_old_version_is_rejected_before_any_change(tmp_path):
    src, dst = _make_install(tmp_path)
    with patch.object(installer, "_probe_writable",
                      side_effect=lambda p: p.name != "ClipAtlas.exe"):
        with pytest.raises(installer.LockedFilesError):
            installer.install_tree(src, dst)
    assert (dst / "ClipAtlas.exe").read_bytes() == b"OLD-EXE"
    assert (dst / "_internal" / "a.dll").read_bytes() == b"OLD-A"
    assert (dst / "_internal" / "stale.dll").exists()
    assert not (dst / "_internal" / "b.dll").exists()
    assert not list(tmp_path.glob(".dst.*"))


def test_stage_copy_failure_leaves_old_install_intact(tmp_path):
    src, dst = _make_install(tmp_path)
    real_copy2 = installer.shutil.copy2
    calls = {"n": 0}

    def flaky(s, d, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise PermissionError("disk full mid-copy")
        return real_copy2(s, d, *args, **kwargs)

    with patch.object(installer.shutil, "copy2", side_effect=flaky):
        with pytest.raises(PermissionError):
            installer.install_tree(src, dst)
    assert (dst / "ClipAtlas.exe").read_bytes() == b"OLD-EXE"
    assert (dst / "_internal" / "stale.dll").exists()
    assert not list(tmp_path.glob(".dst.*"))


def test_mid_swap_failure_rolls_back_to_old_version(tmp_path):
    src, dst = _make_install(tmp_path)
    real_replace = installer.os.replace
    calls = {"n": 0}

    def flaky(s, d, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 5:  # staging b.dll into place, exe+a.dll already swapped
            raise PermissionError("locked mid-swap")
        return real_replace(s, d, *args, **kwargs)

    with patch.object(installer.os, "replace", side_effect=flaky):
        with pytest.raises(PermissionError, match="locked mid-swap"):
            installer.install_tree(src, dst)
    assert (dst / "ClipAtlas.exe").read_bytes() == b"OLD-EXE"
    assert (dst / "_internal" / "a.dll").read_bytes() == b"OLD-A"
    assert not (dst / "_internal" / "b.dll").exists()
    assert (dst / "_internal" / "stale.dll").exists()
    assert (dst / "data" / "user").read_text() == "mine"
    assert not list(tmp_path.glob(".dst.*"))

@pytest.mark.skipif(__import__('sys').platform != 'win32', reason='Windows image file lock')
def test_running_executable_is_not_writable():
    import sys
    from pathlib import Path
    assert not installer._probe_writable(Path(sys.executable))

@pytest.mark.parametrize("exc, text", [
    (PermissionError("blocked"), "权限不足"),
    (OSError(errno.ENOSPC, "full"), "磁盘空间不足"),
])
def test_install_failure_specific_message_preserves_install(tmp_path, exc, text):
    src, dst = _make_install(tmp_path)
    app = MagicMock(app_dir=src)
    with patch.object(installer.shutil, "copy2", side_effect=exc), patch.object(installer.messagebox, "showerror") as error:
        installer.InstallerApp._do_copy(app, dst)
    assert text in error.call_args.args[1]
    assert (dst / "data/user").read_text() == "mine"
    assert (dst / "ClipAtlas.exe").read_bytes() == b"OLD-EXE"
    app._create_shortcuts.assert_not_called()
