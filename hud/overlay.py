# -*- coding: utf-8 -*-
"""米格-29 风格绿色磷光 HUD（Tk Canvas 绘制，透明置顶、鼠标穿透）。

排版按示意图的虚拟画布 1200x780 等比缩放：左侧 [ 形括线夹在盾量/速度两条之间，
右侧 ] 形括线夹在加力/高度两条之间，中间留空不画准星。
"""
from __future__ import annotations

import ctypes
import math
import os
import tkinter as tk
import tkinter.font as tkfont

BRIGHT = "#4dff95"
MID = "#1bc468"
DIM = "#0c7a42"
FAINT = "#07502c"
AMBER = "#ffb000"
AMBER_DIM = "#6b4a00"
RED = "#ff4545"
RED_DIM = "#7a2020"


def _norm_hex(s, fallback):
    if isinstance(s, str):
        t = s.strip()
        if len(t) == 7 and t[0] == "#":
            try:
                int(t[1:], 16)
                return t.lower()
            except ValueError:
                pass
    return fallback


def _blend(hex_color, factor):
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    r = max(0, min(255, int(round(r * factor))))
    g = max(0, min(255, int(round(g * factor))))
    b = max(0, min(255, int(round(b * factor))))
    return "#%02x%02x%02x" % (r, g, b)


def apply_hud_palette(modern_color=None, legacy_color=None):
    """按一个基色派生明暗档（同色系单色）。灯亮用的琥珀/红保留给告警灯。"""
    global BRIGHT, MID, DIM, FAINT
    base = _norm_hex(modern_color, "#4dff95")
    BRIGHT = base
    MID = _blend(base, 0.78)
    DIM = _blend(base, 0.50)
    FAINT = _blend(base, 0.28)
    lbase = _norm_hex(legacy_color, "#c9ff4d")
    try:
        LegacyHudRenderer.LB = lbase
        LegacyHudRenderer.LM = _blend(lbase, 0.78)
        LegacyHudRenderer.LD = _blend(lbase, 0.50)
        LegacyHudRenderer.LF = _blend(lbase, 0.24)
    except NameError:
        pass

YH = "Microsoft YaHei UI"
MONO = "Consolas"

DESIGN_W = 1200.0
DESIGN_H = 780.0


def _clamp01(v):
    try:
        return max(0.0, min(1.0, float(v)))
    except (TypeError, ValueError):
        return 0.0


def _f(d, key, default=0.0):
    try:
        v = d.get(key, default)
        if v is None or v == "":
            return default
        return float(v)
    except (TypeError, ValueError, AttributeError):
        return default


