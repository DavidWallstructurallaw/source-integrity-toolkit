# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Check real descriptor transactions under a private test root."""
import os
import re
import secrets
import stat
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from source_integrity_toolkit.io import output_directory as output
from source_integrity_toolkit.runtime import boundary, resources
from test_file_equivalence import _root


@contextmanager
def _pair(record, name):
    with _root(record, name) as root:
        if root is None:
            yield None
            return
        path = root / "case.json"
        path.write_bytes(b'{"private":0}')
        try:
            req, doc, owner = boundary._render_file(str(path), str(root / "result"))
            port = resources._OutputPort(owner)
            stage = output._Stage()
            try:
                yield SimpleNamespace(root=root, stage=stage, port=port, doc=doc,
                                      parts=req.destination.components, owner=owner)
            finally:
                output._finish_stage(stage, port)
            assert not stage.held and path.read_bytes() == b'{"private":0}'
        finally:
            path.unlink()


def _stage(pair):
    output._stage_pair(pair.stage, pair.parts, pair.doc, pair.port)


def test_private_pair_and_short_writes(monkeypatch, record_testsuite_property):
    with _pair(record_testsuite_property, "staging") as pair:
        if pair is None:
            return
        actual = os.write
        used = pair.owner.used
        with monkeypatch.context() as patch:
            patch.setattr(os, "write", lambda fd, raw: actual(fd, raw[:23]))
            _stage(pair)
        assert pair.owner.used > used
        path = pair.root / pair.stage.name
        assert re.fullmatch(r"\.sit-stage-[a-f0-9]{32}", path.name)
        assert stat.S_IMODE(path.stat().st_mode) == 0o700
        assert not (pair.root / "result").exists()
        for name, raw in (("report.json", pair.doc.to_json_bytes()),
                          ("report.md", pair.doc.to_markdown_bytes())):
            file = path / name
            assert stat.S_IMODE(file.stat().st_mode) == 0o600
            assert file.read_bytes() == raw
    assert not path.exists()


@pytest.mark.parametrize("kind", ["zero", "space", "flush", "close", "extra", "swapped"])
def test_failed_second_child(monkeypatch, record_testsuite_property, kind):
    with _pair(record_testsuite_property, "second-" + kind) as pair:
        if pair is None:
            return
        actual = {"zero": "write", "space": "write", "close": "close"}.get(kind, "fsync")
        original = getattr(os, actual)
        calls = []

        def fail_second(*args):
            calls.append(True)
            if len(calls) != 2:
                return original(*args)
            if kind == "zero":
                return 0
            if kind in ("swapped", "extra"):
                root = pair.root / pair.stage.name
                if kind == "extra":
                    (root / "foreign").touch()
                else:
                    (root / "report.json").rename(root / "old")
                    (root / "report.json").symlink_to(pair.root / "case.json")
                return original(*args)
            if kind == "close":
                original(*args)
            raise OSError("synthetic")

        with monkeypatch.context() as patch:
            patch.setattr(os, actual, fail_second)
            with pytest.raises(OSError):
                _stage(pair)
        assert len(calls) >= 2 and not (pair.root / "result").exists()
        path = pair.root / pair.stage.name
        if kind == "extra":
            output._linux._discard(pair.stage)
            assert (path / "foreign").exists()
            (path / "foreign").unlink()
        if kind == "swapped":
            output._linux._discard(pair.stage)
            assert (path / "report.json").is_symlink()
            (path / "report.json").unlink()
            (path / "old").rename(path / "report.json")
    assert not path.exists()


def test_collision_limit(monkeypatch, record_testsuite_property):
    with _pair(record_testsuite_property, "collisions") as pair:
        if pair is None:
            return
        occupied = pair.root / (".sit-stage-" + "f" * 32)
        occupied.write_bytes(b"keep")
        attempts = []
        try:
            def same(n):
                attempts.append(n)
                return "f" * 32
            with monkeypatch.context() as patch:
                patch.setattr(secrets, "token_hex", same)
                with pytest.raises(OSError):
                    _stage(pair)
            assert attempts == [16] * 9
            assert occupied.read_bytes() == b"keep"
        finally:
            occupied.unlink()


@pytest.mark.parametrize("mode", [0o200, 0o077])
def test_effective_private_modes(monkeypatch, record_testsuite_property, mode):
    with _pair(record_testsuite_property, "mode-" + str(mode)) as pair:
        if pair is None:
            return
        original = os.mkdir

        def changed(name, *args, **kwargs):
            original(name, *args, **kwargs)
            os.chmod(pair.root / name, 0o700 ^ mode)

        with monkeypatch.context() as patch:
            patch.setattr(os, "mkdir", changed)
            with pytest.raises(OSError):
                _stage(pair)
        residue, = pair.root.glob(".sit-stage-*")
        assert not list(residue.iterdir()) and pair.stage.identity is None
        residue.rmdir()


def test_restrictive_umask_never_writes(monkeypatch, record_testsuite_property):
    with _pair(record_testsuite_property, "umask") as pair:
        if pair is None:
            return
        old = os.umask(0o600)
        try:
            with pytest.raises(OSError):
                _stage(pair)
        finally:
            assert os.umask(old) == 0o600
        residue, = pair.root.glob(".sit-stage-*")
        residue.chmod(0o700)
        assert not list(residue.iterdir())
        residue.rmdir()
