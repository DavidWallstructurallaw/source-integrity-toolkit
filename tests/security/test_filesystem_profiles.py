# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Real target receipts from private synthetic directories, outside the tree."""

import ctypes
import errno
import json
import os
import platform
import secrets
import stat
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pytest

from source_integrity_toolkit.io import platform_linux as linux


def _filesystem(device):
    key = f"{os.major(device)}:{os.minor(device)}"
    with open("/proc/self/mountinfo", encoding="ascii", errors="replace") as mounts:
        kinds = {row.split(" - ", 1)[1].split()[0] for row in mounts if row.split()[2] == key}
    return kinds.pop() if len(kinds) == 1 else "unknown"


def _local(kind):
    return kind in ("ext4", "xfs", "btrfs", "tmpfs", "overlay")


def _close(fd, closes):
    os.close(fd)
    with pytest.raises(OSError) as caught:
        os.fstat(fd)
    assert caught.value.errno == errno.EBADF
    closes.append(True)


def _directory(stack, name, parent, closes):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_CLOEXEC,
                 dir_fd=parent)
    stack.callback(_close, fd, closes)
    assert not os.get_inheritable(fd)
    return fd


def _protected(info):
    return (stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.geteuid())
            and info.st_mode & 0o022 == 0)


@contextmanager
def _private_root(profile):
    """No path parameter; classify an unsuitable host before any creation."""
    if sys.platform != "linux" or sys.maxsize != 2**63 - 1:
        assert not linux._can_bind_rename()
        profile["result"] = "rejected-platform"
        yield None
        return
    try:
        profile["libc"] = os.confstr("CS_GNU_LIBC_VERSION") or "unknown"
    except (OSError, ValueError):
        profile["libc"] = "unknown"
    if not profile["libc"].startswith("glibc ") or os.getuid() != os.geteuid():
        profile["result"] = "rejected-host"
        yield None
        return
    path = Path.home()
    assert path.anchor == "/" and ".." not in path.parts
    closes = []
    with ExitStack() as stack:
        parent = None
        for part in path.parts:
            parent = _directory(stack, part, parent, closes)
            info = os.fstat(parent)
            if not _protected(info):
                profile["result"] = "rejected-ancestor"
                yield None
                return
        profile["filesystem"] = _filesystem(info.st_dev)
        if not _local(profile["filesystem"]):
            profile["result"] = "rejected-volume"
            yield None
            return
        name = ".sit-" + secrets.token_hex(16)
        assert not (path / name).is_relative_to(Path(__file__).resolve().parents[2])
        os.mkdir(name, mode=0o700, dir_fd=parent)
        stack.callback(os.rmdir, name, dir_fd=parent)
        fd = _directory(stack, name, parent, closes)
        info = os.fstat(fd)
        assert info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700
        profile["protected"] = True
        yield path / name, fd, closes
    profile["closed"] = len(closes)
    profile["removed"] = True


def _outcome(rc, error):
    if rc == 0:
        return "renamed"
    if rc == -1 and error == errno.EEXIST:
        return "collision"
    return "denied"


def test_profile_controls():
    for kind in ("nfs", "unknown", "cifs", "fuse", ""):
        assert not _local(kind)
    for rc, error in ((1, 0), (-1, 0), (-1, errno.ENOSYS), (-1, errno.EOPNOTSUPP),
                      (-1, errno.EINVAL), (-2, errno.EEXIST)):
        assert _outcome(rc, error) == "denied"


