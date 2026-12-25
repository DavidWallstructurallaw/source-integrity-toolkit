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


def _stat_entry(parent, name, port):
    import os

    port.charge(1 + (4 * len(name) + 255) // 256)
    port.before()
    info = os.stat(name, dir_fd=parent, follow_symlinks=False)
    port.check()
    return info


def _stat_handle(fd, port):
    import os

    port.before()
    info = os.fstat(fd)
    port.check()
    return info


def _acquire(name, flags, parent, held, port):
    import os

    # Reserve a slot and the close before the syscall. Record ownership
    # before the post-call deadline check, including on cancellation.
    port.charge(1 + (4 * len(name) + 255) // 256)
    held.append(None)
    port.before(acquire=True)
    held[-1] = os.open(name, flags, dir_fd=parent)
    port.check()
    return held[-1]


def _release(held, port):
    import os

    # A previous stop cannot veto cleanup. Continue even after an error;
    # never retry close on an ambiguous file descriptor.
    first = None
    while held:
        fd = held.pop()
        if fd is None:
            continue
        for step in ("before", "close", "after"):
            try:
                if step == "close":
                    os.close(fd)
                elif first is None:
                    port.check()
            except (Exception, KeyboardInterrupt) as exc:
                if first is None:
                    first = exc
    if first is not None:
        raise first from None


def _directory_id(info, uid, port):
    import stat

    port.charge(4)
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, uid)
            or stat.S_IMODE(info.st_mode) & 0o022):
        port.fail()
    return info.st_dev, info.st_ino, info.st_uid, info.st_mode


def _regular_id(info, port):
    import stat

    port.charge(7)
    if not stat.S_ISREG(info.st_mode):
        port.fail()
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _read_chunk(fd, count, port):
    import os

    port.charge(1)  # read pass, at most one block
    port.before()
    data = os.read(fd, count)
    port.check()
    if type(data) is not bytes or len(data) > count:
        port.fail()
    return data


def _contents(fd, size, port):
    """Bound both allocation and every read by the verified initial size."""
    from ..contracts.execution import _byte_work

    port.expect(size)
    _byte_work(port, size, 1)
    buf = bytearray(size)
    port.check()
    offset = 0
    while offset < size:
        data = _read_chunk(fd, min(256, size - offset), port)
        if not data:
            port.fail()
        port.received(len(data))
        port.charge(2)
        buf[offset:offset + len(data)] = data
        offset += len(data)
    extra = _read_chunk(fd, 1, port)
    if extra:
        port.received(1)
        port.fail()
    # Prepay the single bounded freeze, without registering bytes twice.
    _byte_work(port, size, 1)
    raw = bytes(buf)
    port.check()
    return raw


def _walk_and_read(parts, held, port):
    import os

    port.before()
    uid = os.getuid()
    port.check()
    port.before()
    effective = os.geteuid()
    port.check()
    port.charge(1)
    if uid != effective:
        port.fail()
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    parent = None
    parents = []
    for index in range(len(parts)):
        name = "/" if index == 0 else parts[index - 1]
        fd = _acquire(name, flags | os.O_DIRECTORY, parent, held, port)
        identity = _directory_id(_stat_handle(fd, port), uid, port)
        parents.append((parent, name, fd, identity))
        parent = fd

    leaf = parts[-1]
    entry = _stat_entry(parent, leaf, port)
    expected = _regular_id(entry, port)
    port.expect(entry.st_size)
    fd = _acquire(leaf, flags | os.O_NONBLOCK, parent, held, port)
    if _regular_id(_stat_handle(fd, port), port) != expected:
        port.fail()
    raw = _contents(fd, entry.st_size, port)
    if (_regular_id(_stat_handle(fd, port), port) != expected or
            _regular_id(_stat_entry(parent, leaf, port), port) != expected):
        port.fail()
    for ancestor, name, directory, identity in reversed(parents):
        if _directory_id(_stat_handle(directory, port), uid, port) != identity:
            port.fail()
        if ancestor is not None:
            selected = _stat_entry(ancestor, name, port)
            if _directory_id(selected, uid, port) != identity:
                port.fail()
    return raw


def _capture_linux(parts, port):
    """Read only the runtime's checked, single-component names."""
    port.before()
    available = _can_bind_rename()
    port.check()
    if not available:
        port.fail()
    held = []
    try:
        data = _walk_and_read(parts, held, port)
    except BaseException:
        try:
            _release(held, port)
        except (Exception, KeyboardInterrupt):
            # The original stop takes precedence. All closes were attempted.
            pass
        raise
    _release(held, port)
    return data
