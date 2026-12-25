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
