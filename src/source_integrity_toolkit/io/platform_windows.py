# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Reserved RUNTIME_BOUNDARY slot. Windows file auditing is unsupported.

There is deliberately no native loader or transaction in this module.
"""


def _can_bind_windows():
    return False
