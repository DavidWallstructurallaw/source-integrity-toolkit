# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Real target receipts from private synthetic directories, outside the tree."""

import ctypes
import errno
import json
import os
import platform
import secrets
import stat
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pytest

from source_integrity_toolkit.io import platform_linux as linux


def _filesystem(device):
    key = f"{os.major(device)}:{os.minor(device)}"
    with open("/proc/self/mountinfo", encoding="ascii", errors="replace") as mounts:
        kinds = {row.split(" - ", 1)[1].split()[0] for row in mounts if row.split()[2] == key}
    return kinds.pop() if len(kinds) == 1 else "unknown"


def _local(kind):
    return kind in ("ext4", "xfs", "btrfs", "tmpfs", "overlay")


def _close(fd, closes):
    os.close(fd)
    with pytest.raises(OSError) as caught:
        os.fstat(fd)
    assert caught.value.errno == errno.EBADF
    closes.append(True)


def _directory(stack, name, parent, closes):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_CLOEXEC,
                 dir_fd=parent)
    stack.callback(_close, fd, closes)
    assert not os.get_inheritable(fd)
    return fd


def _protected(info):
    return (stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.geteuid())
            and info.st_mode & 0o022 == 0)


@contextmanager
def _private_root(profile):
    """No path parameter; classify an unsuitable host before any creation."""
    if sys.platform != "linux" or sys.maxsize != 2**63 - 1:
        assert not linux._can_bind_rename()
        profile["result"] = "rejected-platform"
        yield None
        return
    try:
        profile["libc"] = os.confstr("CS_GNU_LIBC_VERSION") or "unknown"
    except (OSError, ValueError):
        profile["libc"] = "unknown"
    if not profile["libc"].startswith("glibc ") or os.getuid() != os.geteuid():
        profile["result"] = "rejected-host"
        yield None
        return
    path = Path.home()
    assert path.anchor == "/" and ".." not in path.parts
    closes = []
    with ExitStack() as stack:
        parent = None
        for part in path.parts:
            parent = _directory(stack, part, parent, closes)
            info = os.fstat(parent)
            if not _protected(info):
                profile["result"] = "rejected-ancestor"
                yield None
                return
        profile["filesystem"] = _filesystem(info.st_dev)
        if not _local(profile["filesystem"]):
            profile["result"] = "rejected-volume"
            yield None
            return
        name = ".sit-" + secrets.token_hex(16)
        assert not (path / name).is_relative_to(Path(__file__).resolve().parents[2])
        os.mkdir(name, mode=0o700, dir_fd=parent)
        stack.callback(os.rmdir, name, dir_fd=parent)
        fd = _directory(stack, name, parent, closes)
        info = os.fstat(fd)
        assert info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700
        profile["protected"] = True
        yield path / name, fd, closes
    profile["closed"] = len(closes)
    profile["removed"] = True


def _outcome(rc, error):
    if rc == 0:
        return "renamed"
    if rc == -1 and error == errno.EEXIST:
        return "collision"
    return "denied"


def test_profile_controls():
    for kind in ("nfs", "unknown", "cifs", "fuse", ""):
        assert not _local(kind)
    for rc, error in ((1, 0), (-1, 0), (-1, errno.ENOSYS), (-1, errno.EOPNOTSUPP),
                      (-1, errno.EINVAL), (-2, errno.EEXIST)):
        assert _outcome(rc, error) == "denied"


def _transaction(parent, closes, monkeypatch):
    libraries = []
    load = ctypes.CDLL

    def record(name, **kwargs):
        assert name is None and kwargs == {"use_errno": True}
        libraries.append(load(name, **kwargs))
        return libraries[-1]

    with monkeypatch.context() as patch:
        patch.setattr(ctypes, "CDLL", record)
        assert linux._can_bind_rename()
    rename = libraries[0].renameat2
    assert rename.argtypes == (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                               ctypes.c_char_p, ctypes.c_uint)
    assert rename.restype is ctypes.c_int

    def identity(name):
        with ExitStack() as child:
            info = os.fstat(_directory(child, name, parent, closes))
            assert _protected(info)
            return info.st_dev, info.st_ino

    names = set()
    try:
        for name in (b"source", b"other"):
            os.mkdir(name, 0o700, dir_fd=parent)
            names.add(name)
        source, other = identity(b"source"), identity(b"other")
        assert source != other
        ctypes.set_errno(0)
        rc = rename(parent, b"source", parent, b"target", 1)
        assert _outcome(rc, ctypes.get_errno()) == "renamed"
        names.remove(b"source")
        names.add(b"target")
        assert identity(b"target") == source
        with pytest.raises(FileNotFoundError):
            os.stat(b"source", dir_fd=parent, follow_symlinks=False)
        ctypes.set_errno(0)
        rc = rename(parent, b"other", parent, b"target", 1)
        assert _outcome(rc, ctypes.get_errno()) == "collision"
        assert identity(b"target") == source and identity(b"other") == other
    finally:
        for name in names:
            os.rmdir(name, dir_fd=parent)


def test_native_profile(monkeypatch, record_testsuite_property):
    profile = dict(system=sys.platform, release=platform.release(),
                   machine=platform.machine(), python=platform.python_version(),
                   implementation=platform.python_implementation(), pointer=ctypes.sizeof(ctypes.c_void_p))
    with _private_root(profile) as root:
        if root is None:
            assert profile["result"].startswith("rejected-")
        else:
            _, parent, closes = root
            _transaction(parent, closes, monkeypatch)
            assert os.listdir(parent) == []
            profile["result"] = "relative-open+rename+EEXIST+identities"
    record_testsuite_property("P5-W02-linux", json.dumps(profile, sort_keys=True))


@contextmanager
def _capture_root(record, node):
    """Every profile records a native result or an exercised refusal."""
    from source_integrity_toolkit import AuditAbort
    from source_integrity_toolkit.runtime import boundary

    profile = {"node": node}
    with _private_root(profile) as root:
        if root is None:
            assert profile["result"].startswith("rejected-")
            if sys.platform != "linux":
                with pytest.raises(AuditAbort) as caught:
                    boundary._capture_file("/synthetic/in", "/synthetic/out")
                assert caught.value.reason_code == "execution_failed"
            else:
                assert profile["result"] in ("rejected-host", "rejected-ancestor", "rejected-volume")
            yield None
        else:
            path, parent, _ = root
            assert os.listdir(parent) == []
            yield path
            assert os.listdir(parent) == []
            profile["result"] = "native"
    record("P5-W04-" + node, json.dumps(profile, sort_keys=True))


def test_windows_file_profile_refused(record_testsuite_property):
    from source_integrity_toolkit import AuditAbort
    from source_integrity_toolkit.runtime import boundary

    with pytest.raises(AuditAbort) as caught:
        boundary._capture_file(r"C:\private\input.json", r"C:\private\report")
    error = caught.value
    assert (error.reason_code, error.input_validation_state, error.publication_state) == (
        "execution_failed", "not_completed", "not_published")
    record_testsuite_property("P5-W02-windows", json.dumps({
        "system": sys.platform, "qualified": False, "result": "unsupported-refused"}))
