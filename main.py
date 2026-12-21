# -*- coding: utf-8 -*-
"""HUD：控制面板 + 遥测 + HUD 覆盖 + HTML 广播。"""
from __future__ import annotations

import ctypes
import json
import math
import os
import sys
import time
import tkinter as tk
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from hud.demo import make_demo
from hud.foreground import foreground_process_name, foreground_window_title, normalize_process_name, process_matches
from hud.headtrack import FreeTrackReader, head_to_hud_transform
from hud.http_server import BroadcastServer, lan_addresses
from hud.overlay import OverlayWindow, apply_hud_palette
from hud.telemetry import Store, TelemetryClient

APP_TITLE = "NR HUD 控制台"
APP_VERSION = "0.3.11"
DEFAULT_CONFIG = {
    "telemetry_target": "127.0.0.1:2942",
    "passphrase": "",
    "game_process": "StarCitizen.exe",
    "http_port": 8765,
    "coldwar_scale": 0.30,
    "coldwar_offset_x": 0,
    "coldwar_offset_y": 0,
    "legacy_scale": 0.50,
    "legacy_offset_x": 0,
    "legacy_offset_y": 0,
    "fov": 85.0,
    "headtrack_enabled": True,
    "head_sign_yaw": -1,
    "head_sign_pitch": 1,
    "head_sign_roll": 1,
    "hud_style": "modern",
    "hud_curvature": 0.6,
    "hud_color": "#4dff95",
    "legacy_color": "#c9ff4d",
    "flare_salvo": 1,
    "hud_twist_x": 0.1,
    "hud_twist_y": 0.1,
    "hud_smooth": 0.06,
    "hud_opacity": 1.0,
}

BG = "#0a1117"
PANEL = "#0f1a22"
FG = "#cfe9db"
DIM = "#719686"
HI = "#4dff95"
AMBER = "#ffb000"
RED = "#ff5a5a"
BTN = "#143326"
BTN_HI = "#1d5239"


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def config_path() -> Path:
    env = os.environ.get("NRHUD_CONFIG")
    if env:
        try:
            return Path(env).expanduser()
        except Exception:
            pass
    return app_dir() / "config.json"


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    p = config_path()
    try:
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            for k in DEFAULT_CONFIG:
                if k in data:
                    cfg[k] = data[k]
    except Exception:
        pass
    return cfg


def save_config(cfg: dict):
    try:
        config_path().write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def hex_to_rgb(s: str, fallback=(77, 255, 149)):
    try:
        t = s.strip()
        if len(t) == 7 and t[0] == "#":
            return int(t[1:3], 16), int(t[3:5], 16), int(t[5:7], 16)
    except Exception:
        pass
    return fallback


def rgb_to_hex(r, g, b):
    def c(v):
        return max(0, min(255, int(round(float(v)))))
    return "#%02x%02x%02x" % (c(r), c(g), c(b))


