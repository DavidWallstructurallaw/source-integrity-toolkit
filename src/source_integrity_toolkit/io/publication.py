# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Owner: RUNTIME_BOUNDARY. Single directory commit for a verified pair."""
from . import platform_linux as _linux
from .output_directory import _finish_stage, _stage_pair


def _publish(stage, parts, report, port):
    if stage.held or stage.identity is not None or stage.publication != "not_published":
        port.fail()
    try:
        _stage_pair(stage, parts, report, port)
        _linux._verify_stage(stage, port)
        _linux._rename_once(stage, parts[-1], port)
    except BaseException:
        try:
            _finish_stage(stage, port)
        except (Exception, KeyboardInterrupt):
            # The first stop remains authoritative. Never retry a close or a
            # commit, and do not remove anything on an uncertain outcome.
            pass
        raise
    _finish_stage(stage, port)
    port.check()