def fmt_eta(sec):
    try:
        sec = max(0.0, float(sec))
    except (TypeError, ValueError):
        return "--"
    if sec >= 60:
        m = int(sec // 60)
        s = int(round(sec - m * 60))
        if s == 60:
            m += 1
            s = 0
        return "%d:%02d" % (m, s)
    return "%.0fs" % sec


def fmt_density(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "--"
    if v >= 100:
        return "%.0f" % v
    if v >= 1:
        return "%.2f" % v
    if v >= 0.001:
        return "%.4f" % v
    return "%.1e" % v


class HudRenderer:
    def __init__(self, canvas: tk.Canvas, W: int, H: int, user_scale: float = 1.0,
                 offset_y_pct: float = 0.0, curvature: float = 0.6, flare_salvo: int = 1,
                 twist_x: float = 0.1, twist_y: float = 0.1, offset_x_pct: float = 0.0):
        self.c = canvas
        self.W = int(W)
        self.H = int(H)
        self.user_scale = max(0.1, min(2.5, float(user_scale)))
        self.offset_y_pct = max(-100.0, min(100.0, float(offset_y_pct)))
        self.offset_x_pct = max(-100.0, min(100.0, float(offset_x_pct)))
        self.curvature = max(0.0, min(1.5, float(curvature)))
        try:
            self.twist_x = max(-1.0, min(1.0, float(twist_x)))
            self.twist_y = max(-1.0, min(1.0, float(twist_y)))
        except (TypeError, ValueError):
            self.twist_x = self.twist_y = 0.1
        try:
            self.flare_salvo_default = max(1, min(50, int(flare_salvo)))
        except (TypeError, ValueError):
            self.flare_salvo_default = 1
        self._flare_salvo = self.flare_salvo_default
        self._last_flare_amt = None
        self.design_w = float(getattr(self, "DESIGN_W", DESIGN_W))
        self.design_h = float(getattr(self, "DESIGN_H", DESIGN_H))
        self.k = min(self.W / self.design_w, self.H / self.design_h) * self.user_scale
        self.ox = (self.W - self.design_w * self.k) / 2.0 + self.W * (self.offset_x_pct / 100.0)
        # Y 轴平移：按屏幕高度的百分比移动整个 HUD（正数向下）
        self.oy = (self.H - self.design_h * self.k) / 2.0 + self.H * (self.offset_y_pct / 100.0)
        # 头部追踪造成的整幅 HUD 平移（像素，动态变化）
        self.head_dx = 0.0
        self.head_dy = 0.0
        self.roll_deg = 0.0

        self.it = {}
        self._cache = {}
        self._group_members = {}
        self._group_vis = {}
        self._fonts = {}
        self._lamp_rects = []
        self._lamp_texts = []

        self._qt_total = None
        self._qt_was_traveling = False
        self._out_lit = -1
        self._build()

    # ---- 坐标：设计单位 -> 屏幕像素（含头部平移与绕屏幕中心的滚转） ----
    def _pt(self, x, y):
        px = self.ox + x * self.k + self.head_dx
        py = self.oy + y * self.k + self.head_dy
        if self.roll_deg:
            th = math.radians(self.roll_deg)
            co = math.cos(th)
            si = math.sin(th)
            cx0 = self.W * 0.5
            cy0 = self.H * 0.5
            dx = px - cx0
            dy = py - cy0
            px = cx0 + dx * co - dy * si
            py = cy0 + dx * si + dy * co
        return px, py

    def D(self, v):
        return v * self.k

    def _learn_flare_salvo(self, flare):
        """遥测没有齐射数量：观察一次齐射让 FLARE 余量掉了多少，学出来。"""
        if flare is None:
            self._last_flare_amt = None
            return self._flare_salvo
        prev = self._last_flare_amt
        if prev is not None and flare < prev:
            d = prev - flare
            if 0 < d <= 50:
                self._flare_salvo = d
        self._last_flare_amt = flare
        return self._flare_salvo

    def _rotate_items(self, delta_deg):
        """把画布上现有图元绕屏幕中心转 delta_deg（正值=屏幕上顺时针）。"""
        if abs(delta_deg) < 1e-4:
            return
        th = math.radians(delta_deg)
        co = math.cos(th)
        si = math.sin(th)
        cx0 = self.W * 0.5
        cy0 = self.H * 0.5
        c = self.c
        for item in c.find_all():
            coords = c.coords(item)
            if len(coords) >= 2:
                new = []
                for i in range(0, len(coords), 2):
                    dx = coords[i] - cx0
                    dy = coords[i + 1] - cy0
                    new.append(cx0 + dx * co - dy * si)
                    new.append(cy0 + dx * si + dy * co)
                c.coords(item, *new)
                if c.type(item) == "text":
                    try:
                        ang = float(c.itemcget(item, "angle") or 0)
                    except (TypeError, ValueError):
                        ang = 0.0
                    # Tk 的 text angle 正值是逆时针；屏幕坐标的顺时针旋转要取负
                    c.itemconfigure(item, angle=ang - delta_deg)

    def set_head_roll(self, roll_deg):
        """只更新整幅 HUD 的滚转角（绕屏幕中心）。"""
        try:
            roll_deg = float(roll_deg)
        except (TypeError, ValueError):
            return
        if not math.isfinite(roll_deg):
            return
        if abs(roll_deg - self.roll_deg) > 1e-4:
            delta = roll_deg - self.roll_deg
            self._rotate_items(delta)
            self.roll_deg = roll_deg

    def set_head_translation(self, dx, dy):
        """只更新整幅 HUD 的平移（像素）。平移增量按当前滚转方向旋转后 canvas.move。"""
        try:
            dx = float(dx)
            dy = float(dy)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(dx) and math.isfinite(dy)):
            return
        ddx = dx - self.head_dx
        ddy = dy - self.head_dy
        if abs(ddx) > 0.005 or abs(ddy) > 0.005:
            if self.roll_deg:
                th = math.radians(self.roll_deg)
                co = math.cos(th)
                si = math.sin(th)
                mdx = ddx * co - ddy * si
                mdy = ddx * si + ddy * co
            else:
                mdx, mdy = ddx, ddy
            self.c.move("all", mdx, mdy)
            self.head_dx = dx
            self.head_dy = dy

    def set_head_transform(self, dx, dy, roll_deg=0.0):
        """整幅 HUD 随头部追踪平移 + 绕屏幕中心滚转（Z 轴）。

        变换定义：P_final = Rot(roll, 屏中心) * (Base + T_head)。
        平移/滚转都按增量搬现有图元；之后 update() 里用 _pt() 写的动态坐标也带同样变换。
        """
        try:
            dx = float(dx)
            dy = float(dy)
            roll_deg = float(roll_deg)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(dx) and math.isfinite(dy) and math.isfinite(roll_deg)):
            return
        # 先做旋转变换的增量，再按新朝向搬平移增量
        self.set_head_roll(roll_deg)
        self.set_head_translation(dx, dy)

    def set_head_offset(self, dx, dy):
        """兼容旧接口：只改平移，保持当前滚转。"""
        self.set_head_transform(dx, dy, self.roll_deg)

    def _font(self, px, family=YH, bold=True):
        key = (family, px, bold)
        if key not in self._fonts:
            f = tkfont.Font(family=family, size=-max(6, int(round(px * self.k))),
                            weight="bold" if bold else "normal")
            # 给非 Tk 后端留一份规格，省得每帧回去问 Tk
            try:
                f._nr_px = max(6, int(round(px * self.k)))
                f._nr_family = family
                f._nr_bold = bool(bold)
            except Exception:
                pass
            self._fonts[key] = f
        return self._fonts[key]

    def _measure(self, text, px, family=YH, bold=True):
        return self._font(px, family, bold).measure(text) / self.k

    def _add(self, key, item, group=None):
        self.it[key] = item
        if group:
            self._group_members.setdefault(group, []).append(item)
        return item

    def _text(self, key, x, y, text, px, fill=None, anchor="center", family=YH, bold=True, group=None):
        fill = BRIGHT if fill is None else fill
        f = self._font(px, family, bold)
        tx, ty = self._pt(x, y)
        ang = -self.roll_deg if self.roll_deg else 0
        i = self.c.create_text(tx, ty, text=text, fill=fill, font=f, anchor=anchor, angle=ang)
        return self._add(key, i, group)

    def _line(self, key, x0, y0, x1, y1, fill=None, width=1.5, group=None):
        fill = MID if fill is None else fill
        w = max(1, int(round(width * self.k)))
        p0 = self._pt(x0, y0)
        p1 = self._pt(x1, y1)
        i = self.c.create_line(p0[0], p0[1], p1[0], p1[1], fill=fill, width=w,
                               capstyle="butt")
        return self._add(key, i, group)

    def _rect(self, key, x0, y0, x1, y1, outline=None, fill="", width=1.6, group=None):
        outline = MID if outline is None else outline
        # 用四边形 polygon 代替 rectangle，滚转时才能跟着转
        w = max(1, int(round(width * self.k)))
        flat = []
        for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            flat.extend(self._pt(px, py))
        i = self.c.create_polygon(*flat, outline=outline, fill=fill, width=w)
        return self._add(key, i, group)

    def _poly(self, key, pts, fill=None, outline="", width=1.0, group=None):
        fill = BRIGHT if fill is None else fill
        flat = []
        for x, y in pts:
            flat.extend(self._pt(x, y))
        i = self.c.create_polygon(*flat, fill=fill, outline=outline,
                                  width=max(1, int(round(width * self.k))))
        return self._add(key, i, group)

    def _cfg(self, key, **kw):
        prev = self._cache.get(key)
        if prev is None:
            prev = {}
            self._cache[key] = prev
        diff = {k: v for k, v in kw.items() if prev.get(k) != v}
        if diff:
            self.c.itemconfigure(self.it[key], **diff)
            prev.update(kw)

    def _xy(self, key, *coords):
        ck = ("xy", key)
        if self._cache.get(ck) != coords:
            self.c.coords(self.it[key], *coords)
            self._cache[ck] = coords

    def _set_group(self, name, visible):
        if self._group_vis.get(name) == visible:
            return
        self._group_vis[name] = visible
        state = "normal" if visible else "hidden"
        for item in self._group_members.get(name, []):
            self.c.itemconfigure(item, state=state)
        if name == "atmo":
            self._cache.pop("fill_alt", None)
            for kk in getattr(self, "_hdg_ticks", []):
                self._cache.pop(kk, None)
            for kk in getattr(self, "_hdg_labels", []):
                self._cache.pop(kk, None)

    # ------------------------------------------------------------- 排版
    # 设计坐标（来自示意图放大版 1150x780，等比放在 1200x780 画布上）
    BAR_TOP = 176.0
    BAR_BOT = 546.0
    BAR_W = 18.0
    SHIELD_X = 313.0
    SPEED_X = 365.0
    BOOST_X = 810.0
    ALT_X = 848.0
    LBRACKET_X = 349.0
    RBRACKET_X = 838.0

    def _build(self):
        # ---- 竖条外框 ----
        self._rect("frame_lshield", self.SHIELD_X, self.BAR_TOP, self.SHIELD_X + self.BAR_W, self.BAR_BOT,
                   outline=MID, width=1.6)
        self._rect("frame_spd", self.SPEED_X, self.BAR_TOP, self.SPEED_X + self.BAR_W, self.BAR_BOT,
                   outline=MID, width=1.6)
        self._rect("frame_boost", self.BOOST_X, self.BAR_TOP, self.BOOST_X + self.BAR_W, self.BAR_BOT,
                   outline=MID, width=1.6)
        self._rect("frame_alt", self.ALT_X, self.BAR_TOP, self.ALT_X + self.BAR_W, self.BAR_BOT,
                   outline=MID, width=1.6, group="atmo")

        # ---- 刻度小齿（竖条外瓣） ----
        for name, xedge, side, grp in (
            ("shield", self.SHIELD_X, -1, None),
            ("spd", self.SPEED_X + self.BAR_W, +1, None),
            ("boost", self.BOOST_X, -1, None),
            ("alt", self.ALT_X + self.BAR_W, +1, "atmo"),
        ):
            for j in range(0, 6):
                frac = j / 5.0
                y = self.BAR_BOT - self.D(3.0) / self.k - (self.BAR_BOT - self.BAR_TOP - 6.0) * frac
                x1 = xedge + side * (8.0 if j in (0, 5) else 5.0)
                self._line("bt_%s_%d" % (name, j), xedge, y, x1, y,
                           fill=(BRIGHT if j in (0, 5) else DIM), width=1.3, group=grp)

        # ---- 两条大括线 [ ] ----
        bw = 2.8
        # 左括线：竖脊夹在盾量/速度两条中间，上臂向右长、下臂向右短
        self._line("br_l_v", self.LBRACKET_X, 131.0, self.LBRACKET_X, 610.0, fill=BRIGHT, width=bw)
        self._line("br_l_top", self.LBRACKET_X, 131.0, 433.0, 131.0, fill=BRIGHT, width=bw)
        self._line("br_l_bot", self.LBRACKET_X, 610.0, 390.0, 610.0, fill=BRIGHT, width=bw)
        # 右括线：竖脊夹在加力/高度两条中间，上下臂向左
        self._line("br_r_v", self.RBRACKET_X, 133.0, self.RBRACKET_X, 605.0, fill=BRIGHT, width=bw)
        self._line("br_r_top", self.RBRACKET_X, 133.0, 778.0, 133.0, fill=BRIGHT, width=bw)
        self._line("br_r_bot", self.RBRACKET_X, 605.0, 778.0, 605.0, fill=BRIGHT, width=bw)

        # ---- 竖条填充 ----
        for kk in ("fill_shield", "fill_speed", "fill_boost", "fill_alt"):
            self._add(kk, self.c.create_polygon(0, 0, 0, 0, 0, 0, 0, 0, outline="", fill=MID))
        for kk in ("fill_shield", "fill_speed", "fill_boost", "fill_alt"):
            self.c.itemconfigure(self.it[kk], state="hidden")

        # ---- 左上状态：起落架 大灯 ESP 耦合 ----
        for i, (lab, yy) in enumerate((("起落架", 58.0), ("大灯", 99.0), ("ESP", 141.0), ("耦合", 183.0))):
            self._text("stat%d" % i, 262.0, yy, lab, 30, DIM, anchor="e")

        # ---- 速度：数值直接显示在原「速度」标签的位置 ----
        self._text("spd_val", 358.0, 90.0, "0", 48, BRIGHT, anchor="center", family=MONO)
        self._text("spd_unit", 412.0, 104.0, "m/s", 20, MID, anchor="w", family=MONO)

        # ---- 模式字 ----
        self._text("mode_lbl", 370.0, 630.0, "SCM", 42, BRIGHT, anchor="center", family=MONO)

        # ---- 左侧：盾量（SCM） ----
        xl = 298.0
        self._text("lbl_shield", xl, 312.0, "盾量", 36, BRIGHT, anchor="e", group="scm")
        self._text("val_shield", xl, 368.0, "0%", 48, BRIGHT, anchor="e", family=MONO, group="scm")
        # ---- 左侧：航行进度（NAV） ----
        self._text("lbl_nav", xl, 282.0, "航行进度", 32, MID, anchor="e", group="nav")
        self._text("val_nav", xl, 336.0, "0%", 44, BRIGHT, anchor="e", family=MONO, group="nav")
        self._text("nav_eta", xl, 390.0, "ETA --", 30, BRIGHT, anchor="e", family=MONO, group="nav")
        self._text("nav_stage", xl, 430.0, "待机", 24, MID, anchor="e", group="nav")

        # ---- 左下条件灯（两行） ----
        cond_texts = ("重力补偿", "巡航", "限速", "近距辅助", "稳定性")
        gap = 12.0
        x = 78.0
        for i in range(3):
            key = "cond%d" % i
            self._text(key, x, 577.0, cond_texts[i], 27, DIM, anchor="w")
            x += self._measure(cond_texts[i], 27) + gap
        x = 78.0
        for i in range(3, 5):
            key = "cond%d" % i
            self._text(key, x, 620.0, cond_texts[i], 27, DIM, anchor="w")
            x += self._measure(cond_texts[i], 27) + gap

        # ---- 右侧：加力 / 高度 ----
        self._text("lbl_boost", 822.0, 93.0, "加力", 40, BRIGHT, anchor="center")
        # 高度值直接显示在原「高度」标签的位置，字号小一号（次要信息）
        self._text("val_alt", 796.0, 348.0, "--", 34, BRIGHT, anchor="e", family=MONO, group="atmo")
        self._text("val_boost", 823.0, 631.0, "0%", 42, BRIGHT, anchor="center", family=MONO)

        # ---- 右上 FLARE / CHAFF ----
        xg = 895.0
        self._text("flare_txt", xg, 55.0, "FLARE --", 32, BRIGHT, anchor="w", family=MONO)
        self._text("chaff_txt", xg, 96.0, "CHAFF --", 32, BRIGHT, anchor="w", family=MONO)

        # ---- 右侧：G 值直接显示在原「G值」标签的位置，下面峰值 / G-SAFE ----
        self._text("g_val", xg, 342.0, "0.0 G", 44, BRIGHT, anchor="w", family=MONO)
        self._text("g_peak", xg, 392.0, "峰值 0.0", 25, MID, anchor="w")
        self._text("g_safe", xg, 436.0, "G-SAFE", 30, DIM, anchor="w", family=MONO)

        # ---- G 值右边的圆环：加力 output（0–1）----
        self.out_cx = 1085.0
        self.out_cy = 404.0
        self.out_n = 24
        out_r_in, out_r_out = 43.0, 55.0
        for i in range(self.out_n):
            ang = math.radians(-90.0 + 360.0 * i / self.out_n)
            ca, sa = math.cos(ang), math.sin(ang)
            self._line("outseg%d" % i,
                       self.out_cx + ca * out_r_in, self.out_cy + sa * out_r_in,
                       self.out_cx + ca * out_r_out, self.out_cy + sa * out_r_out,
                       fill=DIM, width=3.4)
        self._text("out_val", self.out_cx, self.out_cy - 3.0, "0%", 22, BRIGHT, anchor="center",
                   family=MONO)
        self._text("out_lbl", self.out_cx, self.out_cy + 22.0, "OUT", 13, MID, anchor="center",
                   family=MONO)

        # ---- 右下：大气密度 / 雷达高度 / 垂直速度（atmo，字号小一号） ----
        for i, (lab, key, yy) in enumerate((("大气密度", "dens", 566.0), ("雷达高度", "radalt", 604.0),
                                            ("垂直速度", "vs", 642.0))):
            self._text(key + "_lbl", xg, yy, lab, 25, MID, anchor="w", group="atmo")
            self._text(key + "_val", 1002.0, yy, "--", 24, BRIGHT, anchor="w", family=MONO, group="atmo")

        # ---- 航向带（atmo） ----
        self.hdg_cx = 590.0
        self.yh = 84.0
        self.half = 185.0
        self.ppd = self.half / 60.0
        self._text("hdg_val", self.hdg_cx, 50.0, "000°", 36, BRIGHT, anchor="s", family=MONO, group="atmo")
        self._line("hdg_base", self.hdg_cx - self.half, self.yh, self.hdg_cx + self.half, self.yh,
                   fill=MID, width=1.6, group="atmo")
        self._poly("hdg_ptr", [(self.hdg_cx - 8.0, self.yh - 16.0), (self.hdg_cx + 8.0, self.yh - 16.0),
                               (self.hdg_cx, self.yh)], fill=BRIGHT, group="atmo")
        self._hdg_ticks = []
        for i in range(28):
            key = "hdg_t%d" % i
            iid = self.c.create_line(0, 0, 0, 0, fill=MID, width=max(1, int(round(1.5 * self.k))))
            self._add(key, iid)
            self._hdg_ticks.append(key)
            self._group_members["atmo"].append(iid)
        self._hdg_labels = []
        for i in range(10):
            key = "hdg_l%d" % i
            iid = self.c.create_text(0, 0, text="", fill=MID, font=self._font(20, MONO), anchor="n")
            self._add(key, iid)
            self._hdg_labels.append(key)
            self._group_members["atmo"].append(iid)

        # ---- 10 个告警灯：两排 每排 5 个 ----
        self.lamp_names = ("动力", "武器", "推进", "护盾", "冷却", "量子", "雷达", "近距", "击中", "导弹")
        cell_w, gap_x, row_h, gap_y = 54.0, 8.0, 34.0, 8.0
        total_w = 5 * cell_w + 4 * gap_x
        x0 = 585.0 - total_w / 2.0
        row1_y = 623.0
        bw_lamp = max(1, int(round(1.5 * self.k)))
        for idx in range(10):
            row, col = divmod(idx, 5)
            xx = x0 + col * (cell_w + gap_x)
            yy = row1_y + row * (row_h + gap_y)
            flat = []
            for px, py in ((xx, yy), (xx + cell_w, yy), (xx + cell_w, yy + row_h), (xx, yy + row_h)):
                flat.extend(self._pt(px, py))
            r = self.c.create_polygon(*flat, outline=MID, fill="", width=bw_lamp)
            tx, ty = self._pt(xx + cell_w / 2.0, yy + row_h / 2.0)
            t = self.c.create_text(tx, ty,
                                   text=self.lamp_names[idx], fill=BRIGHT, font=self._font(22),
                                   anchor="center")
            self._lamp_rects.append(r)
            self._lamp_texts.append(t)

        self._set_group("scm", True)
        self._set_group("nav", False)
        self._set_group("atmo", True)
        self._cache.clear()

    # ------------------------------------------------------------- 更新
    def _set_bar(self, key, x, frac, color=MID, visible=True):
        frac = _clamp01(frac)
        if not visible or frac <= 0.0005:
            self._cfg(key, state="hidden")
            return
        pad = 3.0
        top = self.BAR_BOT - pad - (self.BAR_BOT - self.BAR_TOP - 2 * pad) * frac
        self._cfg(key, state="normal", fill=color)
        corners = []
        for px, py in ((x + pad, top), (x + self.BAR_W - pad, top),
                       (x + self.BAR_W - pad, self.BAR_BOT - pad), (x + pad, self.BAR_BOT - pad)):
            corners.extend(self._pt(px, py))
        self._xy(key, *corners)

    def update(self, data: dict, now: float):
        if not data:
            return
        vehicle = (data.get("vehicle") or {}).get("state") or {}
        flight = vehicle.get("flight") or {}
        inst = flight.get("instruments") or {}
        settings = flight.get("settings") or {}
        fstate = flight.get("state") or {}

        mm_mode = (vehicle.get("master_mode") or {}).get("mode", "")
        is_nav = "NAVIGATION" in mm_mode
        mode_text = "NAV" if is_nav else ("STEALTH" if "STEALTH" in mm_mode else "SCM")
        self._cfg("mode_lbl", text=mode_text)
        self._set_group("scm", not is_nav)
        self._set_group("nav", is_nav)

        density = _f(inst, "atmospheric_density", 0.0)
        in_atmo = density > 1e-9
        self._set_group("atmo", in_atmo)

        # 速度
        speed = _f(inst, "speed", 0.0)
        sp_full = 1500.0 if is_nav else 500.0
        self._cfg("spd_val", text="%d" % int(round(speed)))
        self._set_bar("fill_speed", self.SPEED_X, speed / sp_full, MID)

        # 左条：SCM 盾量 / NAV 航行进度
        if is_nav:
            q = vehicle.get("quantum_travel") or {}
            qs_short = q.get("state", "").replace("QUANTUM_TRAVEL_STATE_", "")
            spool = _f(q, "spool_ratio", 0.0)
            cal = _f(q, "calibration_ratio", 0.0)
            eta = q.get("eta_seconds")
            dist = q.get("remaining_distance_m")
            progress = 0.0
            if qs_short == "TRAVELING":
                if dist is not None:
                    d = float(dist)
                    if not self._qt_was_traveling or self._qt_total is None:
                        self._qt_total = d
                    else:
                        self._qt_total = max(self._qt_total, d)
                    if self._qt_total > 0:
                        progress = 1.0 - d / self._qt_total
                self._qt_was_traveling = True
                eta_txt = "ETA " + fmt_eta(eta) if eta is not None else "ETA --"
                stage = "跃迁中"
            else:
                self._qt_was_traveling = False
                self._qt_total = None
                eta_txt = "ETA --"
                if qs_short == "ALIGNING":
                    progress = cal if cal > 0 else spool
                    stage = "校准中" if cal > 0 else "充能中"
                elif qs_short == "COOLDOWN":
                    stage = "冷却中"
                elif qs_short == "IDLE":
                    stage = "就绪"
                elif qs_short == "OFF":
                    stage = "关闭"
                else:
                    stage = "待机"
            self._cfg("val_nav", text="%d%%" % int(round(_clamp01(progress) * 100)))
            self._cfg("nav_eta", text=eta_txt)
            self._cfg("nav_stage", text=stage)
            self._set_bar("fill_shield", self.SHIELD_X, progress, MID)
        else:
            shields = vehicle.get("shields") or {}
            level = _f(shields, "level", 0.0) if shields else 0.0
            self._cfg("val_shield", text="%d%%" % int(round(_clamp01(level) * 100)))
            self._set_bar("fill_shield", self.SHIELD_X, level, MID)

        # 加力
        boost = inst.get("boost") or {}
        reserves = _f(boost, "reserves", 0.0)
        critical = bool(boost.get("critical", False))
        self._cfg("val_boost", text="%d%%" % int(round(_clamp01(reserves) * 100)), fill=BRIGHT)
        self._set_bar("fill_boost", self.BOOST_X, reserves, MID)
        self._cfg("lbl_boost", fill=BRIGHT)

        # G 值右边的圆环：加力 output（当前推力输出 0–1），24 段刻度
        out = _clamp01(_f(boost, "output", 0.0))
        lit = int(round(out * self.out_n))
        if out > 0.001 and lit == 0:
            lit = 1
        if lit != self._out_lit:
            for i in range(self.out_n):
                self.c.itemconfigure(self.it["outseg%d" % i],
                                     fill=(BRIGHT if i < lit else DIM))
            self._out_lit = lit
        self._cfg("out_val", text="%d%%" % int(round(out * 100)),
                  fill=(BRIGHT if (out > 0.004 or boost.get("engaged")) else MID))

        # 高度 / 大气数据
        if in_atmo:
            alt = inst.get("altitude")
            radar = _f(inst, "radar_altitude", 3.4e38)
            alt_val = float(alt) if alt is not None else (radar if radar < 1e30 else None)
            self._cfg("val_alt", text=("%d m" % int(round(alt_val))) if alt_val is not None else "--")
            self._set_bar("fill_alt", self.ALT_X, (alt_val or 0.0) / 100000.0, MID)
            self._cfg("dens_val", text=fmt_density(density) + " kg/m³")
            self._cfg("radalt_val", text=("%d m" % int(round(radar))) if radar < 1e30 else "--")
            self._cfg("vs_val", text="%+d m/s" % int(round(_f(inst, "vertical_speed_indicator", 0.0))))
        else:
            self._cfg("fill_alt", state="hidden")

        # G 值
        gm = inst.get("g_meter") or {}
        self._cfg("g_val", text="%.1f G" % _f(gm, "current", 0.0))
        self._cfg("g_peak", text="峰值 %.1f" % _f(gm, "max", 0.0))
        gs = settings.get("ifcs_g_safe") or {}
        self._cfg("g_safe", text="G-SAFE", fill=(BRIGHT if gs.get("active") else DIM))

        # 左上状态
        gear_state = fstate.get("gear", "")
        gear_down = gear_state.endswith("_DEPLOYED") or gear_state.endswith("_DEPLOYING")
        for i, on in enumerate((
            gear_down,
            bool(vehicle.get("lights_enabled", False)),
            bool((settings.get("ifcs_esp") or {}).get("active", False)),
            bool((settings.get("ifcs_coupled") or {}).get("active", False)),
        )):
            self._cfg("stat%d" % i, fill=(BRIGHT if on else DIM))

        # 左下条件灯
        prox = settings.get("ifcs_proximity_assist") or {}
        prox_l = settings.get("ifcs_proximity_assist_landing") or {}
        for i, on in enumerate((
            bool((settings.get("ifcs_gravity_compensation") or {}).get("active", False)),
            bool((settings.get("ifcs_cruise_mode") or {}).get("active", False)),
            bool((settings.get("ifcs_speed_limiter") or {}).get("active", False)),
            bool(prox.get("active", False) or prox_l.get("active", False)),
            bool((settings.get("ifcs_stability") or {}).get("active", False)),
        )):
            self._cfg("cond%d" % i, fill=(BRIGHT if on else DIM))

        # 反制措施
        flare = chaff = None
        for cm in ((data.get("weapons") or {}).get("countermeasures", []) or []):
            typ = cm.get("type", "")
            amt = int(cm.get("amount", 0))
            if typ.endswith("DECOY"):
                flare = (flare or 0) + amt
            elif typ.endswith("NOISE"):
                chaff = (chaff or 0) + amt
        self._cfg("flare_txt", text=("FLARE %d" % flare) if flare is not None else "FLARE --")
        self._cfg("chaff_txt", text="CHAFF %s" % ("--" if chaff is None else str(chaff)))

        if in_atmo:
            self._update_heading(_f(inst, "heading", 0.0))
        self._update_lamps(vehicle.get("annunciators") or {}, now)

    def _update_heading(self, heading):
        h = heading % 360.0
        self._cfg("hdg_val", text="%03d°" % (int(round(h)) % 360))
        ticks = []
        labels = []
        start = int(math.floor((h - 60.0) / 5.0)) * 5
        end = int(math.ceil((h + 60.0) / 5.0)) * 5
        for a in range(start, end + 1, 5):
            delta = a - h
            if abs(delta) > 60.01:
                continue
            x = self.hdg_cx + delta * self.ppd
            norm = a % 360
            major = (norm % 30 == 0)
            mid = (norm % 15 == 0)
            ln = 22.0 if major else (15.0 if mid else 9.0)
            ticks.append((x, ln, major))
            if major:
                labels.append((x, norm))
        for i, key in enumerate(self._hdg_ticks):
            if i < len(ticks):
                x, ln, major = ticks[i]
                p0 = self._pt(x, self.yh)
                p1 = self._pt(x, self.yh + ln)
                self._xy(key, p0[0], p0[1], p1[0], p1[1])
                self._cfg(key, state="normal", fill=(BRIGHT if major else MID))
            else:
                self._cfg(key, state="hidden")
        yy = self.yh + 22.0 + 5.0
        for i, key in enumerate(self._hdg_labels):
            if i < len(labels):
                x, norm = labels[i]
                p = self._pt(x, yy)
                self._xy(key, p[0], p[1])
                self._cfg(key, text="%03d" % norm, state="normal")
            else:
                self._cfg(key, state="hidden")

    def _update_lamps(self, ann: dict, now: float):
        blink_on = int(now * 2.2) % 2 == 0
        keys = ("pwr", "wpn", "thr", "shld", "cool", "qdrv", "radr", "prox", "hit", "misl")
        for i, k in enumerate(keys):
            raw = ann.get(k, "")
            st = raw.replace("ANNUNCIATOR_STATE_", "") if isinstance(raw, str) else ""
            border, color, fill = DIM, DIM, ""
            if st == "NOMINAL":
                border, color = MID, BRIGHT
            elif st == "OFF":
                border, color = FAINT, DIM
            elif st == "MINOR_ON":
                border, color = AMBER, AMBER
            elif st == "MINOR_FLASHING":
                border, color = (AMBER, AMBER) if blink_on else (AMBER_DIM, AMBER_DIM)
            elif st == "MAJOR_ON":
                border, color, fill = RED, RED, "#2a0808"
            elif st == "MAJOR_FLASHING":
                if blink_on:
                    border, color, fill = RED, RED, "#2a0808"
                else:
                    border, color = RED_DIM, RED_DIM
            r = self._lamp_rects[i]
            t = self._lamp_texts[i]
            ck_r = ("lamp_r", i)
            ck_t = ("lamp_t", i)
            if self._cache.get(ck_r) != (border, fill):
                self.c.itemconfigure(r, outline=border, fill=fill)
                self._cache[ck_r] = (border, fill)
            if self._cache.get(ck_t) != color:
                self.c.itemconfigure(t, fill=color)
                self._cache[ck_t] = color