class App:
    def __init__(self):
        enable_dpi_awareness()
        self.cfg = load_config()
        self.store = Store()
        self.client = TelemetryClient(self.store, self.cfg["telemetry_target"], self.cfg["passphrase"])
        self.client.start()
        self.http = None
        self.overlay_enabled = False
        self.demo_mode = False
        self.demo_start = 0.0
        self._ui_cache = {}
        self._closing = False

        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG)
        self.root.geometry("680x1450")
        self.root.minsize(640, 1420)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self._scale_after = None
        self._rgb_after = None
        self._rgb_loading = False
        self._ui_loading = False
        try:
            self._fov = max(20.0, min(170.0, float(self.cfg.get("fov", 85.0))))
        except (TypeError, ValueError):
            self._fov = 85.0
        self._headtrack_enabled = bool(self.cfg.get("headtrack_enabled", True))
        self._game_process = (normalize_process_name(self.cfg.get("game_process", DEFAULT_CONFIG["game_process"]))
                              or DEFAULT_CONFIG["game_process"])
        try:
            self._sign_yaw = 1.0 if float(self.cfg.get("head_sign_yaw", 1)) >= 0 else -1.0
        except (TypeError, ValueError):
            self._sign_yaw = 1.0
        try:
            self._sign_pitch = 1.0 if float(self.cfg.get("head_sign_pitch", 1)) >= 0 else -1.0
        except (TypeError, ValueError):
            self._sign_pitch = 1.0
        try:
            self._sign_roll = 1.0 if float(self.cfg.get("head_sign_roll", 1)) >= 0 else -1.0
        except (TypeError, ValueError):
            self._sign_roll = 1.0
        self.headtrack = FreeTrackReader()
        self._head_last_dx = 0.0
        self._head_last_dy = 0.0
        self._head_last_roll = 0.0
        self._head_last_visible = True
        self._head_last_t = 0.0
        self._head_have = False
        self._hud_style = self.cfg.get("hud_style", "modern")
        if self._hud_style not in ("modern", "legacy"):
            self._hud_style = "modern"
        # 每个 HUD 风格各自一份尺寸 / X-Y 偏移配置
        prefix = "coldwar" if self._hud_style == "modern" else "legacy"
        def_scale = 0.30 if self._hud_style == "modern" else 0.50
        try:
            self._scale = max(0.1, min(1.5, float(self.cfg.get(prefix + "_scale", def_scale))))
        except (TypeError, ValueError):
            self._scale = def_scale
        try:
            self._offset_x = max(-50.0, min(50.0, float(self.cfg.get(prefix + "_offset_x", 0))))
        except (TypeError, ValueError):
            self._offset_x = 0.0
        try:
            self._offset_y = max(-50.0, min(50.0, float(self.cfg.get(prefix + "_offset_y", 0))))
        except (TypeError, ValueError):
            self._offset_y = 0.0
        try:
            self._curvature = max(0.0, min(1.0, float(self.cfg.get("hud_curvature", 0.6))))
        except (TypeError, ValueError):
            self._curvature = 0.6
        self._hud_color = str(self.cfg.get("hud_color", "#4dff95"))
        self._legacy_color = str(self.cfg.get("legacy_color", "#c9ff4d"))
        try:
            self._flare_salvo = max(1, min(50, int(self.cfg.get("flare_salvo", 1))))
        except (TypeError, ValueError):
            self._flare_salvo = 1
        try:
            self._twist_x = max(-1.0, min(1.0, float(self.cfg.get("hud_twist_x", 0.1))))
            self._twist_y = max(-1.0, min(1.0, float(self.cfg.get("hud_twist_y", 0.1))))
        except (TypeError, ValueError):
            self._twist_x = self._twist_y = 0.1
        try:
            self._opacity = max(0.1, min(1.0, float(self.cfg.get("hud_opacity", 1.0))))
        except (TypeError, ValueError):
            self._opacity = 1.0
        apply_hud_palette(self._hud_color, self._legacy_color)
        self._head_dx = 0.0
        self._head_dy = 0.0
        self._head_roll = 0.0
        self._head_visible = True
        self._head_status_text = "头瞄：等待…"
        self._head_status_color = DIM
        self._hud_desire = False
        self._fast_n = 0
        self._fast_next = 0.0
        try:
            self._head_smooth_tau = max(0.0, min(0.5, float(self.cfg.get("hud_smooth", 0.06))))
        except (TypeError, ValueError):
            self._head_smooth_tau = 0.06
        self._sm_init = False
        self._sm_vis = False
        self._sm_dx = self._sm_dy = self._sm_roll = 0.0
        self._sm_t = 0.0
        self._build_ui()
        W, H = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.overlay = OverlayWindow(self.root, W, H, user_scale=self._scale, user_offset_y=self._offset_y,
                                     style=self._hud_style, curvature=self._curvature,
                                     flare_salvo=self._flare_salvo,
                                     twist_x=self._twist_x, twist_y=self._twist_y,
                                     user_offset_x=self._offset_x, opacity=self._opacity)
        self.overlay.set_opacity(self._opacity)
        self._fast_next = time.perf_counter()
        self.root.after(1, self._fast_tick)

    # ------------------------------------------------------------ UI
    def _label(self, parent, text="", fg=FG, bg=BG, font=None, **kw):
        return tk.Label(parent, text=text, fg=fg, bg=bg, font=font or ("Microsoft YaHei UI", 10), **kw)

    def _button(self, parent, text, cmd, **kw):
        return tk.Button(parent, text=text, command=cmd, bg=BTN, fg="#d9ffe9", activebackground=BTN_HI,
                         activeforeground="#ffffff", relief="flat", bd=0, padx=14, pady=7,
                         font=("Microsoft YaHei UI", 10, "bold"), cursor="hand2", **kw)

    def _entry(self, parent, var, width=26, show=None):
        e = tk.Entry(parent, textvariable=var, width=width, bg="#0c161e", fg="#e3fff0",
                     insertbackground=HI, relief="flat", highlightthickness=1,
                     highlightbackground="#1d3a2d", highlightcolor=HI, font=("Consolas", 11), show=show)
        return e

    def _section(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground="#173428")
        f.pack(fill="x", padx=14, pady=6)
        self._label(f, title, fg=HI, bg=PANEL, font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=12, pady=(9, 4))
        return f

    def _build_ui(self):
        root = self.root
        head = tk.Frame(root, bg=BG)
        head.pack(fill="x", padx=14, pady=(14, 4))
        self._label(head, "NR HUD", fg=HI, font=("Consolas", 17, "bold")).pack(anchor="w")
        self._label(head, "星际公民遥测 · 冷战 HUD / 经典 3.2x 屏幕覆盖 + 局域网 HTML 广播",
                    fg=DIM, font=("Microsoft YaHei UI", 9)).pack(anchor="w")

        # 状态
        sec = self._section(root, "遥测状态")
        self.lbl_conn = self._label(sec, "遥测：连接中…", bg=PANEL, font=("Microsoft YaHei UI", 11, "bold"))
        self.lbl_conn.pack(anchor="w", padx=12, pady=1)
        self.lbl_detail = self._label(sec, "", fg=DIM, bg=PANEL, font=("Microsoft YaHei UI", 9),
                                      wraplength=630, justify="left")
        self.lbl_detail.pack(anchor="w", padx=12, pady=(0, 8))

        # 连接设置
        sec2 = self._section(root, "遥测连接（Options → Comms 里开 Game Telemetry）")
        row = tk.Frame(sec2, bg=PANEL); row.pack(fill="x", padx=12, pady=2)
        self._label(row, "地址", fg=DIM, bg=PANEL, width=5, anchor="w").pack(side="left")
        self.var_target = tk.StringVar(value=self.cfg["telemetry_target"])
        self._entry(row, self.var_target, width=16).pack(side="left", padx=(0, 8))
        self._label(row, "口令", fg=DIM, bg=PANEL, width=5, anchor="w").pack(side="left", padx=(8, 0))
        self.var_pass = tk.StringVar(value=self.cfg["passphrase"])
        self._entry(row, self.var_pass, width=22).pack(side="left")
        row2 = tk.Frame(sec2, bg=PANEL); row2.pack(fill="x", padx=12, pady=(4, 10))
        self.lbl_pass_hint = self._label(row2, "口令在游戏 Options → Comms 里，游戏里换了就改这儿", fg=DIM, bg=PANEL,
                                         font=("Microsoft YaHei UI", 9))
        self.lbl_pass_hint.pack(side="left")
        self._button(row2, "应用并重连", self._apply_conn).pack(side="right")

        # HUD
        sec3 = self._section(root, "HUD 屏幕覆盖（透明、置顶、鼠标穿透）")
        self.lbl_hud = self._label(sec3, "HUD：关闭", bg=PANEL, font=("Microsoft YaHei UI", 11, "bold"))
        self.lbl_hud.pack(anchor="w", padx=12, pady=1)
        self._label(sec3, "启用后只在游戏里坐上驾驶座时出现；在大气层内显示航向和高度，SCM 显示盾量、NAV 显示航行进度与 ETA。",
                    fg=DIM, bg=PANEL, font=("Microsoft YaHei UI", 9), wraplength=630, justify="left").pack(anchor="w", padx=12, pady=(0, 2))
        row3 = tk.Frame(sec3, bg=PANEL); row3.pack(fill="x", padx=12, pady=(4, 10))
        self.btn_hud = self._button(row3, "启用 HUD 覆盖", self._toggle_hud)
        self.btn_hud.pack(side="left")
        self.var_demo = tk.BooleanVar(value=False)
        self.chk_demo = tk.Checkbutton(row3, text="演示预览（假数据，不用开游戏）", variable=self.var_demo,
                                       command=self._toggle_demo, bg=PANEL, fg="#cfe9db", selectcolor="#0c161e",
                                       activebackground=PANEL, activeforeground=HI, font=("Microsoft YaHei UI", 9),
                                       highlightthickness=0, bd=0)
        self.chk_demo.pack(side="left", padx=(12, 0))

        row_s = tk.Frame(sec3, bg=PANEL); row_s.pack(fill="x", padx=12, pady=(0, 8))
        self._label(row_s, "HUD 大小", fg=DIM, bg=PANEL).pack(side="left")
        self.var_scale = tk.DoubleVar(value=self._scale * 100.0)
        self.lbl_scale = self._label(row_s, "%d%%" % int(round(self._scale * 100)), fg=HI, bg=PANEL,
                                     font=("Consolas", 11, "bold"), width=5)
        self.lbl_scale.pack(side="right", padx=(8, 0))
        self.scale = tk.Scale(row_s, from_=10, to=150, resolution=1, orient="horizontal",
                              variable=self.var_scale, command=self._on_scale_move,
                              showvalue=False, length=330, sliderlength=26, width=16,
                              bg="#2a8a5c", fg=HI, troughcolor="#0f2a1f",
                              activebackground="#7affb5", highlightthickness=0, bd=0)
        self.scale.pack(side="left", fill="x", expand=True, padx=(8, 4))

        row_x = tk.Frame(sec3, bg=PANEL); row_x.pack(fill="x", padx=12, pady=(0, 6))
        self._label(row_x, "X 轴平移", fg=DIM, bg=PANEL).pack(side="left")
        self.var_offset_x = tk.DoubleVar(value=self._offset_x)
        self.lbl_offset_x = self._label(row_x, "%+d%%" % int(round(self._offset_x)), fg=HI, bg=PANEL,
                                        font=("Consolas", 11, "bold"), width=5)
        self.lbl_offset_x.pack(side="right", padx=(8, 0))
        self.scale_x = tk.Scale(row_x, from_=-50, to=50, resolution=1, orient="horizontal",
                                variable=self.var_offset_x, command=self._on_offset_x_move,
                                showvalue=False, length=330, sliderlength=26, width=16,
                                bg="#2a8a5c", fg=HI, troughcolor="#0f2a1f",
                                activebackground="#7affb5", highlightthickness=0, bd=0)
        self.scale_x.pack(side="left", fill="x", expand=True, padx=(8, 4))

        row_o = tk.Frame(sec3, bg=PANEL); row_o.pack(fill="x", padx=12, pady=(0, 6))
        self._label(row_o, "UI 透明度", fg=DIM, bg=PANEL).pack(side="left")
        self.var_opacity = tk.DoubleVar(value=self._opacity * 100.0)
        self.lbl_opacity = self._label(row_o, "%d%%" % int(round(self._opacity * 100)), fg=HI, bg=PANEL,
                                       font=("Consolas", 11, "bold"), width=5)
        self.lbl_opacity.pack(side="right", padx=(8, 0))
        self.scale_o = tk.Scale(row_o, from_=10, to=100, resolution=1, orient="horizontal",
                                variable=self.var_opacity, command=self._on_opacity_move,
                                showvalue=False, length=330, sliderlength=26, width=16,
                                bg="#2a8a5c", fg=HI, troughcolor="#0f2a1f",
                                activebackground="#7affb5", highlightthickness=0, bd=0)
        self.scale_o.pack(side="left", fill="x", expand=True, padx=(8, 4))

        row_y = tk.Frame(sec3, bg=PANEL); row_y.pack(fill="x", padx=12, pady=(0, 10))
        self._label(row_y, "Y 轴平移", fg=DIM, bg=PANEL).pack(side="left")
        self.var_offset_y = tk.DoubleVar(value=self._offset_y)
        self.lbl_offset_y = self._label(row_y, "%+d%%" % int(round(self._offset_y)), fg=HI, bg=PANEL,
                                        font=("Consolas", 11, "bold"), width=5)
        self.lbl_offset_y.pack(side="right", padx=(8, 0))
        self.scale_y = tk.Scale(row_y, from_=-50, to=50, resolution=1, orient="horizontal",
                                variable=self.var_offset_y, command=self._on_offset_move,
                                showvalue=False, length=330, sliderlength=26, width=16,
                                bg="#2a8a5c", fg=HI, troughcolor="#0f2a1f",
                                activebackground="#7affb5", highlightthickness=0, bd=0)
        self.scale_y.pack(side="left", fill="x", expand=True, padx=(8, 4))

        row_c = tk.Frame(sec3, bg=PANEL); row_c.pack(fill="x", padx=12, pady=(0, 6))
        self._label(row_c, "弯曲（旧版）", fg=DIM, bg=PANEL).pack(side="left")
        self.var_curvature = tk.DoubleVar(value=self._curvature * 100.0)
        self.lbl_curvature = self._label(row_c, "%d%%" % int(round(self._curvature * 100)), fg=HI, bg=PANEL,
                                         font=("Consolas", 11, "bold"), width=5)
        self.lbl_curvature.pack(side="right", padx=(8, 0))
        self.scale_c = tk.Scale(row_c, from_=0, to=100, resolution=1, orient="horizontal",
                                variable=self.var_curvature, command=self._on_curv_move,
                                showvalue=False, length=330, sliderlength=26, width=16,
                                bg="#2a8a5c", fg=HI, troughcolor="#0f2a1f",
                                activebackground="#7affb5", highlightthickness=0, bd=0)
        self.scale_c.pack(side="left", fill="x", expand=True, padx=(8, 4))

        # RGB 改色（当前选中的 HUD 风格；现代色存 hud_color，旧版色存 legacy_color）
        active_hex = self._hud_color if self._hud_style == "modern" else self._legacy_color
        rr, gg, bb = hex_to_rgb(active_hex)
        rgb_head = tk.Frame(sec3, bg=PANEL); rgb_head.pack(fill="x", padx=12, pady=(2, 0))
        self._label(rgb_head, "HUD 颜色 RGB（当前风格）", fg=DIM, bg=PANEL).pack(side="left")
        self.lbl_rgb_hex = self._label(rgb_head, active_hex, fg=HI, bg=PANEL, font=("Consolas", 10, "bold"))
        self.lbl_rgb_hex.pack(side="right", padx=(6, 0))
        self.lbl_swatch = tk.Label(rgb_head, text="", bg=active_hex, width=6, height=1, relief="flat",
                                   highlightthickness=1, highlightbackground="#173428")
        self.lbl_swatch.pack(side="right", padx=(6, 0))
        self.var_r = tk.DoubleVar(value=rr)
        self.var_g = tk.DoubleVar(value=gg)
        self.var_b = tk.DoubleVar(value=bb)
        self.lbl_r = self.lbl_g = self.lbl_b = None
        for ch, var in (("R", self.var_r), ("G", self.var_g), ("B", self.var_b)):
            row_one = tk.Frame(sec3, bg=PANEL); row_one.pack(fill="x", padx=12, pady=0)
            self._label(row_one, ch, fg=DIM, bg=PANEL, width=2, anchor="w",
                        font=("Consolas", 10, "bold")).pack(side="left")
            val_lbl = self._label(row_one, "%d" % int(var.get()), fg=HI, bg=PANEL,
                                  font=("Consolas", 10, "bold"), width=4)
            val_lbl.pack(side="right")
            sc_rgb = tk.Scale(row_one, from_=0, to=255, resolution=1, orient="horizontal",
                              variable=var, command=self._on_rgb_move,
                              showvalue=False, length=330, sliderlength=22, width=12,
                              bg="#2a8a5c", fg=HI, troughcolor="#0f2a1f",
                              activebackground="#7affb5", highlightthickness=0, bd=0)
            sc_rgb.pack(side="left", fill="x", expand=True, padx=(8, 4))
            if ch == "R":
                self.lbl_r = val_lbl
            elif ch == "G":
                self.lbl_g = val_lbl
            else:
                self.lbl_b = val_lbl

        row_h = tk.Frame(sec3, bg=PANEL); row_h.pack(fill="x", padx=12, pady=(0, 2))
        self._label(row_h, "FOV(垂直°)", fg=DIM, bg=PANEL).pack(side="left")
        self.var_fov = tk.StringVar(value="%g" % self._fov)
        self.entry_fov = self._entry(row_h, self.var_fov, width=6)
        self.entry_fov.pack(side="left", padx=(6, 6))
        self.entry_fov.bind("<Return>", self._apply_head_settings)
        self.entry_fov.bind("<FocusOut>", self._apply_head_settings)
        self.var_head = tk.BooleanVar(value=self._headtrack_enabled)
        self.chk_head = tk.Checkbutton(row_h, text="跟随头瞄（FreeTrack 共享内存）", variable=self.var_head,
                                       command=self._toggle_head, bg=PANEL, fg="#cfe9db", selectcolor="#0c161e",
                                       activebackground=PANEL, activeforeground=HI,
                                       font=("Microsoft YaHei UI", 9), highlightthickness=0, bd=0)
        self.chk_head.pack(side="left", padx=(8, 0))
        self._label(row_h, "改完按回车", fg=DIM, bg=PANEL, font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(10, 0))

        row_g = tk.Frame(sec3, bg=PANEL); row_g.pack(fill="x", padx=12, pady=(2, 3))
        self._label(row_g, "游戏进程", fg=DIM, bg=PANEL).pack(side="left")
        self.var_game_process = tk.StringVar(value=self._game_process)
        self.entry_game_process = self._entry(row_g, self.var_game_process, width=22)
        self.entry_game_process.pack(side="left", padx=(6, 6))
        self.entry_game_process.bind("<Return>", self._apply_game_process)
        self.entry_game_process.bind("<FocusOut>", self._apply_game_process)
        self._label(row_g, "前台不是它时隐藏 HUD（含 Esc 暂停菜单）；改完按回车", fg=DIM, bg=PANEL,
                    font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(6, 0))

        row_f = tk.Frame(sec3, bg=PANEL); row_f.pack(fill="x", padx=12, pady=(0, 3))
        self._label(row_f, "轴反转：", fg=DIM, bg=PANEL).pack(side="left")
        self.var_flip_x = tk.BooleanVar(value=self._sign_yaw < 0)
        self.var_flip_y = tk.BooleanVar(value=self._sign_pitch < 0)
        self.var_flip_z = tk.BooleanVar(value=self._sign_roll < 0)
        for text, var in (("反转 X（左右）", self.var_flip_x), ("反转 Y（上下）", self.var_flip_y),
                          ("反转 Z（滚转）", self.var_flip_z)):
            tk.Checkbutton(row_f, text=text, variable=var, command=self._apply_flip_settings,
                           bg=PANEL, fg="#cfe9db", selectcolor="#0c161e",
                           activebackground=PANEL, activeforeground=HI,
                           font=("Microsoft YaHei UI", 9), highlightthickness=0, bd=0).pack(side="left", padx=(8, 0))

        row_st = tk.Frame(sec3, bg=PANEL); row_st.pack(fill="x", padx=12, pady=(0, 3))
        self._label(row_st, "HUD 风格：", fg=DIM, bg=PANEL).pack(side="left")
        self.var_style = tk.StringVar(value=self._hud_style)
        for text, val in (("冷战 HUD", "modern"), ("星际公民 3.2x（经典）", "legacy")):
            tk.Radiobutton(row_st, text=text, variable=self.var_style, value=val,
                           command=self._apply_style_settings, bg=PANEL, fg="#cfe9db",
                           selectcolor="#0c161e", activebackground=PANEL, activeforeground=HI,
                           font=("Microsoft YaHei UI", 9), highlightthickness=0, bd=0).pack(side="left", padx=(8, 0))
        self.lbl_head = self._label(sec3, "头瞄：等待…", fg=DIM, bg=PANEL, font=("Microsoft YaHei UI", 9),
                                    wraplength=630, justify="left")
        self.lbl_head.pack(anchor="w", padx=12, pady=(0, 10))

        # HTML
        sec4 = self._section(root, "HTML 广播（局域网）")
        self.lbl_http = self._label(sec4, "广播：未启动", bg=PANEL, font=("Microsoft YaHei UI", 11, "bold"),
                                    wraplength=630, justify="left")
        self.lbl_http.pack(anchor="w", padx=12, pady=1)
        self.lbl_http_url = self._label(sec4, "", fg=HI, bg=PANEL, font=("Consolas", 10),
                                        wraplength=630, justify="left")
        self.lbl_http_url.pack(anchor="w", padx=12, pady=(0, 2))
        row4 = tk.Frame(sec4, bg=PANEL); row4.pack(fill="x", padx=12, pady=(4, 10))
        self._label(row4, "端口", fg=DIM, bg=PANEL).pack(side="left")
        self.var_port = tk.StringVar(value=str(self.cfg["http_port"]))
        self._entry(row4, self.var_port, width=7).pack(side="left", padx=(6, 12))
        self.btn_http = self._button(row4, "启动广播", self._toggle_http)
        self.btn_http.pack(side="left")
        self._label(row4, "同局域网设备浏览器打开上面的地址", fg=DIM, bg=PANEL,
                    font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(10, 0))

        foot = tk.Frame(root, bg=BG); foot.pack(fill="x", padx=14, pady=(8, 12))
        self._button(foot, "退出", self.quit).pack(side="right")
        self._label(foot, "v%s · 20 Hz · 低占用" % APP_VERSION, fg=DIM, bg=BG,
                    font=("Microsoft YaHei UI", 9)).pack(side="left")

    # ------------------------------------------------------------ actions
    def _apply_conn(self):
        target = self.var_target.get().strip() or DEFAULT_CONFIG["telemetry_target"]
        passphrase = self.var_pass.get().strip()
        self.cfg["telemetry_target"] = target
        self.cfg["passphrase"] = passphrase
        save_config(self.cfg)
        self.client.start(target=target, passphrase=passphrase)
        self._set_ui("lbl_conn", "遥测：正在重连…", AMBER)
        self._set_ui("lbl_detail", "")

    def _toggle_hud(self):
        self.overlay_enabled = not self.overlay_enabled
        if not self.overlay_enabled:
            self.demo_mode = False
            self.var_demo.set(False)
            self.overlay.hide()
            self.btn_hud.configure(text="启用 HUD 覆盖")
        else:
            self.btn_hud.configure(text="关闭 HUD 覆盖")
            self.demo_start = time.time()
        self._last_ui_hud = None

    def _toggle_demo(self):
        self.demo_mode = bool(self.var_demo.get())
        if self.demo_mode:
            if not self.overlay_enabled:
                self.overlay_enabled = True
                self.btn_hud.configure(text="关闭 HUD 覆盖")
            self.demo_start = time.time()
        self._last_ui_hud = None

    def _apply_head_settings(self, event=None):
        try:
            fov = float(self.var_fov.get().strip())
        except (TypeError, ValueError):
            fov = self._fov
        fov = max(20.0, min(170.0, fov))
        self._fov = fov
        self.var_fov.set("%g" % fov)
        self._headtrack_enabled = bool(self.var_head.get())
        self.cfg["fov"] = fov
        self.cfg["headtrack_enabled"] = self._headtrack_enabled
        save_config(self.cfg)

    def _apply_game_process(self, event=None):
        name = normalize_process_name(self.var_game_process.get()) or DEFAULT_CONFIG["game_process"]
        if not name.lower().endswith(".exe"):
            name += ".exe"
        self._game_process = name
        self.var_game_process.set(name)
        if self.cfg.get("game_process") != name:
            self.cfg["game_process"] = name
            save_config(self.cfg)
        self._last_ui_hud = None

    def _toggle_head(self):
        self._apply_head_settings()

    def _apply_flip_settings(self):
        self._sign_yaw = -1.0 if self.var_flip_x.get() else 1.0
        self._sign_pitch = -1.0 if self.var_flip_y.get() else 1.0
        self._sign_roll = -1.0 if self.var_flip_z.get() else 1.0
        self.cfg["head_sign_yaw"] = int(self._sign_yaw)
        self.cfg["head_sign_pitch"] = int(self._sign_pitch)
        self.cfg["head_sign_roll"] = int(self._sign_roll)
        save_config(self.cfg)

    def _apply_style_settings(self):
        # 切风格前把当前还在防抖里的滑块值落盘
        if self._scale_after is not None:
            try:
                self.root.after_cancel(self._scale_after)
            except Exception:
                pass
            try:
                self._apply_scale()
            except Exception:
                pass
        if self._rgb_after is not None:
            try:
                self.root.after_cancel(self._rgb_after)
            except Exception:
                pass
            try:
                self._apply_rgb()
            except Exception:
                pass
        style = self.var_style.get()
        if style not in ("modern", "legacy"):
            style = "modern"
        self._hud_style = style
        self.cfg["hud_style"] = style
        save_config(self.cfg)
        # 载入该风格自己的尺寸 / X-Y 偏移
        prefix = "coldwar" if style == "modern" else "legacy"
        def_scale = 0.30 if style == "modern" else 0.50
        try:
            self._scale = max(0.1, min(1.5, float(self.cfg.get(prefix + "_scale", def_scale))))
        except (TypeError, ValueError):
            self._scale = def_scale
        try:
            self._offset_x = max(-50.0, min(50.0, float(self.cfg.get(prefix + "_offset_x", 0))))
        except (TypeError, ValueError):
            self._offset_x = 0.0
        try:
            self._offset_y = max(-50.0, min(50.0, float(self.cfg.get(prefix + "_offset_y", 0))))
        except (TypeError, ValueError):
            self._offset_y = 0.0
        self._load_style_sliders()
        self.overlay.set_style(style)
        self.overlay.set_transform(self._scale, self._offset_y, self._offset_x)
        try:
            self._load_rgb_from_active()
        except Exception:
            pass
        self._fast_n = 0

    def _load_style_sliders(self):
        self._ui_loading = True
        try:
            self.var_scale.set(round(self._scale * 100.0))
            self.lbl_scale.configure(text="%d%%" % int(round(self._scale * 100)))
            self.var_offset_x.set(self._offset_x)
            self.lbl_offset_x.configure(text="%+d%%" % int(round(self._offset_x)))
            self.var_offset_y.set(self._offset_y)
            self.lbl_offset_y.configure(text="%+d%%" % int(round(self._offset_y)))
        finally:
            self._ui_loading = False

    def _active_color(self):
        return self._hud_color if self._hud_style == "modern" else self._legacy_color

    def _load_rgb_from_active(self):
        r, g, b = hex_to_rgb(self._active_color())
        self._rgb_loading = True
        try:
            self.var_r.set(r)
            self.var_g.set(g)
            self.var_b.set(b)
            self.lbl_r.configure(text="%d" % r)
            self.lbl_g.configure(text="%d" % g)
            self.lbl_b.configure(text="%d" % b)
            hx = rgb_to_hex(r, g, b)
            self.lbl_rgb_hex.configure(text=hx)
            self.lbl_swatch.configure(bg=hx)
        finally:
            self._rgb_loading = False

    def _on_rgb_move(self, value=None):
        if self._rgb_loading:
            return
        r, g, b = int(round(float(self.var_r.get()))), int(round(float(self.var_g.get()))), int(round(float(self.var_b.get())))
        hx = rgb_to_hex(r, g, b)
        self.lbl_r.configure(text="%d" % r)
        self.lbl_g.configure(text="%d" % g)
        self.lbl_b.configure(text="%d" % b)
        self.lbl_rgb_hex.configure(text=hx)
        self.lbl_swatch.configure(bg=hx)
        if self._rgb_after is not None:
            try:
                self.root.after_cancel(self._rgb_after)
            except Exception:
                pass
        self._rgb_after = self.root.after(140, self._apply_rgb)

    def _apply_rgb(self):
        self._rgb_after = None
        try:
            r, g, b = int(round(float(self.var_r.get()))), int(round(float(self.var_g.get()))), int(round(float(self.var_b.get())))
        except (TypeError, ValueError):
            return
        hx = rgb_to_hex(r, g, b)
        if self._hud_style == "modern":
            self._hud_color = hx
            self.cfg["hud_color"] = hx
        else:
            self._legacy_color = hx
            self.cfg["legacy_color"] = hx
        apply_hud_palette(self._hud_color, self._legacy_color)
        self.overlay.rebuild()
        self._fast_n = 0
        save_config(self.cfg)

    def _toggle_http(self):
        if self.http is not None and self.http.running:
            self.http.stop()
            self.http = None
            self.btn_http.configure(text="启动广播")
            self.lbl_http.configure(text="广播：未启动", fg=FG)
            self.lbl_http_url.configure(text="")
            return
        try:
            port = int(self.var_port.get().strip())
            if not (1 <= port <= 65535):
                raise ValueError
        except ValueError:
            self.lbl_http.configure(text="广播：端口号不对", fg=RED)
            self.lbl_http_url.configure(text="")
            return
        try:
            srv = BroadcastServer(self.store, port=port, color_provider=self._active_color)
            srv.start()
            time.sleep(0.05)
            self.http = srv
            self.cfg["http_port"] = port
            save_config(self.cfg)
            addrs = lan_addresses() or ["127.0.0.1"]
            urls = ["http://%s:%d/" % (ip, port) for ip in addrs]
            self.lbl_http.configure(text="广播：已启动（端口 %d）" % port, fg=HI)
            self.lbl_http_url.configure(text="  ".join(urls))
            self.btn_http.configure(text="停止广播")
        except OSError as exc:
            self.http = None
            self.lbl_http.configure(text="广播：启动失败——%s" % exc, fg=RED)
            self.btn_http.configure(text="启动广播")

    def _on_scale_move(self, value):
        if self._ui_loading:
            return
        try:
            v = int(round(float(value)))
        except (TypeError, ValueError):
            v = 100
        self.lbl_scale.configure(text="%d%%" % v)
        self._schedule_apply()

    def _on_offset_move(self, value):
        if self._ui_loading:
            return
        try:
            v = int(round(float(value)))
        except (TypeError, ValueError):
            v = 0
        self.lbl_offset_y.configure(text="%+d%%" % v)
        self._schedule_apply()

    def _on_offset_x_move(self, value):
        if self._ui_loading:
            return
        try:
            v = int(round(float(value)))
        except (TypeError, ValueError):
            v = 0
        self.lbl_offset_x.configure(text="%+d%%" % v)
        self._schedule_apply()

    def _on_opacity_move(self, value):
        if self._ui_loading:
            return
        try:
            v = int(round(float(value)))
        except (TypeError, ValueError):
            v = 100
        self.lbl_opacity.configure(text="%d%%" % v)
        self._schedule_apply()

    def _on_curv_move(self, value):
        if self._ui_loading:
            return
        try:
            v = int(round(float(value)))
        except (TypeError, ValueError):
            v = 60
        self.lbl_curvature.configure(text="%d%%" % v)
        self._schedule_apply()

    def _schedule_apply(self):
        if self._scale_after is not None:
            try:
                self.root.after_cancel(self._scale_after)
            except Exception:
                pass
        self._scale_after = self.root.after(140, self._apply_scale)

    def _apply_scale(self):
        self._scale_after = None
        try:
            scale = max(0.1, min(1.5, int(round(float(self.var_scale.get()))) / 100.0))
        except (TypeError, ValueError):
            scale = 1.0
        try:
            offset_x = max(-50.0, min(50.0, float(self.var_offset_x.get())))
        except (TypeError, ValueError):
            offset_x = 0.0
        try:
            offset_y = max(-50.0, min(50.0, float(self.var_offset_y.get())))
        except (TypeError, ValueError):
            offset_y = 0.0
        try:
            curvature = max(0.0, min(1.0, float(self.var_curvature.get()) / 100.0))
        except (TypeError, ValueError):
            curvature = 0.6
        try:
            opacity = max(0.1, min(1.0, float(self.var_opacity.get()) / 100.0))
        except (TypeError, ValueError):
            opacity = 1.0
        self._scale = scale
        self._offset_x = offset_x
        self._offset_y = offset_y
        self._curvature = curvature
        self._opacity = opacity
        self.overlay.set_transform(scale, offset_y, offset_x)
        self.overlay.set_curvature(curvature)
        self.overlay.set_opacity(opacity)
        prefix = "coldwar" if self._hud_style == "modern" else "legacy"
        self.cfg[prefix + "_scale"] = scale
        self.cfg[prefix + "_offset_x"] = int(round(offset_x))
        self.cfg[prefix + "_offset_y"] = int(round(offset_y))
        self.cfg["hud_curvature"] = round(curvature, 2)
        self.cfg["hud_opacity"] = round(opacity, 2)
        save_config(self.cfg)

    # ------------------------------------------------------------ loop
    def _set_ui(self, attr, text, color=None):
        key = (attr, text, color)
        if self._ui_cache.get(attr) == key:
            return
        self._ui_cache[attr] = key
        lbl = getattr(self, attr)
        lbl.configure(text=text, fg=color or FG)

    def _slow_refresh(self, now, snap):
        """20Hz 的慢刷新：遥测标签、HUD 显隐/内容。头部追踪的解算在 60Hz 的 _fast_tick 里。"""
        # 遥测状态文字
        if snap["connected"]:
            d = snap["data"] or {}
            who = ""
            veh = (d.get("vehicle") or {}).get("state") or {}
            ast = (d.get("actor") or {}).get("state") or {}
            if veh:
                who = " · " + (veh.get("class_name") or veh.get("name") or "")
                if ast.get("crew_role"):
                    who += " · " + str(ast.get("crew_role")).replace("ACTOR_CREW_ROLE_", "")
            elif ast:
                hier = ((ast.get("location") or {}).get("hierarchy") or [])
                if hier:
                    who = " · " + hier[-1].get("display_name", "")
            rate = snap.get("rate") or 0.0
            self._set_ui("lbl_conn", "遥测：已连接 · %.1f Hz · 帧 %d%s" % (rate, snap["seq"], who), HI)
            self._set_ui("lbl_detail", "口令正确，数据在流动。")
        elif snap["connecting"]:
            self._set_ui("lbl_conn", "遥测：连接中…", AMBER)
            self._set_ui("lbl_detail", "等待游戏里的遥测服务（%s）" % self.cfg["telemetry_target"])
        else:
            self._set_ui("lbl_conn", "遥测：未连接", RED)
            self._set_ui("lbl_detail", (snap.get("error") or "") + "   （游戏内 Options → Comms → Game Telemetry = Yes）")

        # 头部追踪状态由 60Hz 的 _fast_tick 解算并存好，这里只刷新标签
        head_dx = self._head_dx
        head_dy = self._head_dy
        head_roll = self._head_roll
        head_visible = self._head_visible
        self._set_ui("lbl_head", self._head_status_text, self._head_status_color)

        # HUD 显示逻辑
        hud_text = "HUD：关闭"
        hud_col = FG
        self._hud_desire = False
        if self.overlay_enabled:
            if self.demo_mode:
                self._hud_desire = True
                elapsed = now - self.demo_start
                scen = ("scm", "nav", "space")[int(elapsed // 8) % 3]
                data = make_demo(scen, now)
                if head_visible:
                    self.overlay.show()
                    self.overlay.set_head_transform(head_dx, head_dy, head_roll)
                    self.overlay.update(data, now)
                    hud_text = "HUD：已启用 · 演示预览（%s · 假数据）" % scen.upper()
                    hud_col = HI
                else:
                    self.overlay.hide()
                    hud_text = "HUD：机头方向在背后 · 隐藏"
                    hud_col = AMBER
            elif snap["connected"] and snap["data"]:
                data = snap["data"]
                ast = (data.get("actor") or {}).get("state") or {}
                loco = ast.get("locomotion", "")
                role = ast.get("crew_role", "")
                if loco == "ACTOR_LOCOMOTION_STATE_SEATED" and role == "ACTOR_CREW_ROLE_PILOT" and data.get("vehicle"):
                    menu_open = bool((data.get("game") or {}).get("menu_open", False))
                    fg_name = foreground_process_name()
                    fg_title = foreground_window_title()
                    own_window = fg_name.lower().startswith("nrhud") or fg_title.startswith("NR HUD")
                    fg_ok = process_matches(fg_name, self._game_process) or own_window
                    if not fg_ok:
                        self.overlay.hide()
                        hud_text = "HUD：已启用 · 前台是 %s（不是 %s），隐藏" % (fg_name or "未知", self._game_process)
                        hud_col = AMBER
                    elif menu_open:
                        self.overlay.hide()
                        hud_text = "HUD：已启用 · 游戏暂停菜单打开，隐藏"
                        hud_col = AMBER
                    else:
                        self._hud_desire = True
                        if head_visible:
                            self.overlay.show()
                            self.overlay.set_head_transform(head_dx, head_dy, head_roll)
                            self.overlay.update(data, now)
                            hud_text = "HUD：已启用 · 正在驾驶座显示"
                            hud_col = HI
                        else:
                            self.overlay.hide()
                            hud_text = "HUD：机头方向在背后 · 隐藏"
                            hud_col = AMBER
                else:
                    self.overlay.hide()
                    hud_text = "HUD：已启用 · 等待进入驾驶座"
                    hud_col = AMBER
            else:
                self.overlay.hide()
                hud_text = "HUD：已启用 · 等待遥测连接"
                hud_col = AMBER
        else:
            self.overlay.hide()
        self._set_ui("lbl_hud", hud_text, hud_col)

    def _update_head_state(self, now):
        """读 opentrack FreeTrack 共享内存并解算 HUD 变换（60Hz 调用）。"""
        head_dx = 0.0
        head_dy = 0.0
        head_roll = 0.0
        head_visible = True
        status = ""
        color = DIM
        if self._headtrack_enabled:
            pose = self.headtrack.read()
            if pose:
                yaw = pose["yaw"] * self._sign_yaw
                pitch = pose["pitch"] * self._sign_pitch
                roll = pose["roll"] * self._sign_roll
                raw_dx, raw_dy, raw_roll, head_visible = head_to_hud_transform(
                    yaw, pitch, roll, self._fov, self.overlay.W, self.overlay.H)
                if head_visible:
                    if self._sm_init and self._sm_vis:
                        dt = max(0.001, min(0.10, now - self._sm_t))
                        if self._head_smooth_tau <= 1e-4:
                            alpha = 1.0
                        else:
                            alpha = 1.0 - math.exp(-dt / self._head_smooth_tau)
                        self._sm_dx += (raw_dx - self._sm_dx) * alpha
                        self._sm_dy += (raw_dy - self._sm_dy) * alpha
                        self._sm_roll += (raw_roll - self._sm_roll) * alpha
                    else:
                        self._sm_dx, self._sm_dy, self._sm_roll = raw_dx, raw_dy, raw_roll
                    self._sm_init = True
                    self._sm_vis = True
                    self._sm_t = now
                    head_dx, head_dy, head_roll = self._sm_dx, self._sm_dy, self._sm_roll
                else:
                    self._sm_init = False
                    self._sm_vis = False
                    self._sm_t = now
                    head_dx, head_dy, head_roll = raw_dx, raw_dy, raw_roll
                self._head_last_dx, self._head_last_dy = head_dx, head_dy
                self._head_last_roll, self._head_last_visible = head_roll, head_visible
                self._head_last_t = now
                self._head_have = True
                color = HI if head_visible else AMBER
                if head_visible:
                    status = ("头瞄：Yaw %+.1f° Pitch %+.1f° Roll %+.1f° → HUD 偏移 X %+.0f px / Y %+.0f px，滚转 %+.1f°（FOVv %.0f°）"
                              % (pose["yaw"], pose["pitch"], pose["roll"], head_dx, head_dy, head_roll, self._fov))
                else:
                    status = ("头瞄：Yaw %+.1f° Pitch %+.1f° Roll %+.1f° → 机头方向在背后，HUD 隐藏（FOVv %.0f°）"
                              % (pose["yaw"], pose["pitch"], pose["roll"], self._fov))
            elif self._head_have and now - self._head_last_t < 0.4:
                head_dx, head_dy = self._head_last_dx, self._head_last_dy
                head_roll, head_visible = self._head_last_roll, self._head_last_visible
                status, color = "头瞄：信号抖动，保持上一帧", AMBER
            else:
                status, color = "头瞄：等待 FreeTrack 共享内存（opentrack 输出选 freetrack 2.0 Enhanced）", AMBER
                self._sm_init = False
                self._sm_vis = False
        else:
            status, color = "头瞄：已关闭", DIM
            self._sm_init = False
            self._sm_vis = False
        self._head_dx, self._head_dy = head_dx, head_dy
        self._head_roll, self._head_visible = head_roll, head_visible
        self._head_status_text, self._head_status_color = status, color

    def _fast_tick(self):
        """60Hz 快循环：每帧读头瞄、只搬 HUD 的平移/滚转；每 3 帧（20Hz）做一次慢刷新。"""
        if self._closing:
            return
        now = time.time()
        self._update_head_state(now)

        slow = (self._fast_n % 3 == 0)
        if slow:
            self._slow_refresh(now, self.store.snapshot())
        elif self._hud_desire:
            if self._head_visible:
                if not self.overlay.visible:
                    self.overlay.show()
                    self.overlay.set_head_transform(self._head_dx, self._head_dy, self._head_roll)
                elif getattr(self.overlay, "gpu", False):
                    # GPU 合成层：平移和滚转都只是改矩阵，逐帧 60Hz
                    self.overlay.set_head_transform(self._head_dx, self._head_dy, self._head_roll)
                else:
                    # Tk 后备：中间帧只挪窗口，滚转留给 20Hz 慢刷新
                    self.overlay.set_head_translation(self._head_dx, self._head_dy)
                self.overlay.flush()
            elif self.overlay.visible:
                self.overlay.hide()

        self._fast_n += 1
        # 60Hz 截止时间调度（把绘制耗时算进去）
        nowp = time.perf_counter()
        self._fast_next += 1.0 / 60.0
        if self._fast_next < nowp - 0.03:
            self._fast_next = nowp + 1.0 / 60.0
        delay_ms = max(1, int(round((self._fast_next - nowp) * 1000.0)))
        self.root.after(delay_ms, self._fast_tick)

    def quit(self):
        if self._closing:
            return
        self._closing = True
        if self._scale_after is not None:
            try:
                self.root.after_cancel(self._scale_after)
            except Exception:
                pass
            try:
                self._apply_scale()
            except Exception:
                pass
        if self._rgb_after is not None:
            try:
                self.root.after_cancel(self._rgb_after)
            except Exception:
                pass
            try:
                self._apply_rgb()
            except Exception:
                pass
        try:
            self.overlay.hide()
        except Exception:
            pass
        try:
            self.client.stop()
        except Exception:
            pass
        try:
            self.headtrack.close()
        except Exception:
            pass
        if self.http is not None:
            try:
                self.http.stop()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self):
        self.root.mainloop()


def main():
    App().run()


if __name__ == "__main__":
    main()
