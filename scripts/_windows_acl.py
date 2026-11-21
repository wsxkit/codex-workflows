"""在 Windows 上复制并核对规则文件的 DACL。"""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Iterator, Optional


_FILE_OBJECT = 1
_OWNER_SECURITY_INFORMATION = 0x00000001
_DACL_SECURITY_INFORMATION = 0x00000004
_UNPROTECTED_DACL_SECURITY_INFORMATION = 0x20000000
_PROTECTED_DACL_SECURITY_INFORMATION = 0x80000000
_DACL_PRESENT = 0x0004
_DACL_AUTO_INHERIT_REQ = 0x0100
_DACL_AUTO_INHERITED = 0x0400
_DACL_PROTECTED = 0x1000
_DACL_CONTROL = _DACL_PRESENT | _DACL_AUTO_INHERIT_REQ | _DACL_AUTO_INHERITED | _DACL_PROTECTED
_ACL_SIZE_INFORMATION = 2


class _AclHeader(ctypes.Structure):
    _fields_ = [
        ("revision", wintypes.BYTE),
        ("reserved", wintypes.BYTE),
        ("size", wintypes.WORD),
        ("ace_count", wintypes.WORD),
        ("reserved2", wintypes.WORD),
    ]


class _AclSize(ctypes.Structure):
    _fields_ = [
        ("ace_count", wintypes.DWORD),
        ("bytes_in_use", wintypes.DWORD),
        ("bytes_free", wintypes.DWORD),
    ]


@dataclass(frozen=True)
class DaclSnapshot:
    owner: bytes = field(repr=False)
    control: int
    entries: Optional[tuple[int, bytes]] = field(repr=False)


if os.name == "nt":
    _advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _pvoid = ctypes.POINTER(ctypes.c_void_p)

    _get_security = _advapi.GetNamedSecurityInfoW
    _get_security.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, _pvoid, _pvoid, _pvoid, _pvoid, _pvoid
    )
    _get_security.restype = wintypes.DWORD

    _set_security = _advapi.SetNamedSecurityInfoW
    _set_security.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    )
    _set_security.restype = wintypes.DWORD

    _get_control = _advapi.GetSecurityDescriptorControl
    _get_control.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.WORD), ctypes.POINTER(wintypes.DWORD))
    _get_control.restype = wintypes.BOOL

    _get_acl_info = _advapi.GetAclInformation
    _get_acl_info.argtypes = (ctypes.c_void_p, ctypes.POINTER(_AclSize), wintypes.DWORD, wintypes.DWORD)
    _get_acl_info.restype = wintypes.BOOL

    _sid_length = _advapi.GetLengthSid
    _sid_length.argtypes = (ctypes.c_void_p,)
    _sid_length.restype = wintypes.DWORD

    _free = _kernel.LocalFree
    _free.argtypes = (ctypes.c_void_p,)
    _free.restype = ctypes.c_void_p


def _win_error(path: Path, code: int) -> OSError:
    error = ctypes.WinError(code)
    error.filename = str(path)
    return error


def _acl_entries(path: Path, address: int) -> tuple[int, bytes]:
    size = _AclSize()
    if not _get_acl_info(address, ctypes.byref(size), ctypes.sizeof(size), _ACL_SIZE_INFORMATION):
        raise _win_error(path, ctypes.get_last_error())

    header = _AclHeader.from_address(address)
    header_size = ctypes.sizeof(header)
    if not header_size <= size.bytes_in_use <= header.size or size.ace_count != header.ace_count:
        raise ValueError(f"无法核对 Windows 文件的 DACL：{path}")

    # 只比较有效 ACE 字节及 ACL 版本，忽略缓冲区末尾未使用的空间。
    return header.revision, ctypes.string_at(address + header_size, size.bytes_in_use - header_size)


@contextmanager
def _read_dacl(path: Path) -> Iterator[tuple[DaclSnapshot, Optional[int]]]:
    if os.name != "nt":
        raise OSError("读取 Windows DACL 需要在 Windows 上运行。")

    owner = ctypes.c_void_p()
    acl = ctypes.c_void_p()
    descriptor = ctypes.c_void_p()
    status = _get_security(
        str(path), _FILE_OBJECT, _OWNER_SECURITY_INFORMATION | _DACL_SECURITY_INFORMATION,
        ctypes.byref(owner), None, ctypes.byref(acl), None, ctypes.byref(descriptor),
    )
    if status:
        raise _win_error(path, status)

    try:
        control = wintypes.WORD()
        revision = wintypes.DWORD()
        if not _get_control(descriptor, ctypes.byref(control), ctypes.byref(revision)):
            raise _win_error(path, ctypes.get_last_error())
        if not control.value & _DACL_PRESENT or owner.value is None:
            raise ValueError(f"无法核对 Windows 文件的所有者或 DACL：{path}")

        # NULL DACL 允许访问，空 DACL 无 ACE。两者必须分别比较。
        entries = None if acl.value is None else _acl_entries(path, acl.value)
        owner_sid = ctypes.string_at(owner.value, _sid_length(owner))
        yield DaclSnapshot(owner_sid, control.value & _DACL_CONTROL, entries), acl.value
    finally:
        _free(descriptor)


def _set_dacl(path: Path, address: Optional[int], control: int) -> None:
    inheritance = (
        _PROTECTED_DACL_SECURITY_INFORMATION if control & _DACL_PROTECTED
        else _UNPROTECTED_DACL_SECURITY_INFORMATION
    )
    status = _set_security(
        str(path), _FILE_OBJECT, _DACL_SECURITY_INFORMATION | inheritance, None, None, address, None,
    )
    if status:
        raise _win_error(path, status)


def read_dacl(path: Path) -> DaclSnapshot:
    """读取可比较的文件所有者、DACL 控制位和 ACE。"""
    with _read_dacl(path) as (snapshot, _):
        return snapshot


def copy_dacl(source: Path, destination: Path) -> None:
    """向新建的临时文件或备份复制 DACL。无法原样保留时中止。"""
    with _read_dacl(source) as (original, address):
        existing = read_dacl(destination)
        if original.owner != existing.owner:
            raise ValueError(f"无法保留 Windows 文件所有者：{source}")
        if original == existing:
            return

        _set_dacl(destination, address, original.control)
        if read_dacl(destination) != original:
            raise ValueError(f"无法保留 Windows 文件的 DACL：{source}")