class LegacyHudRenderer(HudRenderer):
    """星际公民 3.2x 老 HUD 风格：黄绿磷光、圆角小框、左侧微微内弯的速度弧。

    设计画布按示意图 1435x568，元素坐标直接取示意图；继承 HudRenderer 的坐标/平移/滚转机制。
    右侧武器弹药绿框因遥测拿不到弹药余量，不做。
    """

    DESIGN_W = 1500.0
    DESIGN_H = 670.0

    LB = "#c9ff4d"
    LM = "#8fd22b"
    LD = "#507d19"
    LF = "#233a0c"
    LAMBER = "#ffb000"
    LRED = "#ff4b3e"

    def _warp_xy(self, x, y):
        """三乘三网格封套（按参考图）：
        - 上下边中点在中间列往横向中线压（中间列纵向压缩，越靠左右越不压）；
        - 左右边中点在中横线处向外扩（中横线横向外扩，越靠上下越不扩）；
        - 四角不动，中心不动。x 的纵向缩放与 y 的横向缩放分开，所以直线会被带成弧。
        """
        c = getattr(self, "curvature", 0.0)
        if c <= 1e-4:
            return x, y
        cx = self.DESIGN_W * 0.5
        cy = self.DESIGN_H * 0.5
        dx = x - cx
        dy = y - cy
        u = dx / cx
        v = dy / cy
        # 默认弯曲 0.6：中间列纵向压 36%，中横线横向外扩 4.8%（参考图量出来的比例）
        sy = 1.0 - (0.60 * c) * (1.0 - u * u)
        sx = 1.0 + (0.08 * c) * (1.0 - v * v)
        return cx + dx * sx, cy + dy * sy

    def _local_warp(self, x, y):
        """数值求 warp 的局部雅可比：返回 (局部旋转角度° 屏幕顺时针为正, 局部缩放)。"""
        if getattr(self, "curvature", 0.0) <= 1e-4:
            return 0.0, 1.0
        x0, y0 = self._warp_xy(x, y)
        x1, y1 = self._warp_xy(x + 2.0, y)
        x2, y2 = self._warp_xy(x, y + 2.0)
        ux, uy = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        vx, vy = (x2 - x0) / 2.0, (y2 - y0) / 2.0
        ang = math.degrees(math.atan2(uy, ux))
        sx = math.hypot(ux, uy)
        sy = math.hypot(vx, vy)
        return ang, max(0.2, min(2.0, (sx + sy) / 2.0))

    def _pt(self, x, y):
        xw, yw = self._warp_xy(x, y)
        return super()._pt(xw, yw)

    def _text(self, key, x, y, text, px, fill=None, anchor="center", family=YH, bold=True, group=None):
        """文字也参与变形：按所在位置的局部旋转 + 局部缩放创建（弯曲后字会跟着歪/缩）。"""
        if fill is None:
            fill = self.LB
        ang, sc = self._local_warp(x, y)
        f = self._font(px * sc, family, bold)
        tx, ty = self._pt(x, y)
        i = self.c.create_text(tx, ty, text=text, fill=fill, font=f, anchor=anchor,
                               angle=(-ang - self.roll_deg) if (ang or self.roll_deg) else 0)
        return self._add(key, i, group)

    def _rrect(self, key, x0, y0, x1, y1, r=5.0, outline=None, fill="", width=2.0, group=None):
        outline = self.LM if outline is None else outline
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        pts = [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
               (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)]
        flat = []
        for px, py in pts:
            flat.extend(self._pt(px, py))
        i = self.c.create_polygon(*flat, outline=outline, fill=fill,
                                  width=max(1, int(round(width * self.k))))
        return self._add(key, i, group)

    def _polyline(self, key, pts, fill=None, width=2.2, group=None):
        fill = self.LM if fill is None else fill
        flat = []
        for px, py in pts:
            flat.extend(self._pt(px, py))
        i = self.c.create_line(*flat, fill=fill, width=max(1, int(round(width * self.k))),
                               capstyle="butt", joinstyle="round")
        return self._add(key, i, group)

    def _make_fill(self, key, fill=None):
        fill = self.LB if fill is None else fill
        i = self.c.create_polygon(0, 0, 0, 0, 0, 0, 0, 0, outline="", fill=fill)
        self._add(key, i)
        self.c.itemconfigure(i, state="hidden")

    def _set_fill(self, key, x0, y0, x1, y1, frac, color, visible=True, pad=2.4):
        frac = _clamp01(frac)
        if not visible or frac <= 0.0005 or x1 <= x0 or y1 <= y0:
            self._cfg(key, state="hidden")
            return
        p = min(pad, (x1 - x0) / 3.0, (y1 - y0) / 3.0)
        top = y1 - p - (y1 - y0 - 2 * p) * frac
        flat = []
        for px, py in ((x0 + p, top), (x1 - p, top), (x1 - p, y1 - p), (x0 + p, y1 - p)):
            flat.extend(self._pt(px, py))
        self._cfg(key, state="normal", fill=color)
        self._xy(key, *flat)

    # -------------------------------------------------------------- build
    def _build(self):
        # 加力条：底色隐藏填充先建，再建外框和刻度
        self._make_fill("boost_fill")
        self._make_fill("h_fill")
        self._make_fill("q_fill")

        # 左：加力
        self._text("lbl_boost", 311.0, 100.0, "加力", 36, self.LB, anchor="center")
        self._text("val_boost", 274.0, 168.0, "100%", 40, self.LB, anchor="e", family=MONO)
        self._rrect("boost_frame", 292.0, 150.0, 329.0, 460.0, r=5.0, outline=self.LM, width=2.4)
        for i, frac in enumerate((0.25, 0.5, 0.75)):
            y = 460.0 - 2.4 - (460.0 - 150.0 - 4.8) * frac
            self._line("boost_grid%d" % i, 294.5, y, 326.5, y, fill=self.LF, width=1.2)
        self._text("out_lbl", 310.0, 495.0, "output", 28, self.LM, anchor="center", family=MONO)
        self._text("out_val", 310.0, 525.0, "0%", 24, self.LB, anchor="center", family=MONO)

        # 左侧大括弧：先按直线画，渲染时由 _pt() 的整体弯曲带出微妙的弧
        pts = [(443.0, 30.0), (474.0, 30.0)]
        n = 24
        for i in range(1, n):
            y = 30.0 + (640.0 - 30.0) * (i / n)
            pts.append((474.0, y))
        pts += [(474.0, 640.0), (443.0, 640.0)]
        self._polyline("legacy_arc", pts, fill=self.LM, width=2.6)
        # 会滑动的速度数值尺：刻度线和数字每帧按当前速度沿括弧上下滚
        self._speed_ticks = []
        for i in range(26):
            key = "speed_t%d" % i
            self._line(key, 0.0, 0.0, 0.0, 0.0, fill=self.LM, width=1.5)
            self._speed_ticks.append(key)
        self._speed_labels = []
        for i in range(8):
            key = "speed_l%d" % i
            self._text(key, 486.0, 335.0, "", 24, self.LM, anchor="w", family=MONO)
            self._speed_labels.append(key)

        # 速度读数（替换示意图“速度”标签位置；带小框和模式）
        self._rrect("speed_box", 340.0, 295.0, 438.0, 371.0, r=8.0, outline=self.LM, width=2.2)
        self._text("mode_txt", 353.0, 315.0, "SCM", 15, self.LM, anchor="w", family=MONO)
        self._text("spd_val", 389.0, 345.0, "0", 44, self.LB, anchor="center", family=MONO)
        self._text("spd_unit", 432.0, 360.0, "m/s", 14, self.LM, anchor="e", family=MONO)
        self._line("speed_ref", 440.0, 335.0, 474.0, 335.0, fill=self.LB, width=2.0)

        # 左下状态小框：垂直起降 / 耦合 / ESP / 起落架
        self._lstat = []
        labels = ("垂直起降", "耦合", "ESP", "起落架")
        x = 22.0
        y0, y1 = 576.0, 618.0
        for i, lab in enumerate(labels):
            w = max(54.0, self._measure(lab, 25) + 18.0)
            key = "lstat%d" % i
            self._rrect(key + "_box", x, y0, x + w, y1, r=5.0, outline=self.LD, width=1.8)
            self._text(key + "_txt", x + w / 2.0, (y0 + y1) / 2.0, lab, 25, self.LD, anchor="center")
            self._lstat.append(key)
            x += w + 12.0

        # 右下：高度 / 过载（数值显示在标签下方），过载下面 G-SAFE
        self._text("alt_lbl", 827.0, 542.0, "高度", 22, self.LM, anchor="center")
        self._text("alt_val", 827.0, 577.0, "--", 30, self.LB, anchor="center", family=MONO)
        self._text("g_lbl", 947.0, 542.0, "过载", 22, self.LM, anchor="center")
        self._text("g_val", 947.0, 577.0, "0.0 G", 30, self.LB, anchor="center", family=MONO)
        self._text("g_safe", 947.0, 613.0, "G-SAFE", 19, self.LD, anchor="center", family=MONO)

        # 右下：氢油 / 量子油 两条小竖条
        self._rrect("h_frame", 1003.0, 531.0, 1031.0, 588.0, r=4.0, outline=self.LM, width=2.0)
        self._rrect("q_frame", 1077.0, 531.0, 1105.0, 588.0, r=4.0, outline=self.LM, width=2.0)
        self._text("h_pct", 1017.0, 523.0, "--", 17, self.LM, anchor="s", family=MONO)
        self._text("q_pct", 1091.0, 523.0, "--", 17, self.LM, anchor="s", family=MONO)
        self._text("h_lbl", 1017.0, 608.0, "氢油", 25, self.LB, anchor="center")
        self._text("q_lbl", 1091.0, 608.0, "量子油", 25, self.LB, anchor="center")

        # 右下角三个并排灯框：[锁定灯] [FLARE / 数量] [CHAFF / 数量]
        self._rrect("lock_box", 1134.0, 542.0, 1228.0, 614.0, r=4.0, outline=self.LD, width=1.8)
        self._text("lock_txt", 1181.0, 578.0, "锁定灯", 24, self.LD, anchor="center")
        self._rrect("flare_box", 1234.0, 542.0, 1328.0, 614.0, r=4.0, outline=self.LM, width=1.8)
        self._text("fl_name", 1281.0, 562.0, "FLARE", 22, self.LB, anchor="center", family=MONO)
        self._text("fl_cnt", 1281.0, 593.0, "--", 26, self.LB, anchor="center", family=MONO)
        self._rrect("chaff_box", 1334.0, 542.0, 1428.0, 614.0, r=4.0, outline=self.LM, width=1.8)
        self._text("ch_name", 1381.0, 562.0, "CHAFF", 22, self.LB, anchor="center", family=MONO)
        self._text("ch_cnt", 1381.0, 593.0, "--", 26, self.LB, anchor="center", family=MONO)

        self._cache.clear()

    def _update_speed_tape(self, speed):
        """像高度计一样：速度刻度尺沿大括弧上下滑动，当前速度对齐在速度框中线 y=335。"""
        ppm = 1.0          # 每 m/s 对应的设计像素
        cy = 335.0
        y_min, y_max = 36.0, 632.0
        step = 25
        v_lo = int(math.floor(speed - (cy - y_min) / ppm))
        v_hi = int(math.ceil(speed + (y_max - cy) / ppm))
        first = int(math.floor(v_lo / step)) * step
        ticks = []
        for val in range(first, v_hi + step, step):
            if val < 0:
                continue
            y = cy - (val - speed) * ppm
            if y < y_min or y > y_max:
                continue
            major = (val % 100 == 0)
            mid = (val % 50 == 0)
            ln = 18.0 if major else (12.0 if mid else 6.0)
            ticks.append((val, y, ln, major, mid))
        for i, key in enumerate(self._speed_ticks):
            if i < len(ticks):
                val, y, ln, major, mid = ticks[i]
                p0 = self._pt(474.0, y)
                p1 = self._pt(474.0 - ln, y)
                self._xy(key, p0[0], p0[1], p1[0], p1[1])
                self._cfg(key, state="normal",
                          fill=(self.LB if major else (self.LM if mid else self.LD)))
            else:
                self._cfg(key, state="hidden")
        labels = [(val, y) for val, y, ln, major, mid in ticks if major]
        for i, key in enumerate(self._speed_labels):
            if i < len(labels):
                val, y = labels[i]
                p = self._pt(486.0, y)
                self._xy(key, p[0], p[1])
                ang, sc = self._local_warp(500.0, y)
                self._cfg(key, state="normal", text="%d" % val,
                          angle=(-ang - self.roll_deg))
            else:
                self._cfg(key, state="hidden")

    # -------------------------------------------------------------- update
    def update(self, data: dict, now: float):
        if not data:
            return
        vehicle = (data.get("vehicle") or {}).get("state") or {}
        flight = vehicle.get("flight") or {}
        inst = flight.get("instruments") or {}
        settings = flight.get("settings") or {}
        fstate = flight.get("state") or {}

        mm_mode = (vehicle.get("master_mode") or {}).get("mode", "")
        mode_text = "NAV" if "NAVIGATION" in mm_mode else ("STLTH" if "STEALTH" in mm_mode else "SCM")
        self._cfg("mode_txt", text=mode_text)

        # 速度
        speed = _f(inst, "speed", 0.0)
        self._cfg("spd_val", text="%d" % int(round(speed)))
        self._update_speed_tape(speed)

        # 加力：条亮起的部分 = reserves（加力消耗，越用越少）；左侧百分比跟着亮条顶端向下移动
        boost = inst.get("boost") or {}
        reserves = _clamp01(_f(boost, "reserves", 0.0))
        out = _clamp01(_f(boost, "output", 0.0))
        critical = bool(boost.get("critical", False))
        self._cfg("val_boost", text="%d%%" % int(round(reserves * 100)), fill=self.LB)
        self._cfg("out_val", text="%d%%" % int(round(out * 100)), fill=self.LB)
        self._set_fill("boost_fill", 292.0, 150.0, 329.0, 460.0, reserves, self.LB, pad=2.6)
        pad_b = 2.6
        top_res = 460.0 - pad_b - (460.0 - 150.0 - 2 * pad_b) * reserves
        y_txt = min(447.0, top_res + 16.0)
        vb = self._pt(274.0, y_txt)
        self._xy("val_boost", vb[0], vb[1])

        # 高度：只在大气层内有值
        density = _f(inst, "atmospheric_density", 0.0)
        in_atmo = density > 1e-9
        if in_atmo:
            alt = inst.get("altitude")
            radar = _f(inst, "radar_altitude", 3.4e38)
            alt_val = float(alt) if alt is not None else (radar if radar < 1e30 else None)
            self._cfg("alt_val", text=("%d m" % int(round(alt_val))) if alt_val is not None else "--")
        else:
            self._cfg("alt_val", text="--")

        # 过载
        gm = inst.get("g_meter") or {}
        self._cfg("g_val", text="%.1f G" % _f(gm, "current", 0.0))
        gs = settings.get("ifcs_g_safe") or {}
        self._cfg("g_safe", fill=(self.LB if gs.get("active") else self.LD))

        # 氢油 / 量子油
        hfuel = _clamp01(_f(inst, "hydrogen_fuel", 0.0))
        self._cfg("h_pct", text="%d%%" % int(round(hfuel * 100)))
        self._set_fill("h_fill", 1003.0, 531.0, 1031.0, 588.0, hfuel, self.LB, pad=2.2)
        if "quantum_fuel" in inst:
            qf = _clamp01(_f(inst, "quantum_fuel", 0.0))
            self._cfg("q_pct", text="%d%%" % int(round(qf * 100)))
            self._set_fill("q_fill", 1077.0, 531.0, 1105.0, 588.0, qf, self.LB, pad=2.2)
        else:
            self._cfg("q_pct", text="--")
            self._set_fill("q_fill", 1077.0, 531.0, 1105.0, 588.0, 0.0, self.LB, visible=False)

        # 反制措施
        flare = chaff = None
        for cm in ((data.get("weapons") or {}).get("countermeasures", []) or []):
            typ = cm.get("type", "")
            amt = int(cm.get("amount", 0))
            if typ.endswith("DECOY"):
                flare = (flare or 0) + amt
            elif typ.endswith("NOISE"):
                chaff = (chaff or 0) + amt
        self._cfg("ch_cnt", text=("--" if chaff is None else str(chaff)))
        self._cfg("fl_cnt", text=("--" if flare is None else str(flare)))
        locked = bool(((data.get("weapons") or {}).get("settings") or {}).get("gimbals_locked", False))
        if locked:
            self._cfg("lock_box", outline=self.LB, fill="#314a10")
            self._cfg("lock_txt", fill=self.LB)
        else:
            self._cfg("lock_box", outline=self.LD, fill="")
            self._cfg("lock_txt", fill=self.LD)

        # 左下状态框
        vtol_s = str(fstate.get("vtol", ""))
        vtol_on = vtol_s.endswith("_DEPLOYED") or vtol_s.endswith("_DEPLOYING")
        gear_s = str(fstate.get("gear", ""))
        gear_on = gear_s.endswith("_DEPLOYED") or gear_s.endswith("_DEPLOYING")
        states = (
            vtol_on,
            bool((settings.get("ifcs_coupled") or {}).get("active", False)),
            bool((settings.get("ifcs_esp") or {}).get("active", False)),
            gear_on,
        )
        for i, on in enumerate(states):
            key = self._lstat[i]
            if on:
                self._cfg(key + "_box", outline=self.LB, fill="#314a10")
                self._cfg(key + "_txt", fill=self.LB)
            else:
                self._cfg(key + "_box", outline=self.LD, fill="")
                self._cfg(key + "_txt", fill=self.LD)


