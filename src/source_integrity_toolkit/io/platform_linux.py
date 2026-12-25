# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Private Linux adapter. Owner: RUNTIME_BOUNDARY.

Capability discovery binds only the active process image. The ABI check
cannot certify libc provenance, a particular mount or a future operation.
"""


def _can_bind_rename():
    import os
    import sys

    if os.name != "posix" or sys.platform != "linux" or sys.maxsize != (1 << 63) - 1:
        return False
    try:
        import ctypes

        for scalar, width in ((ctypes.c_int, 4), (ctypes.c_uint, 4),
                              (ctypes.c_char_p, 8), (ctypes.c_void_p, 8)):
            if ctypes.sizeof(scalar) != width or ctypes.alignment(scalar) != width:
                return False
        libc = ctypes.CDLL(None, use_errno=True)
        libc.renameat2.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                                   ctypes.c_char_p, ctypes.c_uint)
        libc.renameat2.restype = ctypes.c_int
    except (ImportError, AttributeError, OSError, TypeError, ValueError, OverflowError):
        return False
    return True
