# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Private Windows capability checks. Owner: RUNTIME_BOUNDARY.

The version gate, the ABI and a separately observed local NTFS transaction
are distinct requirements. No product file operation is enabled here.
"""


def _workstation(major, minor, build, product, maximum):
    return (all(type(n) is int for n in (major, minor, build, product, maximum))
            and major == 10 and minor == 0 and build >= 22000
            and product == 1 and maximum == 2**63 - 1)


def _windows_target():
    import sys

    if sys.platform != "win32":
        return False
    v = sys.getwindowsversion()
    return _workstation(v.major, v.minor, v.build, v.product_type, sys.maxsize)


def _layout():
    """LLP64 fields at native offsets, without any packing overrides."""
    import ctypes

    handle = ctypes.c_void_p
    word = ctypes.c_uint16
    dword = ctypes.c_uint32

    class UnicodeString(ctypes.Structure):
        _fields_ = (("length", word), ("maximum", word), ("buffer", handle))

    class Attributes(ctypes.Structure):
        _fields_ = (("length", dword), ("root", handle),
                    ("name", ctypes.POINTER(UnicodeString)), ("flags", dword),
                    ("descriptor", handle), ("qos", handle))

    class IoResult(ctypes.Structure):
        _fields_ = (("status_or_pointer", handle), ("information", ctypes.c_size_t))

    class Rename(ctypes.Structure):
        # The flags union is zeroed, including ReplaceIfExists.
        _fields_ = (("flags", dword), ("root", handle), ("length", dword),
                    ("name", word * 1))

    class FileInfo(ctypes.Structure):
        _fields_ = (("attributes", dword), ("times", dword * 6), ("volume", dword),
                    ("size_high", dword), ("size_low", dword), ("links", dword),
                    ("index_high", dword), ("index_low", dword))

    class TokenUser(ctypes.Structure):
        _fields_ = (("sid", handle), ("attributes", dword))

    class AclSize(ctypes.Structure):
        _fields_ = (("count", dword), ("used", dword), ("free", dword))

    class AllowAce(ctypes.Structure):
        _fields_ = (("kind", ctypes.c_ubyte), ("flags", ctypes.c_ubyte),
                    ("size", word), ("mask", dword), ("sid_start", dword))

    for scalar, width in ((handle, 8), (ctypes.c_size_t, 8), (ctypes.c_int32, 4),
                          (dword, 4), (word, 2), (ctypes.c_ubyte, 1)):
        if ctypes.sizeof(scalar) != width or ctypes.alignment(scalar) != width:
            return None
    for structure, size, alignment, offsets in (
            (UnicodeString, 16, 8, (UnicodeString.length.offset, UnicodeString.maximum.offset,
                                    UnicodeString.buffer.offset) == (0, 2, 8)),
            (Attributes, 48, 8, (Attributes.length.offset, Attributes.root.offset,
                                Attributes.name.offset, Attributes.flags.offset,
                                Attributes.descriptor.offset, Attributes.qos.offset)
             == (0, 8, 16, 24, 32, 40)),
            (IoResult, 16, 8, IoResult.information.offset == 8),
            (Rename, 24, 8, (Rename.root.offset, Rename.length.offset, Rename.name.offset)
             == (8, 16, 20)),
            (FileInfo, 52, 4, (FileInfo.volume.offset, FileInfo.index_high.offset,
                              FileInfo.index_low.offset) == (28, 44, 48)),
            (TokenUser, 16, 8, TokenUser.attributes.offset == 8),
            (AclSize, 12, 4, AclSize.used.offset == 4),
            (AllowAce, 12, 4, (AllowAce.mask.offset, AllowAce.sid_start.offset) == (4, 8))):
        if not offsets or ctypes.sizeof(structure) != size or ctypes.alignment(structure) != alignment:
            return None
    return UnicodeString, Attributes, IoResult, Rename, FileInfo, TokenUser, AclSize, AllowAce


def _bind_windows():
    """Check fixed system symbols only. A component probe may run on Server."""
    import sys

    if sys.platform != "win32" or sys.maxsize != 2**63 - 1:
        return False
    try:
        import ctypes

        layouts = _layout()
        if layouts is None or ctypes.sizeof(ctypes.c_wchar) != 2:
            return False
        _, attributes, iosb, _, file_info, _, _, _ = layouts
        ptr = ctypes.c_void_p
        out = ctypes.POINTER(ptr)
        word, dword = ctypes.c_uint16, ctypes.c_uint32
        pw, pd = ctypes.POINTER(word), ctypes.POINTER(dword)
        boolean = ctypes.c_int32
        wide = ctypes.POINTER(ctypes.c_wchar)
        ntdll = ctypes.WinDLL("ntdll.dll", winmode=0x800, use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32.dll", winmode=0x800, use_last_error=True)
        advapi32 = ctypes.WinDLL("advapi32.dll", winmode=0x800, use_last_error=True)

        ntdll.NtCreateFile.argtypes = (out, dword, ctypes.POINTER(attributes), ctypes.POINTER(iosb),
                                      ctypes.POINTER(ctypes.c_int64), dword, dword, dword,
                                      dword, ptr, dword)
        ntdll.NtCreateFile.restype = ctypes.c_int32

        kernel32.GetCurrentProcess.argtypes = ()
        kernel32.GetCurrentProcess.restype = ptr
        kernel32.GetCurrentThread.argtypes = ()
        kernel32.GetCurrentThread.restype = ptr
        kernel32.GetFileType.argtypes = (ptr,)
        kernel32.GetFileType.restype = dword
        kernel32.GetFileInformationByHandle.argtypes = (ptr, ctypes.POINTER(file_info))
        kernel32.GetFileInformationByHandle.restype = boolean
        kernel32.GetVolumeInformationByHandleW.argtypes = (ptr, wide, dword, pd, pd, pd, wide, dword)
        kernel32.GetVolumeInformationByHandleW.restype = boolean
        kernel32.GetFinalPathNameByHandleW.argtypes = (ptr, wide, dword, dword)
        kernel32.GetFinalPathNameByHandleW.restype = dword
        kernel32.SetFileInformationByHandle.argtypes = (ptr, ctypes.c_int32, ptr, dword)
        kernel32.SetFileInformationByHandle.restype = boolean
        kernel32.CloseHandle.argtypes = (ptr,)
        kernel32.CloseHandle.restype = boolean
        kernel32.LocalFree.argtypes = (ptr,)
        kernel32.LocalFree.restype = ptr

        advapi32.OpenProcessToken.argtypes = (ptr, dword, out)
        advapi32.OpenProcessToken.restype = boolean
        advapi32.OpenThreadToken.argtypes = (ptr, dword, boolean, out)
        advapi32.OpenThreadToken.restype = boolean
        advapi32.GetTokenInformation.argtypes = (ptr, ctypes.c_int32, ptr, dword, pd)
        advapi32.GetTokenInformation.restype = boolean
        advapi32.GetSecurityInfo.argtypes = (ptr, ctypes.c_int32, dword, out, out, out, out, out)
        advapi32.GetSecurityInfo.restype = dword
        advapi32.GetSecurityDescriptorControl.argtypes = (ptr, pw, pd)
        advapi32.GetSecurityDescriptorControl.restype = boolean
        advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = (
            ctypes.c_wchar_p, dword, out, pd)
        advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = boolean
        advapi32.ConvertSidToStringSidW.argtypes = (ptr, out)
        advapi32.ConvertSidToStringSidW.restype = boolean
        advapi32.EqualSid.argtypes = (ptr, ptr)
        advapi32.EqualSid.restype = boolean
        advapi32.IsValidSid.argtypes = (ptr,)
        advapi32.IsValidSid.restype = boolean
        advapi32.GetLengthSid.argtypes = (ptr,)
        advapi32.GetLengthSid.restype = dword
        advapi32.GetAclInformation.argtypes = (ptr, ptr, dword, ctypes.c_int32)
        advapi32.GetAclInformation.restype = boolean
        advapi32.GetAce.argtypes = (ptr, dword, out)
        advapi32.GetAce.restype = boolean
        advapi32.IsValidAcl.argtypes = (ptr,)
        advapi32.IsValidAcl.restype = boolean
        advapi32.IsValidSecurityDescriptor.argtypes = (ptr,)
        advapi32.IsValidSecurityDescriptor.restype = boolean
    except (ImportError, AttributeError, OSError, TypeError, ValueError, OverflowError):
        return False
    return True


def _can_bind_windows():
    return _windows_target() and _bind_windows()