class TkOverlayWindow:
    """旧的全屏透明 Tk 窗口（黑色是透明色键）——GL 初始化失败时的后备。"""

    def __init__(self, master: tk.Misc, W: int, H: int, user_scale: float = 1.0,
                 user_offset_y: float = 0.0, style: str = "modern", curvature: float = 0.6,
                 flare_salvo: int = 1, twist_x: float = 0.1, twist_y: float = 0.1,
                 user_offset_x: float = 0.0, opacity: float = 1.0):
        self.W, self.H = W, H
        self.user_scale = user_scale
        self.user_offset_y = user_offset_y
        self.user_offset_x = user_offset_x
        self.opacity = max(0.1, min(1.0, float(opacity)))
        self.style = style if style in ("modern", "legacy") else "modern"
        self.user_curvature = max(0.0, min(1.0, float(curvature)))
        self.flare_salvo_default = max(1, min(50, int(flare_salvo)))
        self.twist_x = max(-1.0, min(1.0, float(twist_x)))
        self.twist_y = max(-1.0, min(1.0, float(twist_y)))
        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg="black")
        self.win.geometry("%dx%d+0+0" % (W, H))
        try:
            self.win.attributes("-transparentcolor", "black")
        except tk.TclError:
            pass
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass
        try:
            self.win.attributes("-alpha", self.opacity)
        except tk.TclError:
            pass
        self.canvas = tk.Canvas(self.win, width=W, height=H, bg="black", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.renderer = self._make_renderer()
        self.visible = False
        self._style_done = False
        self._hwnd = None
        self._win_x = 0
        self._win_y = 0
        self._need_flush = False

    def _make_renderer(self):
        cls = LegacyHudRenderer if self.style == "legacy" else HudRenderer
        return cls(self.canvas, self.W, self.H, self.user_scale, self.user_offset_y,
                   curvature=self.user_curvature, flare_salvo=self.flare_salvo_default,
                   twist_x=self.twist_x, twist_y=self.twist_y, offset_x_pct=self.user_offset_x)

    def set_style(self, style: str):
        style = style if style in ("modern", "legacy") else "modern"
        if style == self.style:
            return
        self.style = style
        self.canvas.delete("all")
        self.renderer = self._make_renderer()
        self._need_flush = True

    def rebuild(self):
        """按当前样式/缩放/弯曲/配色重建全部图元（改色后用）。"""
        self.canvas.delete("all")
        self.renderer = self._make_renderer()
        self._need_flush = True

    def set_curvature(self, curvature: float):
        try:
            c = max(0.0, min(1.0, float(curvature)))
        except (TypeError, ValueError):
            c = 0.6
        if abs(c - self.user_curvature) < 1e-4:
            return
        self.user_curvature = c
        if self.style == "legacy":
            self.canvas.delete("all")
            self.renderer = self._make_renderer()

    def set_opacity(self, alpha: float):
        try:
            a = max(0.1, min(1.0, float(alpha)))
        except (TypeError, ValueError):
            return
        self.opacity = a
        try:
            self.win.attributes("-alpha", a)
        except tk.TclError:
            pass

    def set_user_scale(self, scale: float):
        self.set_transform(scale, self.user_offset_y)

    def set_transform(self, scale: float, offset_y_pct: float, offset_x_pct: float = None):
        scale = max(0.1, min(2.5, float(scale)))
        offset_y_pct = max(-100.0, min(100.0, float(offset_y_pct)))
        if offset_x_pct is None:
            offset_x_pct = self.user_offset_x
        offset_x_pct = max(-100.0, min(100.0, float(offset_x_pct)))
        if (abs(scale - self.user_scale) < 1e-4 and abs(offset_y_pct - self.user_offset_y) < 1e-4
                and abs(offset_x_pct - self.user_offset_x) < 1e-4):
            return
        self.user_scale = scale
        self.user_offset_y = offset_y_pct
        self.user_offset_x = offset_x_pct
        self.canvas.delete("all")
        self.renderer = self._make_renderer()
        self._need_flush = True

    def set_head_offset(self, dx, dy):
        self._move_window(dx, dy)

    def set_head_transform(self, dx, dy, roll_deg=0.0):
        try:
            roll_deg = float(roll_deg)
        except (TypeError, ValueError):
            roll_deg = 0.0
        if abs(roll_deg - self.renderer.roll_deg) > 1e-4:
            self.renderer.set_head_roll(roll_deg)
            self._need_flush = True
        self._move_window(dx, dy)

    def set_head_translation(self, dx, dy):
        # 平移用 DWM 挪整扇窗口，不重画画布
        self._move_window(dx, dy)

    def _move_window(self, dx, dy):
        try:
            nx, ny = int(round(float(dx))), int(round(float(dy)))
        except (TypeError, ValueError):
            return
        if nx == self._win_x and ny == self._win_y:
            return
        self._win_x, self._win_y = nx, ny
        if self._style_done and self._hwnd:
            try:
                ctypes.windll.user32.SetWindowPos(self._hwnd, 0, nx, ny, 0, 0, 0x15)
                return
            except Exception:
                pass
        try:
            self.win.geometry("+%d+%d" % (nx, ny))
        except tk.TclError:
            pass

    def flush(self):
        if not self._need_flush:
            return
        self._need_flush = False
        try:
            self.canvas.update_idletasks()
        except Exception:
            pass

    def _apply_style(self):
        if self._style_done:
            return
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetAncestor(self.win.winfo_id(), 2) or self.win.winfo_id()
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOOLWINDOW = 0x00000080
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            want = style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, want)
            now_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if now_style & (WS_EX_TRANSPARENT | WS_EX_NOACTIVATE) == (WS_EX_TRANSPARENT | WS_EX_NOACTIVATE):
                self._style_done = True
            self._hwnd = hwnd
        except Exception:
            pass

    def show(self):
        if not self.visible:
            self.win.deiconify()
            self.win.attributes("-topmost", True)
            self.visible = True

    def hide(self):
        if self.visible:
            self.win.withdraw()
            self.visible = False

    def update(self, data: dict, now: float):
        self.renderer.update(data, now)
        self.canvas.update_idletasks()
        self._need_flush = False
        # 样式要等窗口真正映射、画完第一帧之后再套；
        # 映射前就拿 hwnd 去改 exstyle，窗口会变成看不见。
        if self.visible and not self._style_done:
            self._apply_style()


