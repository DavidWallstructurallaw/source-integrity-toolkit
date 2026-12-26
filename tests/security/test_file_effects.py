# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Observe descriptor ownership and deterministic faults at real syscall sites."""

import errno
import json
import os
from contextlib import contextmanager

import pytest

from source_integrity_toolkit import AuditAbort, AuditCancelled
from source_integrity_toolkit.runtime import boundary, resources
from test_filesystem_profiles import _capture_root


@contextmanager
def _instrument(monkeypatch, path, *, fault=None, cancel=False, expire=False):
    """Wrap the actual OS without changing platform, path resolution or identity."""
    names = ("open", "fstat", "stat", "read", "getuid", "geteuid", "close")
    originals = {name: getattr(os, name) for name in names}
    opened, closed, calls, selected = [], [], [], []
    now = 1

    def raise_stop():
        if cancel:
            raise KeyboardInterrupt("private marker")
        raise OSError("private marker")

    def observe(name):
        def wrapper(*args, **kwargs):
            nonlocal now
            calls.append(name)
            at_fault = len(calls) == fault
            if at_fault and name != "close" and not expire:
                raise_stop()
            if name == "open":
                component, flags = args
                assert component == path.parts[len(opened)]
                assert kwargs["dir_fd"] == (opened[-1] if opened else None)
                required = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
                required |= os.O_NONBLOCK if component == path.name else os.O_DIRECTORY
                assert flags == required
            elif name == "stat":
                assert kwargs["follow_symlinks"] is False
                assert args[0] in path.parts[1:]
                assert kwargs["dir_fd"] in opened
            elif name == "read":
                assert args[0] == opened[-1] and selected == [path.name]
            value = originals[name](*args, **kwargs)
            if name == "open":
                opened.append(value)
                assert not os.get_inheritable(value)
                if args[0] == path.name:
                    selected.append(args[0])
            if name == "close":
                closed.append(args[0])
            if at_fault:
                if expire:
                    now += 60_000_000_001
                else:
                    raise_stop()
            return value
        return wrapper

    with monkeypatch.context() as patch:
        if expire:
            patch.setattr(resources, "monotonic_ns", lambda: now)
        for name in names:
            patch.setattr(os, name, observe(name))
        yield calls
    assert closed == opened[::-1]
    for fd in opened:
        with pytest.raises(OSError) as caught:
            os.fstat(fd)
        assert caught.value.errno == errno.EBADF
    if fault is None:
        assert selected == [path.name] and len(opened) == len(path.parts)
    else:
        assert len(calls) >= fault
        assert set(calls[fault:]) <= {"close"}


def test_each_native_call(monkeypatch, record_testsuite_property, capsys, caplog):
    with _capture_root(record_testsuite_property, "effects") as root:
        if root is None:
            return
        path = root / "private-marker"
        payload = b'{"locator":"/must/not/open"}' + bytes(range(256))
        path.write_bytes(payload)
        source, destination = str(path), str(root / "output")
        try:
            with _instrument(monkeypatch, path) as baseline:
                _, captured, _ = boundary._capture_file(source, destination)
                assert captured == payload
            for index, name in enumerate(baseline, 1):
                for mode in ("failure", "cancel", "deadline"):
                    expected = AuditCancelled if mode == "cancel" else AuditAbort
                    with _instrument(monkeypatch, path, fault=index, cancel=mode == "cancel",
                                     expire=mode == "deadline") as calls:
                        with pytest.raises(expected) as caught:
                            boundary._capture_file(source, destination)
                    assert calls[index - 1] == name
                    error = caught.value
                    assert error.__context__ is error.__cause__ is None
                    assert (error.input_validation_state, error.publication_state) == (
                        "not_completed", "not_published")
                    assert "private" not in repr(error) + str(error)
                    if mode != "cancel":
                        assert error.reason_code == (
                            "execution_failed" if mode == "failure" else "resource_limit_reached")
                    assert path.read_bytes() == payload and list(root.iterdir()) == [path]
            record_testsuite_property("P5-W04-faults", json.dumps(
                {"sites": len(baseline), "injections": len(baseline) * 3,
                 "calls": baseline, "all_closed": True}))
            assert capsys.readouterr() == ("", "")
            assert not caplog.records
        finally:
            path.unlink()


def test_drive_paths_never_start_a_file_transaction(monkeypatch, capsys):
    import ctypes

    from source_integrity_toolkit import AuditUsageError
    from source_integrity_toolkit.io import platform_linux, platform_windows

    effects = []

    def forbidden(*args, **kwargs):
        effects.append(True)
        raise AssertionError("unexpected file operation")

    with monkeypatch.context() as patch:
        for owner, name in ((ctypes, "CDLL"), (ctypes, "WinDLL"),
                            (platform_linux, "_capture_linux"),
                            (platform_windows, "_can_bind_windows"),
                            (os, "open"), (os, "mkdir"), (os, "stat")):
            patch.setattr(owner, name, forbidden, raising=False)
        src, dst = r"C:\private\in", r"C:\private\out"
        for paths in ((src, dst), ("/in", dst), (src, "/out")):
            with pytest.raises(AuditAbort) as caught:
                boundary._capture_file(*paths, {"raw_file_digest": True})
            exc = caught.value
            assert (exc.reason_code, exc.input_validation_state,
                    exc.publication_state) == ("execution_failed", "not_completed", "not_published")
        for paths in ((src, r"C:\NUL"), (r"C:\..\x", dst)):
            with pytest.raises(AuditUsageError):
                boundary._capture_file(*paths)
    assert not effects
    assert capsys.readouterr() == ("", "")