def _transaction(parent, closes, monkeypatch):
    libraries = []
    load = ctypes.CDLL

    def record(name, **kwargs):
        assert name is None and kwargs == {"use_errno": True}
        libraries.append(load(name, **kwargs))
        return libraries[-1]

    with monkeypatch.context() as patch:
        patch.setattr(ctypes, "CDLL", record)
        assert linux._can_bind_rename()
    rename = libraries[0].renameat2
    assert rename.argtypes == (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                               ctypes.c_char_p, ctypes.c_uint)
    assert rename.restype is ctypes.c_int

    def identity(name):
        with ExitStack() as child:
            info = os.fstat(_directory(child, name, parent, closes))
            assert _protected(info)
            return info.st_dev, info.st_ino

    names = set()
    try:
        for name in (b"source", b"other"):
            os.mkdir(name, 0o700, dir_fd=parent)
            names.add(name)
        source, other = identity(b"source"), identity(b"other")
        assert source != other
        ctypes.set_errno(0)
        rc = rename(parent, b"source", parent, b"target", 1)
        assert _outcome(rc, ctypes.get_errno()) == "renamed"
        names.remove(b"source")
        names.add(b"target")
        assert identity(b"target") == source
        with pytest.raises(FileNotFoundError):
            os.stat(b"source", dir_fd=parent, follow_symlinks=False)
        ctypes.set_errno(0)
        rc = rename(parent, b"other", parent, b"target", 1)
        assert _outcome(rc, ctypes.get_errno()) == "collision"
        assert identity(b"target") == source and identity(b"other") == other
    finally:
        for name in names:
            os.rmdir(name, dir_fd=parent)


def test_native_profile(monkeypatch, record_testsuite_property):
    profile = dict(system=sys.platform, release=platform.release(),
                   machine=platform.machine(), python=platform.python_version(),
                   implementation=platform.python_implementation(), pointer=ctypes.sizeof(ctypes.c_void_p))
    with _private_root(profile) as root:
        if root is None:
            assert profile["result"].startswith("rejected-")
        else:
            _, parent, closes = root
            _transaction(parent, closes, monkeypatch)
            assert os.listdir(parent) == []
            profile["result"] = "relative-open+rename+EEXIST+identities"
    record_testsuite_property("P5-W02-linux", json.dumps(profile, sort_keys=True))


@contextmanager
def _capture_root(record, node):
    """Every profile records a native result or an exercised refusal."""
    from source_integrity_toolkit import AuditAbort
    from source_integrity_toolkit.runtime import boundary

    profile = {"node": node}
    with _private_root(profile) as root:
        if root is None:
            assert profile["result"].startswith("rejected-")
            if sys.platform != "linux":
                with pytest.raises(AuditAbort) as caught:
                    boundary._capture_file("/synthetic/in", "/synthetic/out")
                assert caught.value.reason_code == "execution_failed"
            else:
                assert profile["result"] in ("rejected-host", "rejected-ancestor", "rejected-volume")
            yield None
        else:
            path, parent, _ = root
            assert os.listdir(parent) == []
            yield path
            assert os.listdir(parent) == []
            profile["result"] = "native"
    record("P5-W04-" + node, json.dumps(profile, sort_keys=True))


# W02: synthetic directories only. No product dispatch or caller path.
def _windows_local_ntfs(fstype, guid_path, flags):
    import re

    return (fstype == "NTFS" and flags & 8 == 8
            and re.match(r"^\\\\\?\\Volume\{[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}"
                         r"[0-9a-fA-F]{12}\}\\", guid_path) is not None)


def _windows_qualification(workstation, machine, build_target, fstype, guid_path, flags):
    return (workstation is True and machine == "AMD64" and build_target == "win-amd64"
            and _windows_local_ntfs(fstype, guid_path, flags))


def test_windows_volume_and_architecture_controls():
    good = [True, "AMD64", "win-amd64", "NTFS",
            "\\\\?\\Volume{01234567-89ab-cdef-0123-456789abcdef}\\", 8]
    assert _windows_qualification(*good)
    for i, value in ((0, False), (1, "ARM64"), (2, "win32"), (3, "ReFS"),
                     (4, "\\\\server\\share\\"), (4, "C:\\"), (5, 0)):
        changed = good.copy()
        changed[i] = value
        assert not _windows_qualification(*changed)


def _windows_libraries(monkeypatch, windows):
    # Capture exactly the P09 library objects and ctypes classes. The probe
    # would otherwise risk exercising a different prototype or second loader.
    expected = ("ntdll.dll", "kernel32.dll", "advapi32.dll")
    libraries = []
    shapes = []
    loader, layout = ctypes.WinDLL, windows._layout

    def record(name, **kwargs):
        assert name == expected[len(libraries)]
        assert kwargs == {"winmode": 0x800, "use_last_error": True}
        libraries.append(loader(name, **kwargs))
        return libraries[-1]

    def types():
        shapes.append(layout())
        return shapes[-1]

    with monkeypatch.context() as patch:
        patch.setattr(ctypes, "WinDLL", record)
        patch.setattr(windows, "_layout", types)
        assert windows._bind_windows()
    assert len(libraries) == 3 and len(shapes) == 1
    return (*libraries, shapes[0])