class GpuOverlayWindow:
    """OpenGL 合成层覆盖窗：内容 20Hz 栅格化成一张纹理，平移/滚转 60Hz 由 GPU 矩阵完成。"""

    def __init__(self, master: tk.Misc, W: int, H: int, user_scale: float = 1.0,
                 user_offset_y: float = 0.0, style: str = "modern", curvature: float = 0.6,
                 flare_salvo: int = 1, twist_x: float = 0.1, twist_y: float = 0.1,
                 user_offset_x: float = 0.0, opacity: float = 1.0):
        from .gl_renderer import PillowCanvas, GLPresenter
        self.W, self.H = int(W), int(H)
        self.user_scale = user_scale
        self.user_offset_y = user_offset_y
        self.user_offset_x = user_offset_x
        self.opacity = max(0.1, min(1.0, float(opacity)))
        self.style = style if style in ("modern", "legacy") else "modern"
        self.user_curvature = max(0.0, min(1.0, float(curvature)))
        self.flare_salvo_default = max(1, min(50, int(flare_salvo)))
        self.twist_x = max(-1.0, min(1.0, float(twist_x)))
        self.twist_y = max(-1.0, min(1.0, float(twist_y)))
        self._head_dx = 0.0
        self._head_dy = 0.0
        self._head_roll = 0.0
        self.canvas = PillowCanvas()
        self.presenter = GLPresenter(W, H)
        self.renderer = self._make_renderer()
        self.visible = False
        self._geom = None       # (left, top, w, h) 纹理在屏幕基坐标里的位置
        self._last_key = None
        self._frames = 0
        self._renders = 0

    def _make_renderer(self):
        cls = LegacyHudRenderer if self.style == "legacy" else HudRenderer
        return cls(self.canvas, self.W, self.H, self.user_scale, self.user_offset_y,
                   curvature=self.user_curvature, flare_salvo=self.flare_salvo_default,
                   twist_x=self.twist_x, twist_y=self.twist_y, offset_x_pct=self.user_offset_x)

    def set_style(self, style: str):
        style = style if style in ("modern", "legacy") else "modern"
        if style == self.style:
            return
        self.style = style
        self.canvas.delete("all")
        self.renderer = self._make_renderer()
        self._geom = None
        self._last_key = None
        self.flush()

    def rebuild(self):
        self.canvas.delete("all")
        self.renderer = self._make_renderer()
        self._geom = None
        self._last_key = None
        self.flush()

    def set_curvature(self, curvature: float):
        try:
            c = max(0.0, min(1.0, float(curvature)))
        except (TypeError, ValueError):
            c = 0.6
        if abs(c - self.user_curvature) < 1e-4:
            return
        self.user_curvature = c
        if self.style == "legacy":
            self.canvas.delete("all")
            self.renderer = self._make_renderer()
            self._geom = None
            self._last_key = None
            self.flush()

    def set_opacity(self, alpha: float):
        try:
            a = max(0.1, min(1.0, float(alpha)))
        except (TypeError, ValueError):
            return
        if abs(a - self.opacity) < 1e-4:
            return
        self.opacity = a
        self._last_key = None
        self.flush()

    def set_user_scale(self, scale: float):
        self.set_transform(scale, self.user_offset_y)

    def set_transform(self, scale: float, offset_y_pct: float, offset_x_pct: float = None):
        scale = max(0.1, min(2.5, float(scale)))
        offset_y_pct = max(-100.0, min(100.0, float(offset_y_pct)))
        if offset_x_pct is None:
            offset_x_pct = self.user_offset_x
        offset_x_pct = max(-100.0, min(100.0, float(offset_x_pct)))
        if (abs(scale - self.user_scale) < 1e-4 and abs(offset_y_pct - self.user_offset_y) < 1e-4
                and abs(offset_x_pct - self.user_offset_x) < 1e-4):
            return
        self.user_scale = scale
        self.user_offset_y = offset_y_pct
        self.user_offset_x = offset_x_pct
        self.canvas.delete("all")
        self.renderer = self._make_renderer()
        self._geom = None
        self._last_key = None
        self.flush()

    def set_head_offset(self, dx, dy):
        self.set_head_translation(dx, dy)

    def set_head_transform(self, dx, dy, roll_deg=0.0):
        try:
            dx = float(dx)
            dy = float(dy)
            roll_deg = float(roll_deg)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(dx) and math.isfinite(dy) and math.isfinite(roll_deg)):
            return
        self._head_dx, self._head_dy, self._head_roll = dx, dy, roll_deg

    def set_head_translation(self, dx, dy):
        try:
            dx = float(dx)
            dy = float(dy)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(dx) and math.isfinite(dy)):
            return
        self._head_dx, self._head_dy = dx, dy

    def _render_content(self):
        r = self.renderer
        pad = 32
        left = int(math.floor(r.ox - pad))
        top = int(math.floor(r.oy - pad))
        right = int(math.ceil(r.ox + r.design_w * r.k + pad))
        bottom = int(math.ceil(r.oy + r.design_h * r.k + pad))
        w = max(8, right - left)
        h = max(8, bottom - top)
        img = self.canvas.render(left, top, w, h)
        if w * h <= 4_000_000:
            self.presenter.set_image(img)
            self._geom = (left, top, w, h)
        else:
            # 极端缩放保护：退回裁剪到屏幕大小
            self.presenter.set_image(img)
            self._geom = (left, top, w, h)
        self._renders += 1

    def flush(self):
        self.presenter.poll()
        if not self.visible:
            return
        content_changed = self.canvas.dirty or self._geom is None
        if content_changed:
            self._render_content()
        key = (round(self._head_dx, 2), round(self._head_dy, 2),
               round(self._head_roll, 3), round(self.opacity, 3))
        if content_changed or key != self._last_key:
            left, top, w, h = self._geom
            self.presenter.draw(left, top, w, h, self._head_dx, self._head_dy,
                                self._head_roll, self.opacity)
            self._last_key = key
            self._frames += 1

    def show(self):
        if not self.visible:
            self.visible = True
            self.presenter.show()
            self._last_key = None

    def hide(self):
        if self.visible:
            self.visible = False
            self.presenter.hide()
            self._last_key = None

    def update(self, data: dict, now: float):
        self.renderer.update(data, now)
        self.flush()


