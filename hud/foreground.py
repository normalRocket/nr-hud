# -*- coding: utf-8 -*-
"""前台窗口进程名检测（只读，用来在前台不是游戏时隐藏 HUD）。"""
from __future__ import annotations

import ctypes
import ntpath
from ctypes import wintypes

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32

_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
]
_kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def foreground_process_name(hwnd=None) -> str:
    """返回当前前台窗口进程的可执行文件名（如 StarCitizen.exe）；拿不到返回空串。"""
    try:
        if hwnd is None:
            hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return ""
        pid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        h = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buf))
            if _kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return ntpath.basename(buf.value)
            return ""
        finally:
            _kernel32.CloseHandle(h)
    except Exception:
        return ""


def foreground_window_title(hwnd=None) -> str:
    """当前前台窗口标题；拿不到返回空串。"""
    try:
        if hwnd is None:
            hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return ""
        buf = ctypes.create_unicode_buffer(512)
        _user32.GetWindowTextW(hwnd, buf, 512)
        return buf.value
    except Exception:
        return ""


def normalize_process_name(value) -> str:
    """'\"C:\\game\\StarCitizen.exe\"' -> 'StarCitizen.exe'。"""
    s = str(value or "").strip().strip('"').strip("'")
    if not s:
        return ""
    return ntpath.basename(s.replace("/", "\\"))


def process_matches(foreground_name: str, configured_name: str) -> bool:
    """前台可执行文件名是否就是配置的游戏进程；'.exe' 可写可不写，不区分大小写。"""
    fg = normalize_process_name(foreground_name)
    want = normalize_process_name(configured_name)
    if not want:
        return True
    if not fg:
        return False
    if fg.lower().endswith(".exe"):
        fg = fg[:-4]
    if want.lower().endswith(".exe"):
        want = want[:-4]
    return fg.lower() == want.lower()
