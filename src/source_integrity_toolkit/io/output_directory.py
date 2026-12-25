# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Owner: RUNTIME_BOUNDARY. One private directory, two complete encodings."""
from dataclasses import dataclass, field

from . import platform_linux as _linux


@dataclass(slots=True, eq=False, repr=False)
class _Stage:
    held: list = field(default_factory=list)
    chain: list = field(default_factory=list)
    uid: int = -1
    parent: int = -1
    name: str = ""
    fd: int = -1
    identity: tuple | None = None
    children: dict = field(default_factory=dict)
    complete: dict = field(default_factory=dict)
    publication: str = "not_published"


def _stage_pair(stage, parts, report, port):
    import secrets

    stage.uid, stage.chain = _linux._output_parent(parts, stage.held, port)
    stage.parent = stage.held[-1]
    for _ in range(9):
        port.charge(4)
        port.before()
        name = ".sit-stage-" + secrets.token_hex(16)
        port.check()
        if name != parts[-1] and _linux._make_stage(stage, name, port):
            break
    else:
        port.fail()
    _linux._write_child(stage, "report.json", report.to_json_bytes(), port)
    _linux._write_child(stage, "report.md", report.to_markdown_bytes(), port)
    _linux._verify_stage(stage, port)


def _finish_stage(stage, port):
    try:
        if stage.publication == "not_published":
            _linux._discard(stage)
    finally:
        _linux._release(stage.held, port)