class OverlayWindow:
    """优先用 OpenGL 合成层；起不来就退回原来的 Tk 透明窗。"""

    def __init__(self, master: tk.Misc, W: int, H: int, user_scale: float = 1.0,
                 user_offset_y: float = 0.0, style: str = "modern", curvature: float = 0.6,
                 flare_salvo: int = 1, twist_x: float = 0.1, twist_y: float = 0.1,
                 user_offset_x: float = 0.0, opacity: float = 1.0):
        self.gpu = False
        self._init_error = None
        try:
            self._impl = GpuOverlayWindow(master, W, H, user_scale=user_scale,
                                          user_offset_y=user_offset_y, style=style,
                                          curvature=curvature, flare_salvo=flare_salvo,
                                          twist_x=twist_x, twist_y=twist_y,
                                          user_offset_x=user_offset_x, opacity=opacity)
            self.gpu = True
        except Exception as e:
            self._init_error = repr(e)
            try:
                import sys
                sys.stderr.write("GL overlay failed, fallback to Tk: %s\n" % self._init_error)
            except Exception:
                pass
            self._impl = TkOverlayWindow(master, W, H, user_scale=user_scale,
                                         user_offset_y=user_offset_y, style=style,
                                         curvature=curvature, flare_salvo=flare_salvo,
                                         twist_x=twist_x, twist_y=twist_y,
                                         user_offset_x=user_offset_x, opacity=opacity)
        self.is_gpu = self.gpu
        dbg = os.environ.get("NRHUD_BACKEND_LOG")
        if dbg:
            try:
                with open(dbg, "a", encoding="utf-8") as f:
                    f.write(("gpu" if self.gpu else ("tk-fallback " + str(self._init_error))) + "\n")
            except Exception:
                pass

    def __getattr__(self, name):
        return getattr(self._impl, name)
