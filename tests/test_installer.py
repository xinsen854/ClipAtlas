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
