# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""File invocation must finish validation before accessing either locator."""

import builtins
import ctypes
import json
import logging
import os
from pathlib import Path

import pytest

from source_integrity_toolkit import AuditUsageError
from source_integrity_toolkit.runtime import boundary, resources


def test_callers_cannot_supply_protocols():
    calls = []

    class Caller:
        def trip(self, *args, **kwargs):
            calls.append("called")
            raise AssertionError("caller protocol")

        __eq__ = __str__ = __repr__ = __bool__ = __iter__ = __fspath__ = trip

        def __hash__(self):
            calls.append("hash")
            return hash("raw_file_digest")

    class Text(str):
        __eq__ = __str__ = __len__ = __iter__ = Caller.trip
        __hash__ = Caller.__hash__

    class Options(dict):
        items = __len__ = __iter__ = Caller.trip

    hostile = Caller()
    bad_keys = [{hostile: True}, {Text("raw_file_digest"): True}]
    calls.clear()
    for value in (hostile, Text("/case"), Path("/case"), b"/case", None, 0, []):
        for src, dst in ((value, "/case"), ("/case", value)):
            with pytest.raises(AuditUsageError):
                boundary._begin_file(src, dst)
    for options in (hostile, Options(), *bad_keys, {"raw_file_digest": hostile}):
        with pytest.raises(AuditUsageError):
            boundary._begin_file("/in", "/out", options)
    assert not calls


def test_lexical_rejection_has_no_effect(monkeypatch, capsys):
    fixtures = Path(__file__).parents[1] / "fixtures/adversarial/phase5_file_cases.json"
    paths = json.loads(fixtures.read_text(encoding="utf-8"))["paths"]
    attempts = []

    def forbidden(*args, **kwargs):
        attempts.append(True)
        raise AssertionError("unexpected effect")

    with monkeypatch.context() as patch:
        for owner, names in ((builtins, ("open",)), (ctypes, ("CDLL", "WinDLL")),
                             (os, ("open", "stat", "lstat", "listdir", "readlink", "mkdir")),
                             (logging.Logger, ("_log",))):
            for name in names:
                if hasattr(owner, name):
                    patch.setattr(owner, name, forbidden)
        for value in (*paths, "/a\ud800", "C:\\a\udfff"):
            for src, dst in ((value, "/ok"), ("/ok", value)):
                with pytest.raises(AuditUsageError):
                    boundary._begin_file(src, dst)
        for value in ("/a/b", "C:\\a\\b"):
            name = boundary._local_name(value, resources._new_analysis_budget())
            assert name.components == ("a", "b")
    assert not attempts
    assert capsys.readouterr() == ("", "")


def _cases(group):
    fixtures = Path(__file__).parents[1] / "fixtures/adversarial/phase5_file_cases.json"
    return json.loads(fixtures.read_text(encoding="utf-8"))["capture"][group]


def _read_at(path):
    return boundary._capture_file(str(path), str(path.parent / "new-report"))


def _denied(path, reason="execution_failed"):
    from source_integrity_toolkit import AuditAbort

    with pytest.raises(AuditAbort) as caught:
        _read_at(path)
    error = caught.value
    assert (error.input_validation_state, error.publication_state) == ("not_completed", "not_published")
    assert error.reason_code == reason
    assert error.__context__ is error.__cause__ is None
    assert str(path) not in repr(error) + str(error)


