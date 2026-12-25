# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Native binding checks with no product transaction or caller arguments."""

import ctypes
import os
import subprocess
import sys
from pathlib import Path

import pytest

from source_integrity_toolkit.io import platform_linux as linux


def _linux_abi():
    return sys.platform == "linux" and os.name == "posix" and sys.maxsize == 2**63 - 1


def test_no_loader_on_import_help_version_or_memory():
    # Install before importing the package. A final positive control ensures
    # the hook is live; no path or library is passed to a real loader by it.
    script = """
import ctypes, sys
def guard(event, args):
    if event.startswith("ctypes."):
        raise AssertionError(event)
sys.addaudithook(guard)
from source_integrity_toolkit import audit_bundle
from source_integrity_toolkit.io import platform_linux, platform_windows
from source_integrity_toolkit.cli import main
assert main(["--help"]) == main(["--version"]) == 0
assert audit_bundle({}) is not None
try:
    sys.audit("ctypes.dlopen", None)
except AssertionError:
    pass
else:
    raise AssertionError("missing audit hook")
"""
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run([sys.executable, "-B", "-c", script], timeout=30,
                            env={**os.environ, "PYTHONPATH": str(root / "src")},
                            capture_output=True)
    assert result.returncode == 0, result.stderr


def test_exact_loader_and_layout(monkeypatch):
    original = ctypes.CDLL
    loads = []

    def load(name, **kwargs):
        assert (name, kwargs) == (None, {"use_errno": True})
        loads.append(original(name, **kwargs))
        return loads[-1]

    monkeypatch.setattr(ctypes, "CDLL", load)
    assert linux._can_bind_rename() is _linux_abi()
    assert len(loads) == int(_linux_abi())
    if loads:
        symbol = loads[0].renameat2
        assert symbol.restype is ctypes.c_int
        assert symbol.argtypes == (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                                   ctypes.c_char_p, ctypes.c_uint)


@pytest.mark.parametrize("fault", ["size", "alignment", "symbol", "loader"])
def test_bad_abi_or_missing_symbol(monkeypatch, fault):
    calls = []

    def load(name, **kwargs):
        calls.append(name)
        if fault == "loader":
            raise OSError("unavailable")
        return object()

    monkeypatch.setattr(ctypes, "CDLL", load)
    if fault in ("size", "alignment"):
        monkeypatch.setattr(ctypes, "sizeof" if fault == "size" else "alignment", lambda _: 1)
    assert linux._can_bind_rename() is False
    assert calls == ([None] if _linux_abi() and fault in ("symbol", "loader") else [])


def test_missing_linux_binding_prevents_any_open(monkeypatch):
    from source_integrity_toolkit import AuditAbort
    from source_integrity_toolkit.runtime import boundary

    calls = []

    def attempted(*args, **kwargs):
        calls.append(True)
        raise AssertionError("file access")

    with monkeypatch.context() as patch:
        patch.setattr(linux, "_can_bind_rename", lambda: False)
        patch.setattr(os, "open", attempted)
        with pytest.raises(AuditAbort) as caught:
            boundary._capture_file("/synthetic/in", "/synthetic/out")
    assert caught.value.reason_code == "execution_failed"
    assert not calls


def test_windows_workstation_gate():
    from source_integrity_toolkit.io import platform_windows as windows

    maximum = 2**63 - 1
    assert windows._workstation(10, 0, 22000, 1, maximum)
    for values in ((10, 0, 21999, 1, maximum), (10, 0, 26100, 3, maximum),
                   (10, 0, 26100, 2, maximum), (10, 0, 26100, 1, 2**31 - 1),
                   (10, 0, 26100, True, maximum), (10, 1, 26100, 1, maximum)):
        assert not windows._workstation(*values)
    actual = False
    if sys.platform == "win32":
        version = sys.getwindowsversion()
        actual = (version.product_type == 1 and version.major == 10 and version.minor == 0
                  and version.build >= 22000 and sys.maxsize == maximum)
    assert windows._windows_target() is actual
    assert windows._can_bind_windows() is actual


def test_windows_structure_offsets_and_alignment(monkeypatch):
    from source_integrity_toolkit.io import platform_windows as windows

    shapes = windows._layout()
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        assert tuple(map(ctypes.sizeof, shapes)) == (16, 48, 16, 24, 52, 16, 12, 12)
        name, attr, iosb, rename, info, token, acl, ace = shapes
        assert (name.buffer.offset, attr.name.offset, iosb.information.offset) == (8, 16, 8)
        assert (rename.root.offset, rename.length.offset, rename.name.offset) == (8, 16, 20)
        assert (info.index_low.offset, token.attributes.offset, acl.free.offset,
                ace.sid_start.offset) == (48, 8, 8, 8)
    else:
        assert shapes is None
    align = ctypes.alignment
    monkeypatch.setattr(ctypes, "alignment",
                        lambda typ: 1 if typ.__name__ == "Attributes" else align(typ))
    assert windows._layout() is None


@pytest.mark.parametrize("fault", ["loader", "missing"])
def test_windows_rejects_missing_symbols(monkeypatch, fault):
    from source_integrity_toolkit.io import platform_windows as windows

    calls = []

    def broken(name, **kwargs):
        assert kwargs == {"winmode": 0x800, "use_last_error": True}
        calls.append(name)
        if fault == "loader":
            raise OSError("private path")
        return object()

    monkeypatch.setattr(ctypes, "WinDLL", broken, raising=False)
    assert not windows._bind_windows()
    expected = ["ntdll.dll", "kernel32.dll", "advapi32.dll"]
    if sys.platform == "win32" and sys.maxsize == 2**63 - 1:
        assert calls == (expected[:1] if fault == "loader" else expected)
    else:
        assert calls == []
