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


def _output_parent(parts, held, port):
    """Pin and check every directory from the root through the output parent."""
    import os

    port.before()
    uid = os.getuid()
    port.check()
    port.before()
    if os.geteuid() != uid:
        port.fail()
    port.check()
    chain = []
    parent = None
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    for index in range(len(parts)):
        name = "/" if index == 0 else parts[index - 1]
        fd = _acquire(name, flags, parent, held, port)
        identity = _directory_id(_stat_handle(fd, port), uid, port)
        chain.append((parent, name, fd, identity))
        parent = fd
    if identity[2] != uid:
        port.fail()
    try:
        _stat_entry(parent, parts[-1], port)
    except FileNotFoundError:
        port.check()
    else:
        port.fail()
    return uid, chain


def _verify_parent(stage, port):
    for parent, name, fd, identity in reversed(stage.chain):
        if _directory_id(_stat_handle(fd, port), stage.uid, port) != identity:
            port.fail()
        if parent is not None:
            if _directory_id(_stat_entry(parent, name, port), stage.uid, port) != identity:
                port.fail()


def _private(info, uid, directory, port):
    import stat

    port.charge(6)
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid != uid or
            stat.S_IMODE(info.st_mode) != (0o700 if directory else 0o600) or
            (not directory and info.st_nlink != 1)):
        port.fail()
    return info.st_dev, info.st_ino


def _make_stage(stage, name, port):
    import os

    # Cleanup is prepaid even if the next ordinary check expires.
    port.charge(12)
    port.before()
    try:
        os.mkdir(name, mode=0o700, dir_fd=stage.parent)
    except FileExistsError:
        port.check()
        return False
    port.check()
    expected = _private(_stat_entry(stage.parent, name, port), stage.uid, True, port)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = _acquire(name, flags, stage.parent, stage.held, port)
    if _private(_stat_handle(fd, port), stage.uid, True, port) != expected:
        port.fail()
    stage.name, stage.fd, stage.identity = name, fd, expected
    return True


def _check_child(stage, name, info, identity, size, port):
    port.charge(3)
    if (_private(info, stage.uid, False, port) != identity or info.st_size != size
            or info.st_dev != stage.identity[0]):
        port.fail()


def _write_child(stage, name, data, port):
    import os

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    port.charge(14)
    child = [None]
    try:
        port.before(acquire=True)
        child[0] = os.open(name, flags, 0o600, dir_fd=stage.fd)
        port.check()
        fd = child[0]
        info = _stat_handle(fd, port)
        identity = _private(info, stage.uid, False, port)
        _check_child(stage, name, _stat_entry(stage.fd, name, port), identity, 0, port)
        stage.children[name] = identity
        offset = 0
        view = memoryview(data)
        while offset < len(data):
            count = min(len(data) - offset, 65536)
            port.charge(2 + (count + 255) // 256)
            port.before()
            written = os.write(fd, view[offset:offset + count])
            port.check()
            if type(written) is not int or not 0 < written <= count:
                port.fail()
            offset += written
        port.before()
        os.fsync(fd)
        port.check()
        final = _stat_handle(fd, port)
        _check_child(stage, name, final, identity, len(data), port)
        stage.complete[name] = _regular_id(final, port)
    finally:
        _release(child, port)


def _verify_stage(stage, port):
    import os

    _verify_parent(stage, port)
    for info in (_stat_handle(stage.fd, port), _stat_entry(stage.parent, stage.name, port)):
        if _private(info, stage.uid, True, port) != stage.identity:
            port.fail()
    port.charge(8)
    port.before()
    entries = os.listdir(stage.fd)
    port.check()
    if (len(entries) != 2 or set(entries) != {"report.json", "report.md"}
            or set(entries) != stage.complete.keys()):
        port.fail()
    for name in entries:
        info = _stat_entry(stage.fd, name, port)
        if (_private(info, stage.uid, False, port) != stage.children[name]
                or _regular_id(info, port) != stage.complete[name]):
            port.fail()


def _discard(stage):
    """Prepaid bounded cleanup; never enumerate outside a known private stage."""
    import os
    import stat

    if stage.identity is None:
        return
    current = os.stat(stage.name, dir_fd=stage.parent, follow_symlinks=False)
    held = os.fstat(stage.fd)
    for info in (current, held):
        if (not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700
                or info.st_uid != stage.uid or (info.st_dev, info.st_ino) != stage.identity):
            return
    entries = os.listdir(stage.fd)
    if len(entries) != len(stage.children) or set(entries) != stage.children.keys():
        return
    for name, expected in stage.children.items():
        info = os.stat(name, dir_fd=stage.fd, follow_symlinks=False)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != stage.uid
                or expected != (info.st_dev, info.st_ino)):
            return
    for name in stage.children:
        os.unlink(name, dir_fd=stage.fd)
    current = os.stat(stage.name, dir_fd=stage.parent, follow_symlinks=False)
    if (current.st_dev, current.st_ino) == stage.identity:
        os.rmdir(stage.name, dir_fd=stage.parent)


def _rename_once(stage, target, port):
    """Rename relative to one retained parent. Never infer a lost response."""
    import ctypes

    port.charge(6 + (4 * len(target) + 255) // 256)
    src, dst = stage.name.encode("ascii"), target.encode("utf-8", "strict")
    port.before()
    libc = ctypes.CDLL(None, use_errno=True)
    libc.renameat2.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                               ctypes.c_char_p, ctypes.c_uint)
    libc.renameat2.restype = ctypes.c_int
    port.check()
    port.before()
    stage.publication = "unknown"
    result = libc.renameat2(stage.parent, src, stage.parent, dst, 1)
    if result == 0:
        stage.publication = "published"
    else:
        if result == -1 and ctypes.get_errno() > 0:
            stage.publication = "not_published"
        port.fail()
    port.check()