def test_exact_byte_capture_and_limit(record_testsuite_property, monkeypatch):
    from test_filesystem_profiles import _capture_root

    with _capture_root(record_testsuite_property, "L01") as root:
        if root is None:
            return
        path = root / "input"
        read = os.read
        for size in _cases("sizes"):
            data = (bytes(range(256)) * ((size + 255) // 256))[:size]
            path.write_bytes(data)
            calls = 0

            def counted(fd, n):
                nonlocal calls
                assert 0 < n <= 256
                calls += 1
                return read(fd, min(n, 7) if size == 257 else n)

            try:
                with monkeypatch.context() as patch:
                    patch.setattr(os, "read", counted)
                    if size > 16_777_216:
                        _denied(path, "resource_limit_reached")
                        assert calls == 0
                    else:
                        request, actual, budget = _read_at(path)
                        assert actual == data and type(actual) is bytes
                        assert not request.digest and budget.input_state == "not_completed"
                        chunk = 7 if size == 257 else 256
                        assert calls == (size + chunk - 1) // chunk + 1
                assert path.read_bytes() == data
            finally:
                path.unlink()


def test_non_regular_and_untrusted_ancestors(monkeypatch, record_testsuite_property):
    import stat
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    from test_filesystem_profiles import _capture_root

    original, inspect = os.open, os.stat
    with _capture_root(record_testsuite_property, "unsafe") as root:
        if root is None:
            return
        for kind in _cases("non_regular") + _cases("parents"):
            with TemporaryDirectory(dir=root) as tmp:
                base = Path(tmp)
                parent = base / "a" / "b"
                parent.mkdir(parents=True)
                target = parent / "data"
                if kind == "leaf-link":
                    (parent / "other").write_bytes(b"private")
                    target.symlink_to("other")
                elif kind == "directory":
                    target.mkdir()
                elif kind == "fifo":
                    os.mkfifo(target)
                elif kind == "socket":
                    # A filesystem socket inode is sufficient; no listener,
                    # IPC, address-length limit or networking is needed.
                    os.mknod(target, stat.S_IFSOCK | 0o600)
                    assert stat.S_ISSOCK(target.lstat().st_mode)
                else:
                    target.write_bytes(b"private")
                    if kind == "writable":
                        (base / "a").chmod(0o777)
                    elif kind in ("first-link", "nested-link"):
                        selected = (base / "a") if kind == "first-link" else parent
                        selected.rename(selected.with_name("real"))
                        selected.symlink_to("real", target_is_directory=True)
                    else:
                        assert kind == "device"
                data_opens = []

                def observe(name, flags, **kwargs):
                    if not flags & os.O_DIRECTORY:
                        data_opens.append(name)
                    return original(name, flags, **kwargs)

                def metadata(name, **kwargs):
                    if name == "data" and kind == "device":
                        return SimpleNamespace(st_mode=stat.S_IFCHR)
                    return inspect(name, **kwargs)

                with monkeypatch.context() as patch:
                    patch.setattr(os, "open", observe)
                    patch.setattr(os, "stat", metadata)
                    _denied(target)
                assert not data_opens


def test_identity_and_change_checks(monkeypatch, record_testsuite_property):
    from tempfile import TemporaryDirectory
    from test_filesystem_profiles import _capture_root

    original, read = os.open, os.read
    with _capture_root(record_testsuite_property, "race") as root:
        if root is None:
            return
        for kind in _cases("changes"):
            with TemporaryDirectory(dir=root) as tmp:
                parent = Path(tmp) / "selected"
                parent.mkdir()
                target = parent / "data"
                target.write_bytes(b"first")
                alternate = parent / "next"
                alternate.write_bytes(b"other")
                changed = False

                def opening(name, flags, **kwargs):
                    nonlocal changed
                    if name == "data" and kind == "swap-before-open":
                        alternate.replace(target)
                        changed = True
                    return original(name, flags, **kwargs)

                def reading(fd, size):
                    nonlocal changed
                    assert kind != "swap-before-open"
                    data = read(fd, size)
                    if not changed:
                        if kind == "swap-after-read":
                            alternate.replace(target)
                        elif kind == "swap-parent":
                            parent.rename(parent.with_name("old"))
                            parent.mkdir()
                        elif kind == "rewrite":
                            target.write_bytes(b"other")
                            os.utime(target, ns=(1_000_000_000, 1_000_000_000))
                        elif kind == "shrink":
                            target.write_bytes(b"a")
                        else:
                            assert kind == "grow"
                            target.write_bytes(b"longer")
                        changed = True
                    return data

                with monkeypatch.context() as patch:
                    patch.setattr(os, "open", opening)
                    patch.setattr(os, "read", reading)
                    _denied(target)
                assert changed