_P, _U, _W = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint16
_ref = ctypes.byref


def _require_native(ok, operation, code=None):
    if not ok:
        if code is None:
            code = ctypes.get_last_error()
        raise AssertionError(f"Windows probe: {operation} ({code})")


class _WindowsProbe:
    """Handle and allocation ownership for one private, disposable W02 test."""
    def __init__(self, bindings, receipt):
        self.nt, self.kernel, self.security, layouts = bindings
        (self.String, self.Attributes, self.Io, self.Rename, self.Info,
         self.User, self.Acl, self.Ace) = layouts
        self.receipt = receipt
        self.acquired = self.closed = self.allocated = self.freed = 0
        self.created = set()

    def _close(self, handle):
        _require_native(self.kernel.CloseHandle(handle), "CloseHandle")
        self.closed += 1

    def _keep(self, stack, handle):
        _require_native(handle.value not in (None, _P(-1).value), "missing handle", 0)
        stack.callback(self._close, handle)
        self.acquired += 1
        return handle

    def _free(self, allocation):
        _require_native(self.kernel.LocalFree(allocation) is None, "LocalFree")
        self.freed += 1

    def _allocated(self, stack, allocation):
        assert allocation.value
        stack.callback(self._free, allocation)
        self.allocated += 1

    def _identity(self, stack):
        a = self.security
        thread = _P()
        ctypes.set_last_error(0)
        if a.OpenThreadToken(self.kernel.GetCurrentThread(), 8, True, _ref(thread)):
            self._keep(stack, thread)
            raise AssertionError("Windows probe: impersonation")
        _require_native(ctypes.get_last_error() == 1008, "thread token")
        proc = _P()
        _require_native(a.OpenProcessToken(self.kernel.GetCurrentProcess(), 8, _ref(proc)),
                        "process token")
        self._keep(stack, proc)
        count = _U()
        ctypes.set_last_error(0)
        assert not a.GetTokenInformation(proc, 1, None, 0, _ref(count))
        _require_native(ctypes.get_last_error() == 122, "token sizing")
        assert ctypes.sizeof(self.User) <= count.value <= 4096
        self.token_data = ctypes.create_string_buffer(count.value)
        _require_native(a.GetTokenInformation(proc, 1, self.token_data, len(self.token_data),
                                              _ref(count)), "token data")
        assert ctypes.sizeof(self.User) <= count.value <= len(self.token_data)
        self.sid = self.User.from_buffer(self.token_data).sid
        start = ctypes.cast(self.token_data, _P).value
        assert start + ctypes.sizeof(self.User) <= self.sid <= start + count.value - 8
        assert a.IsValidSid(self.sid)
        self.sid_size = a.GetLengthSid(self.sid)
        assert 8 <= self.sid_size <= 68 and self.sid + self.sid_size <= start + count.value
        sid_text = _P()
        _require_native(a.ConvertSidToStringSidW(self.sid, _ref(sid_text)), "SID conversion")
        self._allocated(stack, sid_text)
        text = ctypes.cast(sid_text, ctypes.c_wchar_p).value
        self.descriptor = _P()
        _require_native(a.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            "O:" + text + "D:P(A;;FA;;;" + text + ")", 1, _ref(self.descriptor), None),
            "private descriptor")
        self._allocated(stack, self.descriptor)
        assert a.IsValidSecurityDescriptor(self.descriptor)
        self.receipt["process_sid_checked"] = True

    def _protected(self, handle):
        a = self.security
        with ExitStack() as stack:
            owner, acl, desc = _P(), _P(), _P()
            rc = a.GetSecurityInfo(handle, 1, 5, _ref(owner), None, _ref(acl), None, _ref(desc))
            _require_native(rc == 0, "GetSecurityInfo", rc)
            self._allocated(stack, desc)
            assert a.IsValidSecurityDescriptor(desc) and owner.value and acl.value
            control, revision = _W(), _U()
            _require_native(a.GetSecurityDescriptorControl(desc, _ref(control), _ref(revision)),
                            "descriptor control")
            assert revision.value == 1 and control.value & 0x1004 == 0x1004
            assert a.IsValidSid(owner) and a.EqualSid(owner, self.sid)
            assert a.IsValidAcl(acl)
            size = self.Acl()
            _require_native(a.GetAclInformation(acl, _ref(size), ctypes.sizeof(size), 2),
                            "ACL size")
            assert size.count == 1 and 8 + ctypes.sizeof(self.Ace) <= size.used <= 65535
            first = _P()
            _require_native(a.GetAce(acl, 0, _ref(first)), "GetAce")
            assert acl.value + 8 <= first.value <= acl.value + size.used - ctypes.sizeof(self.Ace)
            ace = self.Ace.from_address(first.value)
            assert (ace.kind, ace.flags, ace.mask) == (0, 0, 0x1F01FF)
            assert ace.size == 8 + self.sid_size and first.value + ace.size <= acl.value + size.used
            sid = first.value + self.Ace.sid_start.offset
            assert a.IsValidSid(sid) and a.EqualSid(sid, self.sid)
        self.receipt["private_dacl_checked"] = True

    def _directory(self, stack, parent, name, *, create=False, writable=False, verify=False):
        # Root is the trusted local drive. Every following name is relative.
        if parent is None:
            assert len(name) == 7 and name.startswith("\\??\\") and name.endswith(":\\")
            assert name[4] in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        else:
            assert name not in ("", ".", "..") and not any(c in name for c in "\\/:\0")
        n = len(name.encode("utf-16-le"))
        assert 0 < n <= 65532
        storage = ctypes.create_unicode_buffer(name, n // 2 + 1)
        counted = self.String(n, n + 2, ctypes.cast(storage, _P))
        attrs = self.Attributes(ctypes.sizeof(self.Attributes), parent, ctypes.pointer(counted),
                                0x40, self.descriptor if create else None, None)
        iosb, out = self.Io(), _P()
        rights = 0x1200A0  # SYNCHRONIZE, READ_CONTROL, READ_ATTRIBUTES, TRAVERSE
        if writable:
            rights |= 4  # add subdirectory
        if create:
            rights |= 0x10000  # DELETE for rename and handle-only disposal
        status = self.nt.NtCreateFile(
            _ref(out), rights, _ref(attrs), _ref(iosb), None, 0, 7 if verify else 3,
            2 if create else 1, 0x200021, None, 0)
        _require_native(status == 0, "NtCreateFile", status)
        self._keep(stack, out)
        if create:
            # Both the kernel result and its action must certify creation.
            _require_native(not iosb.status_or_pointer and iosb.information == 2,
                            "unconfirmed creation", int(iosb.information))
            self.created.add(out.value)
            stack.callback(self._dispose, out)
        else:
            assert iosb.information == 1
        assert not iosb.status_or_pointer
        identity = self._info(out)
        if create or verify:
            self._protected(out)
        return out, identity

    def _info(self, handle):
        k = self.kernel
        assert k.GetFileType(handle) == 1
        info = self.Info()
        _require_native(k.GetFileInformationByHandle(handle, _ref(info)), "file information")
        # Directory, no reparse, offline or recall-on-access attributes.
        assert info.attributes & 0x441410 == 0x10
        fs = ctypes.create_unicode_buffer(32)
        flags, serial = _U(), _U()
        _require_native(k.GetVolumeInformationByHandleW(
            handle, None, 0, _ref(serial), None, _ref(flags), fs, len(fs)), "volume information")
        buf = ctypes.create_unicode_buffer(32768)
        n = k.GetFinalPathNameByHandleW(handle, buf, len(buf), 1)
        _require_native(0 < n < len(buf), "volume GUID")
        assert _windows_local_ntfs(fs.value, buf.value, flags.value)
        self.target_volume = _windows_qualification(
            self.workstation, self.machine, self.arch, fs.value, buf.value, flags.value)
        assert info.volume == serial.value and (info.index_low or info.index_high)
        self.receipt["filesystem"] = "local-NTFS"
        return info.volume, info.index_high, info.index_low

    def _dispose(self, handle):
        # FILE_DISPOSITION_INFO.DeleteFile = TRUE. The handle identifies only
        # an empty directory created by this probe, even after a rename.
        if handle.value not in self.created:
            raise AssertionError("unowned directory")
        self.created.remove(handle.value)
        delete = ctypes.c_ubyte(1)  # FILE_DISPOSITION_INFO.BOOLEAN, not BOOL
        _require_native(self.kernel.SetFileInformationByHandle(handle, 4, _ref(delete),
                                                               ctypes.sizeof(delete)), "dispose")
        self.receipt["disposed"] += 1

    def _rename(self, handle, parent, collision, *, compact=False):
        encoded = "target".encode("utf-16-le")
        buf = ctypes.create_string_buffer(ctypes.sizeof(self.Rename) + len(encoded))
        rename = self.Rename.from_buffer(buf)
        rename.root = parent.value
        rename.length = len(encoded)
        offset = self.Rename.name.offset
        buf[offset:offset + len(encoded)] = encoded
        assert rename.flags == 0 and buf[offset + len(encoded):][:2] == b"\0\0"
        ctypes.set_last_error(0)
        size = offset + len(encoded) + 2 if compact else len(buf)
        assert parent.value and rename.root == parent.value and rename.length == 12
        assert buf[20:32] == encoded and size in (34, 36)
        ok = self.kernel.SetFileInformationByHandle(handle, 3, buf, size)
        error = ctypes.get_last_error()
        self.receipt["collision" if collision else "initial"] = {
            "ok": bool(ok), "error": 0 if ok else error, "bytes": size,
            "parent_handle": True, "replace": False, "name_bytes": rename.length,
        }
        if collision:
            _require_native(not ok and error in (80, 183), "collision", error)
            self.receipt["collision_code"] = error
        else:
            _require_native(ok, "relative rename", error)
            self.receipt["renamed"] = True

    def run(self, machine, arch, workstation, *, compact=False, separate_parent=False):
        self.machine, self.arch, self.workstation = machine, arch, workstation
        self.receipt["disposed"] = 0
        home = Path.home()
        assert home.is_absolute() and len(home.drive) == 2 and home.drive.endswith(":")
        assert len(home.parts) > 1 and not home.is_relative_to(Path(__file__).resolve().parents[2])
        with ExitStack() as stack:
            self._identity(stack)
            parent, _ = self._directory(stack, None, "\\??\\" + home.anchor)
            for index, part in enumerate(home.parts[1:], 1):
                parent, _ = self._directory(stack, parent, part, writable=index == len(home.parts) - 1)
            base = parent
            dirname = ".sit-" + secrets.token_hex(16)
            parent, parent_id = self._directory(stack, base, dirname, create=True, writable=True)
            target_parent = parent
            if separate_parent:
                # Keep the original non-delete-sharing owner handle live.
                # The additional relative open requests only traverse, read
                # attributes/control and synchronize, with no DELETE access.
                target_parent, checked = self._directory(stack, base, dirname, verify=True)
                assert checked == parent_id and target_parent.value != parent.value
            source, src_id = self._directory(stack, parent, "source", create=True, writable=True)
            other, other_id = self._directory(stack, parent, "other", create=True)
            assert src_id != other_id
            before = self.closed
            with ExitStack() as child:
                self._directory(child, source, "child", create=True)
            assert self.closed == before + 1 and self.receipt["disposed"] == 1
            self.receipt["child_closed_before_rename"] = True

            def selected(name):
                with ExitStack() as opened:
                    _, identity = self._directory(opened, parent, name, verify=True)
                    return identity

            assert selected("source") == src_id and selected("other") == other_id
            self._rename(source, target_parent, False, compact=compact)
            assert selected("target") == src_id
            self._rename(other, target_parent, True, compact=compact)
            assert selected("target") == src_id and selected("other") == other_id
            self.receipt["identities_preserved"] = True
        assert self.acquired == self.closed and self.allocated == self.freed
        assert not self.created and self.receipt["disposed"] == 4
        self.receipt.update(handles_closed=self.closed, allocations_freed=self.freed)


def test_windows_native_profile(monkeypatch, record_testsuite_property):
    """Component observation on Server; only workstation evidence may qualify."""
    import sysconfig
    from source_integrity_toolkit.io import platform_windows as windows

    receipt = dict(system=sys.platform, python=platform.python_version(),
                   implementation=platform.python_implementation(), qualified=False)
    if sys.platform != "win32" or sys.maxsize != 2**63 - 1:
        assert not windows._can_bind_windows() and not windows._bind_windows()
        receipt["result"] = "rejected-platform"
    else:
        version = sys.getwindowsversion()
        machine = platform.machine().upper()
        arch = sysconfig.get_platform().lower()
        receipt.update(machine=machine, interpreter=arch, build=version.build,
                       product_type=version.product_type, pointer=ctypes.sizeof(_P))
        workstation = windows._windows_target()
        assert windows._can_bind_windows() is workstation
        if (machine, arch) != ("AMD64", "win-amd64"):
            assert not _windows_qualification(workstation, machine, arch, "NTFS", "", 8)
            receipt["result"] = "rejected-architecture"
        elif not workstation and version.product_type not in (2, 3):
            assert not windows._can_bind_windows()
            receipt["result"] = "rejected-version"
        else:
            probe = _WindowsProbe(_windows_libraries(monkeypatch, windows), receipt)
            try:
                probe.run(machine, arch, workstation)
            except Exception:
                receipt.update(result="failed", handles_opened=probe.acquired,
                               handles_closed=probe.closed, allocations=probe.allocated,
                               allocations_freed=probe.freed)
                record_testsuite_property("P5-W02-windows", json.dumps(receipt, sort_keys=True))
                raise
            assert probe.target_volume is workstation
            if workstation:
                assert receipt["implementation"] == "CPython" and sys.version_info[:2] in (
                    (3, 11), (3, 13))
                receipt.update(result="workstation-native", qualified=True)
            else:
                assert not windows._can_bind_windows()
                receipt["result"] = "server-component-only"
    record_testsuite_property("P5-W02-windows", json.dumps(receipt, sort_keys=True))


def test_disposition_rejects_unowned_handles():
    # No kernel object, platform simulation or OS operation: refusal must
    # precede even access to SetFileInformationByHandle.
    from source_integrity_toolkit.io import platform_windows as windows

    if ctypes.sizeof(_P) == 8:
        probe = _WindowsProbe((None, None, None, windows._layout()), {"disposed": 0})
        with pytest.raises(AssertionError, match="unowned directory"):
            probe._dispose(_P(77))
        assert not probe.created and probe.receipt["disposed"] == 0
    else:
        assert windows._layout() is None and not windows._can_bind_windows()


@pytest.mark.parametrize("variant", ["shorter-buffer", "separate-parent"])
def test_relative_rename_controls(variant, monkeypatch, record_testsuite_property):
    """Independent controls; neither a fallback nor a substitute for the gate."""
    import sysconfig
    from source_integrity_toolkit.io import platform_windows as windows

    row = {"control": variant, "qualified": False}
    if sys.platform != "win32" or sys.maxsize != 2**63 - 1:
        assert not windows._bind_windows()
        row["result"] = "rejected-platform"
    else:
        machine, arch = platform.machine().upper(), sysconfig.get_platform().lower()
        if (machine, arch) != ("AMD64", "win-amd64"):
            assert not _windows_qualification(False, machine, arch, "NTFS", "", 8)
            row["result"] = "rejected-architecture"
        elif not windows._windows_target() and sys.getwindowsversion().product_type not in (2, 3):
            assert not windows._can_bind_windows()
            row["result"] = "rejected-version"
        else:
            probe = _WindowsProbe(_windows_libraries(monkeypatch, windows), row)
            try:
                probe.run(machine, arch, windows._windows_target(),
                          compact=variant == "shorter-buffer",
                          separate_parent=variant == "separate-parent")
                row["result"] = "control-success"
            except AssertionError:
                # Only the already observed invalid-parameter result is an
                # expected negative control. The primary test still fails.
                assert row.get("initial", {}).get("error") == 87
                assert row.get("child_closed_before_rename") and "collision" not in row
                row["result"] = "control-error-87"
            finally:
                row.update(handles_opened=probe.acquired, handles_closed=probe.closed,
                           allocations=probe.allocated, allocations_freed=probe.freed)
                record_testsuite_property("W02-control-" + variant, json.dumps(row, sort_keys=True))
            assert row["disposed"] == 4 and not probe.created
            assert probe.acquired == probe.closed and probe.allocated == probe.freed
            return
    record_testsuite_property("W02-control-" + variant, json.dumps(row, sort_keys=True))
