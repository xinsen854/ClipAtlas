"""Protect persisted Windows secrets with current-user DPAPI, never machine scope."""

import base64
import ctypes
import sys
from ctypes import wintypes

WINDOWS = sys.platform == "win32"
_FORMAT = "dpapi-user-v1"
_UI_FORBIDDEN = 0x01


class SecretStorageError(RuntimeError):
    """Safe to display: never include file contents, keys or ciphertext."""


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def _dpapi(data: bytes, *, encrypt: bool) -> bytes:
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    transform = crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
    transform.argtypes = [
        ctypes.POINTER(_Blob),
        ctypes.c_void_p,
        ctypes.POINTER(_Blob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_Blob),
    ]
    transform.restype = wintypes.BOOL
    free = ctypes.WinDLL("kernel32").LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    buffer = ctypes.create_string_buffer(data)
    source = _Blob(len(data), ctypes.addressof(buffer))
    output = _Blob()
    try:
        if not transform(
            ctypes.byref(source), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(output)
        ):
            raise SecretStorageError("Windows 无法保护或读取密钥，请使用原 Windows 账户。")
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.memset(ctypes.addressof(buffer), 0, len(buffer))
        if output.data:
            ctypes.memset(output.data, 0, output.size)
            free(output.data)


def protect(value: str) -> dict[str, str]:
    encrypted = _dpapi(value.encode("utf-8"), encrypt=True)
    return {_FORMAT: base64.b64encode(encrypted).decode("ascii")}


def unprotect(value: dict[str, object]) -> str:
    encoded = value.get(_FORMAT)
    if not WINDOWS or len(value) != 1 or not isinstance(encoded, str) or not encoded:
        raise SecretStorageError("密钥格式不受支持，请使用保存密钥的 Windows 账户。")
    try:
        encrypted = base64.b64decode(encoded, validate=True)
        return _dpapi(encrypted, encrypt=False).decode("utf-8")
    except (ValueError, OSError):
        raise SecretStorageError("无法读取加密密钥，请检查配置文件和 Windows 账户。") from None
