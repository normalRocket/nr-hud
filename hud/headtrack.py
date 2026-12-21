# -*- coding: utf-8 -*-
"""只读接入 opentrack 的 FreeTrack 2.0 Enhanced 共享内存 (FT_SharedMem)。

布局来自 opentrack freetrackclient/fttypes.h：
  FTHeap { FTData data; int32 GameID; union table[8]; int32 GameID2; } 共 108 字节
  FTData 前 36 字节：uint32 DataID; int32 CamWidth; int32 CamHeight;
                     float Yaw, Pitch, Roll, X, Y, Z;（角度单位弧度）
  Yaw 正=向左，Pitch 正=向上，Roll 正=向左（FreeTrack 注释）。
"""
from __future__ import annotations

import ctypes
import math
import struct
import time

FT_HEAP_NAME = b"FT_SharedMem"
FILE_MAP_READ = 0x0004
HEAP_SIZE = 108
FLOAT_FMT = struct.Struct("<Iii6f")


class FreeTrackReader:
    def __init__(self):
        self._k32 = None
        self._handle = None
        self._view = None
        self._last_try = 0.0
        self._last_data_id = None
        self._session_failed = False

    def _load(self):
        if self._k32 is not None:
            return self._k32
        try:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenFileMappingA.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_char_p]
            k.OpenFileMappingA.restype = ctypes.c_void_p
            k.MapViewOfFile.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32,
                                        ctypes.c_uint32, ctypes.c_size_t]
            k.MapViewOfFile.restype = ctypes.c_void_p
            k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
            k.UnmapViewOfFile.restype = ctypes.c_int
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            k.CloseHandle.restype = ctypes.c_int
            self._k32 = k
        except Exception:
            self._k32 = None
        return self._k32

    def _open(self):
        k = self._load()
        if k is None:
            return False
        h = k.OpenFileMappingA(FILE_MAP_READ, 0, FT_HEAP_NAME)
        if not h:
            return False
        view = k.MapViewOfFile(ctypes.c_void_p(h), FILE_MAP_READ, 0, 0, HEAP_SIZE)
        if not view:
            k.CloseHandle(ctypes.c_void_p(h))
            return False
        self._handle = h
        self._view = view
        return True

    def close(self):
        if self._k32 is not None:
            if self._view:
                try:
                    self._k32.UnmapViewOfFile(ctypes.c_void_p(self._view))
                except Exception:
                    pass
            if self._handle:
                try:
                    self._k32.CloseHandle(ctypes.c_void_p(self._handle))
                except Exception:
                    pass
        self._view = None
        self._handle = None
        self._last_data_id = None

    def read(self):
        """返回 dict(yaw, pitch, roll, x, y, z, data_id)（角度已转成度）；不可用返回 None。"""
        now = time.time()
        if self._view is None:
            if now - self._last_try < 0.5:
                return None
            self._last_try = now
            if not self._open():
                return None
        try:
            raw = ctypes.string_at(self._view, HEAP_SIZE)
            data_id, cam_w, cam_h, yaw, pitch, roll, tx, ty, tz = FLOAT_FMT.unpack_from(raw, 0)
        except Exception:
            self.close()
            return None
        # 截断/异常值：opentrack 刚启动或重定中心时偶发 ±180° 之类的跳变
        def finite(x):
            return isinstance(x, float) and math.isfinite(x)
        if not (finite(yaw) and finite(pitch) and finite(roll)):
            return None
        # FreeTrack 写的是弧度；照原样换算成度，不做角度范围过滤（人不在镜头前时的大角度是真实的）
        yaw_d = math.degrees(yaw)
        pitch_d = math.degrees(pitch)
        roll_d = math.degrees(roll)
        self._last_data_id = data_id
        return {
            "data_id": data_id,
            "yaw": yaw_d,
            "pitch": pitch_d,
            "roll": roll_d,
            "x": tx,
            "y": ty,
            "z": tz,
            "cam_w": cam_w,
            "cam_h": cam_h,
        }


def _focal_px(fov_vertical_deg: float, screen_h: int) -> float:
    try:
        fov = float(fov_vertical_deg)
    except (TypeError, ValueError):
        fov = 85.0
    fov = max(20.0, min(170.0, fov))
    return (screen_h / 2.0) / math.tan(math.radians(fov) / 2.0)


def _tan(deg):
    if not math.isfinite(deg):
        return 0.0
    v = math.tan(math.radians(deg))
    if not math.isfinite(v):
        return 0.0
    # 90° 附近 tan 会顶到极大值，钳一下只是防止 Tk 坐标溢出，正常角度不受影响
    return max(-1.0e5, min(1.0e5, v))


def head_to_hud_transform(yaw_deg: float, pitch_deg: float, roll_deg: float,
                          fov_vertical_deg: float, screen_w: int, screen_h: int):
    """把头部 yaw/pitch/roll（度）换算成 HUD 的屏幕变换。

    返回 (dx_px, dy_px, roll_out_deg, visible)。
    游戏用垂直 FOV；针孔投影焦距（像素） f = (H/2) / tan(FOV_v/2)。
    屏幕水平方向与垂直方向每弧度对应的像素数相同：x 也直接用 f。
    dx = f*tan(yaw)，dy = f*tan(pitch)（符号由调用方先乘 sign）；
    机头方向在摄像机背后（cos(yaw)*cos(pitch) <= 0）时 visible=False，整幅 HUD 隐藏。
    roll_out_deg 是整幅 HUD 在屏幕内绕屏幕中心旋转的角度（正值=顺时针）。
    """
    f = _focal_px(fov_vertical_deg, screen_h)
    try:
        yaw_deg = float(yaw_deg)
        pitch_deg = float(pitch_deg)
    except (TypeError, ValueError):
        return 0.0, 0.0, 0.0, False
    if not (math.isfinite(yaw_deg) and math.isfinite(pitch_deg)):
        return 0.0, 0.0, 0.0, False
    yr = math.radians(yaw_deg)
    pr = math.radians(pitch_deg)
    depth = math.cos(yr) * math.cos(pr)
    # 90° 之外机头在背后/侧面之后，透视投影无效，HUD 不该出现
    if depth <= 1e-6:
        return 0.0, 0.0, 0.0, False
    dx = f * _tan(yaw_deg)
    dy = f * _tan(pitch_deg)
    try:
        roll_out = float(roll_deg)
        if not math.isfinite(roll_out):
            roll_out = 0.0
    except (TypeError, ValueError):
        roll_out = 0.0
    return dx, dy, roll_out, True


def head_to_screen_offset(yaw_deg: float, pitch_deg: float, fov_vertical_deg: float,
                          screen_w: int, screen_h: int) -> tuple[float, float]:
    """兼容旧调用：只返回 yaw/pitch 的像素平移，不考虑可见性。"""
    dx, dy, _roll, _vis = head_to_hud_transform(yaw_deg, pitch_deg, 0.0, fov_vertical_deg,
                                                screen_w, screen_h)
    if _vis:
        return dx, dy
    f = _focal_px(fov_vertical_deg, screen_h)
    dx = f * _tan(yaw_deg)
    dy = f * _tan(pitch_deg)
    return dx, dy
