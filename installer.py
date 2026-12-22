"""ClipAtlas 安装器（G 盘便携包 -> 安装版）

安装包结构：
    ClipAtlasSetup.exe        <- 本安装器（PyInstaller onefile）
    app/                      <- 便携包完整内容（dist/ClipAtlas/*）

功能：
  1. 说明：安装向导第一页展示软件说明与系统要求
  2. 环境检测：WebView2 Runtime / VC++ Redist 2015-2022 x64，缺失时给出国内下载地址
  3. 安装完成后保留安装包；快捷方式创建失败可单独重试
"""
from __future__ import annotations

import ctypes
import errno
import os
import shutil
import subprocess
import sys
import tkinter as tk
import uuid
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_NAME = "ClipAtlas"
DEFAULT_INSTALL_DIR = os.path.join(os.environ.get("LOCALAPPDATA", r"C:\Users\Public"), "Programs", APP_NAME)

WEBVIEW2_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
WEBVIEW2_DOWNLOAD = "https://developer.microsoft.com/zh-cn/microsoft-edge/webview2/"
VC_REDIST_URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
VC_REDIST_PAGE = "https://learn.microsoft.com/zh-cn/cpp/windows/latest-supported-vc-redist"

WELCOME_TEXT = f"""{APP_NAME} 安装程序

ClipAtlas 是一款 AI 视频粗剪工具，把文案自动变成剪映草稿：

· 导入本地素材，自动建立素材库
· 输入文案，自动按内容匹配画面
· 自动生成字幕 / 旁白
· 一键导出剪映粗剪草稿，人工微调即可成片

系统要求：
· Windows 10 / 11（64 位）
· WebView2 Runtime（Edge 自带，缺失时安装程序会提示下载）
· 建议 8GB 以上内存、10GB 以上磁盘空间
· 首次使用需在软件内填入大模型 API Key
"""


def _reg_value_winreg(root, subkey, name):
    """直接通过注册表 API 读取值，避免调用外部 reg.exe（不闪窗、不依赖 cmd）。"""
    try:
        import winreg
        with winreg.OpenKey(root, subkey) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return str(v).strip()
    except OSError:
        return None


def check_webview2() -> tuple[bool, str]:
    import winreg
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for subkey in (
            rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}",
            rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}",
        ):
            v = _reg_value_winreg(root, subkey, "pv")
            if v:
                return True, v
    # 兜底：检查 edge webview2 程序目录
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft" / "EdgeWebView" / "Application",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft" / "EdgeWebView" / "Application",
    ]
    for c in candidates:
        if c.exists():
            ver = [p.name for p in c.iterdir() if p.is_dir()]
            return True, ver[0] if ver else "installed"
    return False, ""


