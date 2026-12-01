"""Diagnose NtQueryInformationThread(ThreadSystemThreadInformation) results.

Run with the interpreter under test, for example a 32-bit python.exe on
Windows Server 2022.  Mirrors get_thread_status() in
Modules/_remote_debugging/threads.c, which treats anything other than
STATUS_SUCCESS with size == sizeof(SYSTEM_THREAD_INFORMATION) as "unknown".
"""

import ctypes
import platform
import sys
from ctypes import wintypes

THREAD_QUERY_LIMITED_INFORMATION = 0x0800
THREAD_SYSTEM_THREAD_INFORMATION = 40


class CLIENT_ID(ctypes.Structure):
    _fields_ = [
        ("UniqueProcess", ctypes.c_void_p),
        ("UniqueThread", ctypes.c_void_p),
    ]


class SYSTEM_THREAD_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("Reserved1", ctypes.c_longlong * 3),
        ("Reserved2", wintypes.ULONG),
        ("StartAddress", ctypes.c_void_p),
        ("ClientId", CLIENT_ID),
        ("Priority", wintypes.LONG),
        ("BasePriority", wintypes.LONG),
        ("Reserved3", wintypes.ULONG),
        ("ThreadState", wintypes.ULONG),
        ("WaitReason", wintypes.ULONG),
    ]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
ntdll = ctypes.WinDLL("ntdll")

kernel32.OpenThread.restype = wintypes.HANDLE
kernel32.OpenThread.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
ntdll.NtQueryInformationThread.restype = ctypes.c_long
ntdll.NtQueryInformationThread.argtypes = [
    wintypes.HANDLE,
    ctypes.c_int,
    ctypes.c_void_p,
    wintypes.ULONG,
    ctypes.POINTER(wintypes.ULONG),
]

native = ctypes.sizeof(SYSTEM_THREAD_INFORMATION)
print(f"{platform.platform()} | {platform.architecture()[0]} python")
print(f"sizeof(SYSTEM_THREAD_INFORMATION) in this process: {native}")

tid = kernel32.GetCurrentThreadId()
handle = kernel32.OpenThread(THREAD_QUERY_LIMITED_INFORMATION, False, tid)
if not handle:
    sys.exit(f"OpenThread failed: {ctypes.WinError(ctypes.get_last_error())}")

# 64 is the 32-bit structure size, 80 the 64-bit one.
for length in dict.fromkeys((native, 64, 80)):
    buffer = ctypes.create_string_buffer(length)
    size = wintypes.ULONG(0)
    status = ntdll.NtQueryInformationThread(
        handle,
        THREAD_SYSTEM_THREAD_INFORMATION,
        buffer,
        length,
        ctypes.byref(size),
    )
    print(
        f"buffer={length:3}: NTSTATUS=0x{status & 0xFFFFFFFF:08X} "
        f"returned size={size.value}"
    )
    if status == 0 and length >= native:
        info = SYSTEM_THREAD_INFORMATION.from_buffer(buffer)
        print(
            f"            ThreadState={info.ThreadState} "
            f"UniqueThread={info.ClientId.UniqueThread} (expected {tid})"
        )

kernel32.CloseHandle(handle)