def check_vcredist() -> tuple[bool, str]:
    import winreg
    v = _reg_value_winreg(winreg.HKEY_LOCAL_MACHINE,
                           r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64", "Version")
    if v:
        return True, v
    return False, ""


class LockedFilesError(OSError):
    """Existing install files are in use (old version still running)."""

    def __init__(self, locked: list[Path]) -> None:
        self.locked = locked
        names = ", ".join(path.name for path in locked[:5])
        if len(locked) > 5:
            names += f" 等 {len(locked)} 个文件"
        super().__init__(f"以下文件正被占用：{names}")


def _is_data_rel(rel: Path) -> bool:
    return bool(rel.parts) and rel.parts[0].casefold() == "data"


def _probe_writable(path: Path) -> bool:
    """True if an existing file can be replaced.

    On Windows a running exe / loaded DLL refuses a write open, so this
    detects the old version still running before anything is touched.
    (Native sharing-violation behaviour needs a Windows machine to verify;
    the logic is unit-tested with mocks on Linux.)
    """
    try:
        fd = os.open(path, os.O_RDWR)
    except OSError:
        return False
    os.close(fd)
    return True


def _stale_files(target: Path, source_rels: set[Path]) -> list[Path]:
    """Program files from a previous version that the new one no longer ships.

    Scoped to the PyInstaller layout (top-level binaries and ``_internal/``)
    so user files elsewhere in the install directory, and all of ``data/``,
    are never removed.
    """
    stale: list[Path] = []
    if not target.is_dir():
        return stale
    for path in target.iterdir():
        if (path.is_file() and path.suffix.casefold() in {".exe", ".dll", ".pyd"}
                and Path(path.name) not in source_rels):
            stale.append(path)
    internal = target / "_internal"
    if internal.is_dir():
        for path in internal.rglob("*"):
            if path.is_file() and path.relative_to(target) not in source_rels:
                stale.append(path)
    return stale


def install_tree(app_dir: Path, target: Path,
                 progress: Callable[[int, int], None] | None = None) -> str | None:
    """Install/upgrade without ever leaving a half-old, half-new directory.

    1. Preflight: if any file that would be replaced or removed is locked
       (old version running), abort before modifying anything.
    2. Stage: copy the whole payload to a sibling staging directory and
       verify sizes; a failure here (disk full, bad source) leaves the
       existing install untouched.
    3. Swap: rename staged files into place one by one (same volume, so
       each rename is atomic), journalling every replaced/removed original
       into a sibling rollback directory. Any failure mid-swap restores the
       journal, so the directory is the old version again, not a mix.
       Stale program files (see ``_stale_files``) are removed in this phase.
    Existing ``data/`` files are preserved, as before.

    Returns a cleanup warning string, or None.
    """
    if not (app_dir / "ClipAtlas.exe").is_file():
        raise FileNotFoundError("安装源缺少 ClipAtlas.exe，请重新下载完整安装包。")
    files = sorted((f for f in app_dir.rglob("*") if f.is_file()),
                   key=lambda f: f.relative_to(app_dir).as_posix())
    source_rels = {f.relative_to(app_dir) for f in files}
    to_install = [(src, src.relative_to(app_dir)) for src in files
                  if not (_is_data_rel(src.relative_to(app_dir))
                          and (target / src.relative_to(app_dir)).exists())]
    stale = _stale_files(target, source_rels)
    locked = [target / rel for _, rel in to_install
              if (target / rel).is_file() and not _probe_writable(target / rel)]
    locked += [path for path in stale if not _probe_writable(path)]
    if locked:
        raise LockedFilesError(locked)

    target.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:12]
    stage = target.parent / f".{target.name}.installing-{token}"
    rollback_dir = target.parent / f".{target.name}.rollback-{token}"
    keep_rollback = False
    try:
        total = len(to_install)
        for copied, (src, rel) in enumerate(to_install, 1):
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            if dst.stat().st_size != src.stat().st_size:
                raise OSError(f"复制校验失败：{rel}")
            if progress is not None and (copied % 200 == 0 or copied == total):
                progress(copied, total)

        target.mkdir(parents=True, exist_ok=True)
        journal: list[tuple[Path, bool]] = []  # (rel, had_original)
        try:
            for _, rel in to_install:
                dst = target / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists() or dst.is_symlink():
                    saved = rollback_dir / rel
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(dst, saved)
                    journal.append((rel, True))
                else:
                    journal.append((rel, False))
                os.replace(stage / rel, dst)
            for path in stale:
                rel = path.relative_to(target)
                saved = rollback_dir / rel
                saved.parent.mkdir(parents=True, exist_ok=True)
                os.replace(path, saved)
                journal.append((rel, True))
        except BaseException as original:
            errors: list[str] = []
            for rel, had_original in reversed(journal):
                dst = target / rel
                try:
                    if dst.exists() or dst.is_symlink():
                        dst.unlink()
                    if had_original:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        os.replace(rollback_dir / rel, dst)
                except OSError as exc:
                    errors.append(f"{rel}: {exc}")
            if errors:
                keep_rollback = True
                original.add_note(
                    "安装回滚未完全成功（" + "；".join(errors)
                    + f"）；原文件保留在 {rollback_dir} 以便手动恢复")
            raise

        # Prune directories emptied by stale-file removal (best effort).
        internal = target / "_internal"
        if internal.is_dir():
            for directory in sorted((d for d in internal.rglob("*") if d.is_dir()),
                                    key=lambda d: len(d.parts), reverse=True):
                with suppress(OSError):
                    directory.rmdir()
        try:
            if rollback_dir.exists():
                shutil.rmtree(rollback_dir)
        except OSError as exc:
            return f"旧版本备份目录未能清理，可手动删除：{rollback_dir}（{exc}）"
        return None
    finally:
        shutil.rmtree(stage, ignore_errors=True)
        if not keep_rollback:
            shutil.rmtree(rollback_dir, ignore_errors=True)


class InstallerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(f"{APP_NAME} 安装程序")
        root.geometry("680x600")
        root.resizable(False, False)
        root.configure(bg="#F4F3EE")

        self.app_dir = self._locate_app_dir()
        self.brand_dir = self.app_dir / "_internal" / "assets"
        with suppress(OSError, tk.TclError):
            root.iconbitmap(str(self.brand_dir / "clipatlas_icon.ico"))
        self.install_dir = tk.StringVar(value=DEFAULT_INSTALL_DIR)

        self._build_header()
        self.container = tk.Frame(root, bg="#F4F3EE")
        self.container.pack(fill="both", expand=True, padx=24, pady=(4, 8))
        self.pages: dict[str, tk.Frame] = {}
        self._build_pages()
        self._show("welcome")

    # ---------- helpers ----------
    def _locate_app_dir(self) -> Path:
        """安装器同目录下的 app/ 即便携包内容；onefile 解压模式下用 _MEIPASS 回退"""
        if getattr(sys, "frozen", False):
            here = Path(sys.argv[0]).resolve().parent if sys.argv[0] else Path(sys.executable).resolve().parent
        else:
            here = Path(__file__).resolve().parent
        candidate = here / "app"
        if candidate.exists():
            return candidate
        # PyInstaller onefile: 先看 _MEIPASS 旁
        meipass = Path(getattr(sys, "_MEIPASS", here))
        if (meipass / "app").exists():
            return meipass / "app"
        return candidate

    def _build_header(self) -> None:
        background = "#F6F7F5"
        bar = tk.Frame(self.root, bg=background, height=72)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        with suppress(OSError, tk.TclError):
            self._header_logo = tk.PhotoImage(file=str(self.brand_dir / "clipatlas_icon.png"))
            self._header_logo = self._header_logo.subsample(max(1, self._header_logo.width() // 40))
            tk.Label(bar, image=self._header_logo, bg=background).pack(side="left", padx=(18, 0))
        tk.Label(bar, text=APP_NAME, bg=background, fg="#203B36",
                 font=("Microsoft YaHei UI", 20, "bold")).pack(side="left", padx=12)
        tk.Label(bar, text="安装程序", bg=background, fg="#56736C",
                 font=("Microsoft YaHei UI", 11)).pack(side="left", padx=(0, 24))

    def _build_pages(self) -> None:
        # 1. 说明
        p1 = tk.Frame(self.container, bg="#F4F3EE")
        tk.Label(p1, text="欢迎安装 ClipAtlas", bg="#F4F3EE", fg="#1A1B1C",
                 font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w", pady=(4, 10))
        txt = tk.Text(p1, wrap="word", bg="white", fg="#2A2B2C", relief="flat",
                      borderwidth=1, highlightbackground="#E4E3DD", highlightthickness=1,
                         font=("Microsoft YaHei UI", 10), padx=14, pady=12, height=14)
        txt.insert("1.0", WELCOME_TEXT)
        txt.config(state="disabled")
        txt.pack(fill="both", expand=True)
        self.pages["welcome"] = p1

        # 2. 环境检测
        p2 = tk.Frame(self.container, bg="#F4F3EE")
        tk.Label(p2, text="环境检测", bg="#F4F3EE", fg="#1A1B1C",
                 font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w", pady=(4, 10))
        self.wv_label = tk.Label(p2, text="WebView2 Runtime：检测中…", bg="#F4F3EE", fg="#1A1B1C",
                                 font=("Microsoft YaHei UI", 10), anchor="w")
        self.wv_label.pack(fill="x", pady=4)
        self.wv_hint = tk.Label(p2, text="", bg="#F4F3EE", fg="#B3261E",
                                font=("Microsoft YaHei UI", 9), anchor="w", justify="left", wraplength=600)
        self.wv_hint.pack(fill="x", pady=2)
        self.vc_label = tk.Label(p2, text="VC++ 运行库：检测中…", bg="#F4F3EE", fg="#1A1B1C",
                                 font=("Microsoft YaHei UI", 10), anchor="w")
        self.vc_label.pack(fill="x", pady=4)
        self.vc_hint = tk.Label(p2, text="", bg="#F4F3EE", fg="#B3261E",
                                font=("Microsoft YaHei UI", 9), anchor="w", justify="left", wraplength=600)
        self.vc_hint.pack(fill="x", pady=2)
        tk.Label(p2, text="（缺失项可先下载安装，再返回点击“重新检测”）",
                 bg="#F4F3EE", fg="#6B7280", font=("Microsoft YaHei UI", 9)).pack(anchor="w", pady=(8, 2))
        self.pages["env"] = p2

        # 3. 安装目录
        p3 = tk.Frame(self.container, bg="#F4F3EE")
        tk.Label(p3, text="选择安装位置", bg="#F4F3EE", fg="#1A1B1C",
                 font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w", pady=(4, 10))
        row = tk.Frame(p3, bg="#F4F3EE")
        row.pack(fill="x")
        tk.Label(row, text="安装到：", bg="#F4F3EE", fg="#1A1B1C",
                 font=("Microsoft YaHei UI", 10)).pack(side="left")
        entry = tk.Entry(row, textvariable=self.install_dir, font=("Microsoft YaHei UI", 9))
        entry.pack(side="left", fill="x", expand=True, padx=8)
        tk.Button(row, text="浏览…", command=self._browse, bg="#FFFFFF", fg="#1A1B1C",
                  relief="flat", highlightbackground="#C9C4B8", padx=10,
                  font=("Microsoft YaHei UI", 9)).pack(side="left")
        tk.Label(p3, text=f"安装将占用约 {self._app_size_mb()} MB 磁盘空间。\n将创建桌面与开始菜单快捷方式。",
                 bg="#F4F3EE", fg="#6B7280", font=("Microsoft YaHei UI", 9),
                 justify="left", anchor="w").pack(anchor="w", pady=(16, 2))
        self.pages["dir"] = p3

        # 4. 安装进度
        p4 = tk.Frame(self.container, bg="#F4F3EE")
        tk.Label(p4, text="正在安装…", bg="#F4F3EE", fg="#1A1B1C",
                 font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w", pady=(4, 14))
        self.progress = ttk.Progressbar(p4, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=8)
        self.status = tk.Label(p4, text="准备中…", bg="#F4F3EE", fg="#1A1B1C",
                               font=("Microsoft YaHei UI", 10), anchor="w")
        self.status.pack(fill="x", pady=6)
        self.pages["install"] = p4

        # 5. 完成
        p5 = tk.Frame(self.container, bg="#F4F3EE")
        tk.Label(p5, text="安装完成", bg="#F4F3EE", fg="#1A1B1C",
                 font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w", pady=(4, 10))
        self.done_text = tk.Label(p5, text="", bg="#F4F3EE", fg="#1A1B1C",
                                  font=("Microsoft YaHei UI", 10), justify="left", anchor="w", wraplength=600)
        self.done_text.pack(fill="x", pady=6)
        self.pages["done"] = p5

        for page in self.pages.values():
            page.pack(fill="both", expand=True)
            page.pack_forget()

    # ---------- navigation ----------
    def _show(self, name: str) -> None:
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.current = name
        self._update_buttons()

    def _update_buttons(self) -> None:
        for w in self.root.winfo_children():
            pass
        # 底部按钮条
        if hasattr(self, "btnbar"):
            self.btnbar.destroy()
        self.btnbar = tk.Frame(self.root, bg="#F4F3EE")
        self.btnbar.pack(side="bottom", fill="x", padx=24, pady=(0, 16))
        self.btnbar.pack_propagate(False)
        self.btnbar.configure(height=40)
        self._btn_prev = None
        self._btn_next = None
        if self.current == "welcome":
            tk.Button(self.btnbar, text="下一步", command=self._next, bg="#2F3945", fg="white",
                      relief="flat", padx=22, font=("Microsoft YaHei UI", 10)).pack(side="right")
        elif self.current == "env":
            tk.Button(self.btnbar, text="重新检测", command=self.run_env_check, bg="#FFFFFF", fg="#1A1B1C",
                      relief="flat", highlightbackground="#C9C4B8", padx=14,
                      font=("Microsoft YaHei UI", 9)).pack(side="left")
            tk.Button(self.btnbar, text="下一步", command=self._next, bg="#2F3945", fg="white",
                      relief="flat", padx=22, font=("Microsoft YaHei UI", 10)).pack(side="right")
        elif self.current == "dir":
            tk.Button(self.btnbar, text="上一步", command=self._prev, bg="#FFFFFF", fg="#1A1B1C",
                      relief="flat", highlightbackground="#C9C4B8", padx=14,
                      font=("Microsoft YaHei UI", 9)).pack(side="left")
            tk.Button(self.btnbar, text="开始安装", command=self._install, bg="#2F3945", fg="white",
                      relief="flat", padx=22, font=("Microsoft YaHei UI", 10)).pack(side="right")
        elif self.current == "install":
            pass
        elif self.current == "done":
            tk.Button(self.btnbar, text="完成", command=self._finish, bg="#2F3945", fg="white",
                      relief="flat", padx=22, font=("Microsoft YaHei UI", 10)).pack(side="right")

    def _next(self) -> None:
        order = ["welcome", "env", "dir", "install"]
        if self.current == "env" and self.current in order:
            pass
        nxt = order[order.index(self.current) + 1]
        if nxt == "env":
            self.run_env_check()
        self._show(nxt)

    def _prev(self) -> None:
        order = ["welcome", "env", "dir"]
        self._show(order[order.index(self.current) - 1])

    def _browse(self) -> None:
        d = filedialog.askdirectory(title="选择安装位置")
        if d:
            self.install_dir.set(os.path.join(d, APP_NAME))

    def _app_size_mb(self) -> int:
        if not self.app_dir.exists():
            return 0
        total = sum(f.stat().st_size for f in self.app_dir.rglob("*") if f.is_file())
        return max(1, round(total / (1024 * 1024)))

    # ---------- env check ----------
    def run_env_check(self) -> None:
        self.wv_label.config(text="WebView2 Runtime：检测中…")
        self.vc_label.config(text="VC++ 运行库：检测中…")
        self.wv_hint.config(text="")
        self.vc_hint.config(text="")
        self.root.update_idletasks()
        wv_ok, wv_ver = check_webview2()
        vc_ok, vc_ver = check_vcredist()
        if wv_ok:
            self.wv_label.config(text=f"WebView2 Runtime：已安装（{wv_ver}）", fg="#1A1B1C")
        else:
            self.wv_label.config(text="WebView2 Runtime：未检测到", fg="#B3261E")
            self.wv_hint.config(text="ClipAtlas 需要 WebView2 Runtime（Windows 10/11 通常已自带）。\n"
                                     "国内下载地址（微软官方中文页）：\n"
                                     "https://developer.microsoft.com/zh-cn/microsoft-edge/webview2/")
        if vc_ok:
            self.vc_label.config(text=f"VC++ 运行库：已安装（{vc_ver}）", fg="#1A1B1C")
        else:
            self.vc_label.config(text="VC++ 运行库（2015-2022 x64）：未检测到", fg="#B3261E")
            self.vc_hint.config(text="建议安装 Microsoft Visual C++ 2015-2022 Redistributable (x64)。\n"
                                     "国内下载地址：\n"
                                     "https://aka.ms/vs/17/release/vc_redist.x64.exe\n"
                                     "（微软官方直链，国内可直接访问）")

    # ---------- install ----------
    def _install(self) -> None:
        if not self.app_dir.exists():
            messagebox.showerror("错误", "未找到安装源（app 目录缺失）。请重新下载完整安装包。")
            return
        target = Path(self.install_dir.get().strip())
        if not target.is_absolute():
            messagebox.showerror("错误", "请选择完整的安装目录。")
            return
        self._show("install")
        self.root.update()
        self._do_copy(target)

    def _do_copy(self, target: Path) -> None:
        def progress(copied: int, total: int) -> None:
            self.progress["value"] = copied / total * 100
            self.status.config(text=f"复制文件 {copied}/{total} …")
            self.root.update()

        try:
            self.progress["value"] = 0
            cleanup_warning = install_tree(self.app_dir, target, progress)
        except LockedFilesError as exc:
            # Preflight caught the old version still running; nothing was
            # modified, so the existing install is intact.
            self._show("dir")
            messagebox.showerror(
                "安装失败",
                f"检测到旧版 ClipAtlas 正在运行，已取消安装，现有安装未受影响。\n"
                f"请先关闭 ClipAtlas 后重试。\n{exc}")
            return
        except OSError as exc:
            self._show("dir")
            if exc.errno == errno.ENOSPC or getattr(exc, "winerror", None) in (39, 112):
                hint = "磁盘空间不足，请释放安装盘空间或选择其他磁盘。"
            elif isinstance(exc, PermissionError):
                hint = "安装目录权限不足，请选择可写目录，或关闭占用文件的程序。"
            else:
                hint = "无法完成安装，请检查安装源和目标目录。"
            messagebox.showerror("安装失败", f"{hint}\n{exc}")
            return

        self.progress["value"] = 100
        self.status.config(text="创建快捷方式…")
        self.root.update()
        notice = f"ClipAtlas 已安装到：\n{target}"
        if cleanup_warning:
            notice += f"\n{cleanup_warning}"
        while True:
            try:
                self._create_shortcuts(target)
                break
            except (OSError, subprocess.SubprocessError) as exc:
                if not messagebox.askretrycancel(
                    "快捷方式创建失败",
                    f"程序已安装，可直接运行 {target / 'ClipAtlas.exe'}。\n"
                    f"创建快捷方式失败（{type(exc).__name__}）。重试或取消跳过此步骤。",
                ):
                    notice += "\n快捷方式未全部创建，请直接运行 ClipAtlas.exe。"
                    break
        self.done_text.config(text=notice)
        self._show("done")

    def _create_shortcuts(self, target: Path) -> None:
        ps = """
            $ErrorActionPreference = 'Stop'
            $dir = $env:CLIPATLAS_SHORTCUT_DIR
            $exe = Join-Path $dir 'ClipAtlas.exe'
            $ws = New-Object -ComObject WScript.Shell
            foreach ($folder in 'Desktop', 'Programs') {
                $path = Join-Path ([Environment]::GetFolderPath($folder)) 'ClipAtlas.lnk'
                $link = $ws.CreateShortcut($path)
                $link.TargetPath = $exe
                $link.IconLocation = $exe + ',0'
                $link.WorkingDirectory = $dir
                $link.Save()
                if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'Shortcut not saved' }
            }
        """
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
            env={**os.environ, "CLIPATLAS_SHORTCUT_DIR": str(target)},
            capture_output=True, timeout=60, check=True,
        )

    def _finish(self) -> None:
        self.root.destroy()


def main() -> None:
    # PyInstaller --windowed has a bootloader bug here (tkinter window never
    # appears), so we build --console and hide the console window ourselves.
    with suppress(AttributeError, OSError):
        cw = ctypes.windll.kernel32.GetConsoleWindow()
        if cw:
            ctypes.windll.user32.ShowWindow(cw, 0)  # SW_HIDE
    root = tk.Tk()
    with suppress(AttributeError, OSError):
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    app = InstallerApp(root)
    root.after(300, app.run_env_check)
    root.mainloop()


if __name__ == "__main__":
    main()
