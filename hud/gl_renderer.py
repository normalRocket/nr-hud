# -*- coding: utf-8 -*-
"""GPU 合成层后端：Pillow 栅格化 HUD 场景，OpenGL/GLFW 透明窗做合成与变换。

和 Tk Canvas 的接口对齐（create_line/create_polygon/create_text/itemconfigure/
coords/move/find_all/delete），所以原来两套 HudRenderer 的场景代码不用改。
每帧的平移、滚转由顶点着色器里的矩阵完成，不重画内容；只有 20Hz 内容变化
（或改配置）时才重新栅格化一次，并上传纹理。
"""
from __future__ import annotations

import ctypes
import math
import os
import struct
from collections import OrderedDict

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# 字体与文字位图
# ---------------------------------------------------------------------------

_FONT_FILES = {
    "yahei": (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"),
    "consolas": (r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\consolab.ttf"),
}


def _resolve_fonts():
    out = {}
    for key, (normal, bold) in _FONT_FILES.items():
        n = normal if os.path.exists(normal) else bold
        b = bold if os.path.exists(bold) else normal
        out[(key, False)] = n
        out[(key, True)] = b
    return out


_FONT_PATHS = _resolve_fonts()


def _dpi():
    try:
        return int(ctypes.windll.user32.GetDpiForSystem())
    except Exception:
        return 96


def _font_spec(tkfont_obj):
    """从 Tk font 对象拿到 (字体文件, 像素大小)。宽度和 Tk 自带的测量一致。"""
    fam0 = getattr(tkfont_obj, "_nr_family", None)
    px0 = getattr(tkfont_obj, "_nr_px", None)
    if px0 is not None:
        key = "consolas" if "consol" in str(fam0).lower() else "yahei"
        return _FONT_PATHS[(key, bool(getattr(tkfont_obj, "_nr_bold", True)))], max(4, int(px0))
    try:
        act = tkfont_obj.actual()
        fam = str(act.get("family", "Microsoft YaHei UI")).lower()
        bold = str(act.get("weight", "bold")).lower() == "bold"
        size = int(act.get("size", 20))
        if size < 0:
            px = -size
        else:
            px = int(round(size * _dpi() / 72.0))
    except Exception:
        fam, bold, px = "yahei", True, 20
    key = "consolas" if "consol" in fam else "yahei"
    normal, boldf = _FONT_FILES[key]
    path = boldf if bold else normal
    if not os.path.exists(path):
        path = boldf if os.path.exists(boldf) else normal
    return path, max(4, int(px))


_pil_fonts = {}


def _pil_font(path, px):
    key = (path, px)
    f = _pil_fonts.get(key)
    if f is None:
        try:
            f = ImageFont.truetype(path, px)
        except Exception:
            f = ImageFont.load_default()
        _pil_fonts[key] = f
    return f


_ANCHOR_MAP = {
    "center": "mm", "e": "rm", "w": "lm", "s": "md", "n": "ma",
    "ne": "ra", "nw": "la", "se": "rd", "sw": "ld",
}


def _parse_color(s):
    if s is None:
        return None
    if s in _color_cache:
        return _color_cache[s]
    val = _parse_color_uncached(s)
    try:
        _color_cache[s] = val
    except TypeError:
        pass
    return val


_color_cache = {}


def _parse_color_uncached(s):
    if isinstance(s, str) and len(s) == 7 and s[0] == "#":
        try:
            return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16), 255)
        except ValueError:
            pass
    if isinstance(s, str) and s:
        try:
            from PIL import ImageColor
            r, g, b = ImageColor.getrgb(s)[:3]
            return (r, g, b, 255)
        except Exception:
            pass
    return None


class _TextBitmaps:
    """按 (文本, 字体, 颜色, 角度) 缓存文字位图；动态数字用 LRU 限制数量。"""

    def __init__(self, limit=700):
        self.limit = limit
        self.cache = OrderedDict()
        self.hit = 0
        self.miss = 0

    def clear(self):
        self.cache.clear()

    def get(self, text, path, px, color, anchor, angle):
        try:
            aq = round(float(angle) * 4.0) / 4.0
        except (TypeError, ValueError):
            aq = 0.0
        if abs(aq) < 0.01:
            aq = 0.0
        aq = round(aq % 360.0, 2)
        key = (text, path, px, color, anchor, aq)
        got = self.cache.get(key)
        if got is not None:
            self.hit += 1
            self.cache.move_to_end(key)
            return got
        self.miss += 1
        made = self._make(text, path, px, color, anchor, aq)
        self.cache[key] = made
        if len(self.cache) > self.limit:
            self.cache.popitem(last=False)
        return made

    def _make(self, text, path, px, color, anchor, angle):
        col = _parse_color(color)
        if col is None or not text:
            return None
        f = _pil_font(path, px)
        pa = _ANCHOR_MAP.get(anchor, "mm")
        try:
            l, t, r, b = f.getbbox(text, anchor=pa)
        except Exception:
            l, t, r, b = f.getbbox(text)
        if r - l <= 0 or b - t <= 0:
            return None
        pad = 2
        w = int(r - l) + pad * 2
        h = int(b - t) + pad * 2
        ax = int(-l + pad)
        ay = int(-t + pad)
        tmp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((ax, ay), text, font=f, fill=col, anchor=pa)
        if abs(angle) < 0.01:
            return (tmp, ax, ay)
        # 绕锚点旋转：把锚点放到正方形中心，旋转后中心仍是锚点
        rad = max(math.hypot(ax, ay), math.hypot(w - ax, ay),
                  math.hypot(ax, h - ay), math.hypot(w - ax, h - ay))
        S = int(math.ceil(rad)) * 2 + 3
        c = S // 2
        sq = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        sq.paste(tmp, (int(round(c - ax)), int(round(c - ay))))
        rotated = sq.rotate(angle, resample=Image.BICUBIC, center=(c, c))
        return (rotated, c, c)


# ---------------------------------------------------------------------------
# Canvas 兼容层
# ---------------------------------------------------------------------------

class PillowCanvas:
    """只实现 overlay.py 用到的那一小撮 Tk Canvas 接口。"""

    def __init__(self):
        self.items = {}
        self._next = 1
        self.dirty = True
        self._texts = _TextBitmaps()
        self._tl = None  # 由 OverlayWindow 填 (left, top, w, h)

    # ---- Tk Canvas 接口 ----
    def delete(self, tag):
        if tag == "all":
            if self.items:
                self.items.clear()
                self.dirty = True

    def find_all(self):
        return list(self.items.keys())

    def type(self, item):
        it = self.items.get(item)
        return it["kind"] if it else ""

    def coords(self, item, *args):
        it = self.items.get(item)
        if it is None:
            return []
        if args:
            new = [float(v) for v in args]
            if new != it["coords"]:
                it["coords"] = new
                self.dirty = True
        return list(it["coords"])

    def itemconfigure(self, item, **kw):
        if item == "all":
            it_list = list(self.items.values())
        else:
            it = self.items.get(item)
            it_list = [it] if it else []
        for it in it_list:
            opt = it["opts"]
            changed = False
            for k, v in kw.items():
                if k == "width" and v is not None:
                    try:
                        v = max(1, int(round(float(v))))
                    except (TypeError, ValueError):
                        pass
                if opt.get(k) != v:
                    opt[k] = v
                    changed = True
            if changed:
                self.dirty = True

    def itemcget(self, item, key):
        it = self.items.get(item)
        if it is None:
            return ""
        if key in it["opts"]:
            return it["opts"][key]
        if key in ("text", "fill", "angle", "state", "anchor"):
            return ""
        return ""

    def move(self, tag, dx, dy):
        items = self.items.values() if tag == "all" else ([self.items[tag]] if tag in self.items else [])
        for it in items:
            c = it["coords"]
            for i in range(0, len(c) - 1, 2):
                c[i] += dx
                c[i + 1] += dy
            self.dirty = True

    def create_text(self, x, y, **kw):
        i = self._next
        self._next += 1
        self.items[i] = {
            "kind": "text",
            "coords": [float(x), float(y)],
            "opts": {
                "text": kw.get("text", ""),
                "fill": kw.get("fill", "#ffffff"),
                "font": kw.get("font"),
                "anchor": kw.get("anchor", "center"),
                "angle": kw.get("angle", 0),
                "state": kw.get("state", "normal"),
            },
        }
        self.dirty = True
        return i

    def create_line(self, *args, **kw):
        i = self._next
        self._next += 1
        self.items[i] = {
            "kind": "line",
            "coords": [float(v) for v in args],
            "opts": {
                "fill": kw.get("fill", "#ffffff"),
                "width": int(round(float(kw.get("width", 1)))),
                "capstyle": kw.get("capstyle", "butt"),
                "joinstyle": kw.get("joinstyle", "round"),
                "state": kw.get("state", "normal"),
            },
        }
        self.dirty = True
        return i

    def create_polygon(self, *args, **kw):
        i = self._next
        self._next += 1
        self.items[i] = {
            "kind": "polygon",
            "coords": [float(v) for v in args],
            "opts": {
                "fill": kw.get("fill", ""),
                "outline": kw.get("outline", ""),
                "width": max(1, int(round(float(kw.get("width", 1))))),
                "state": kw.get("state", "normal"),
            },
        }
        self.dirty = True
        return i

    # ---- 栅格化 ----
    def render(self, left, top, w, h):
        img = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for it in self.items.values():
            opt = it["opts"]
            if opt.get("state", "normal") == "hidden":
                continue
            c = it["coords"]
            kind = it["kind"]
            if kind == "line":
                if len(c) < 4:
                    continue
                col = _parse_color(opt.get("fill"))
                if col is None:
                    continue
                pts = [(c[j] - left, c[j + 1] - top) for j in range(0, len(c) - 1, 2)]
                wd = int(opt.get("width", 1))
                try:
                    d.line(pts, fill=col, width=wd, joint="curve" if wd > 1 else None)
                except TypeError:
                    d.line(pts, fill=col, width=wd)
            elif kind == "polygon":
                if len(c) < 4:
                    continue
                pts = [(c[j] - left, c[j + 1] - top) for j in range(0, len(c) - 1, 2)]
                fill = _parse_color(opt.get("fill"))
                outline = _parse_color(opt.get("outline"))
                if fill is not None and len(pts) >= 3:
                    d.polygon(pts, fill=fill)
                if outline is not None and len(pts) >= 2:
                    wd = int(opt.get("width", 1))
                    try:
                        d.line(pts + [pts[0]], fill=outline, width=wd, joint="curve" if wd > 1 else None)
                    except TypeError:
                        d.line(pts + [pts[0]], fill=outline, width=wd)
            elif kind == "text":
                if len(c) < 2:
                    continue
                text = str(opt.get("text", ""))
                if not text:
                    continue
                font = opt.get("font")
                if font is None:
                    continue
                path, px = _font_spec(font)
                bmp = self._texts.get(text, path, px, opt.get("fill"), opt.get("anchor", "center"),
                                      opt.get("angle", 0))
                if bmp is None:
                    continue
                bimg, ax, ay = bmp
                px0 = int(round(c[0] - left - ax))
                py0 = int(round(c[1] - top - ay))
                img.paste(bimg, (px0, py0), bimg)
        self.dirty = False
        return img


# ---------------------------------------------------------------------------
# GLFW + OpenGL 透明窗
# ---------------------------------------------------------------------------

_VS = """
#version 330 core
in vec2 in_pos;
uniform vec2 u_screen;
uniform vec2 u_left_top;
uniform vec2 u_size;
uniform vec2 u_center;
uniform vec2 u_head;
uniform vec2 u_rot;
out vec2 v_uv;
void main() {
    vec2 base = u_left_top + in_pos * u_size + u_head;
    vec2 d = base - u_center;
    vec2 q = vec2(u_center.x + d.x * u_rot.x - d.y * u_rot.y,
                  u_center.y + d.x * u_rot.y + d.y * u_rot.x);
    gl_Position = vec4(q.x / u_screen.x * 2.0 - 1.0,
                       1.0 - q.y / u_screen.y * 2.0, 0.0, 1.0);
    v_uv = in_pos;
}
"""

_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_tex;
uniform float u_opacity;
out vec4 f_color;
void main() {
    // 纹理第 0 行就是 Pillow 图像最上面一行，v_uv.y=0 是屏幕上方，不用再翻
    vec4 c = texture(u_tex, v_uv);
    f_color = vec4(c.rgb * c.a * u_opacity, c.a * u_opacity);
}
"""


class GLPresenter:
    """一个覆盖全屏的透明 GLFW 窗口 + 一张 HUD 纹理 + 矩阵合成。"""

    def __init__(self, W, H):
        import glfw
        import moderngl
        self.glfw = glfw
        self.moderngl = moderngl
        self.W = int(W)
        self.H = int(H)
        self.tex = None
        self._tex_size = None
        if not glfw.init():
            raise RuntimeError("glfw.init failed")
        try:
            self._init_window()
        except Exception:
            try:
                glfw.terminate()
            except Exception:
                pass
            raise

    def _init_window(self):
        glfw = self.glfw
        glfw.default_window_hints()
        glfw.window_hint(glfw.TRANSPARENT_FRAMEBUFFER, True)
        glfw.window_hint(glfw.DECORATED, False)
        glfw.window_hint(glfw.FLOATING, True)
        glfw.window_hint(glfw.RESIZABLE, False)
        glfw.window_hint(glfw.VISIBLE, False)
        glfw.window_hint(glfw.FOCUS_ON_SHOW, False)
        try:
            glfw.window_hint(glfw.ALPHA_BITS, 8)
        except Exception:
            pass
        win = glfw.create_window(self.W, self.H, "NR HUD", None, None)
        if not win:
            raise RuntimeError("glfw.create_window failed")
        self.win = win
        glfw.make_context_current(win)
        self.hwnd = glfw.get_win32_window(win)
        self.ctx = self.moderngl.create_context()
        self.prog = self.ctx.program(vertex_shader=_VS, fragment_shader=_FS)
        # 两个三角形、不用索引缓冲（这台 Intel 驱动上带 ibo 的 VAO 画不出来）
        vbo = self.ctx.buffer(data=struct.pack(
            "12f", 0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0))
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, "2f", "in_pos")])
        self.ctx.enable(self.moderngl.BLEND)
        self.ctx.blend_func = (self.moderngl.ONE, self.moderngl.ONE_MINUS_SRC_ALPHA)
        self._window_style()
        self.visible = False

    def _window_style(self):
        u = ctypes.windll.user32
        try:
            GWL_EXSTYLE = -20
            ex = u.GetWindowLongW(ctypes.c_void_p(self.hwnd), GWL_EXSTYLE)
            # 去掉任务栏按钮，加穿透/不抢焦点/工具窗
            # WS_EX_LAYERED | WS_EX_TRANSPARENT 才让鼠标在跨进程时真正穿过去
            ex = (ex & ~0x00040000) | 0x00080000 | 0x08000000 | 0x00000020 | 0x00000080
            u.SetWindowLongW(ctypes.c_void_p(self.hwnd), GWL_EXSTYLE, ex)
            # 加过 WS_EX_LAYERED 后必须给分层属性，否则 GL 画面不显示；
            # 255 整窗不透明度不额外压暗，逐像素 alpha 仍由 GL 帧缓冲决定
            u.SetLayeredWindowAttributes(ctypes.c_void_p(self.hwnd), 0, 255, 0x2)
            self._user32 = u
        except Exception:
            pass

    def get_size(self):
        return tuple(self.glfw.get_window_size(self.win))

    def set_image(self, img):
        data = img.tobytes()
        size = (img.width, img.height)
        if self.tex is None or self._tex_size != size:
            if self.tex is not None:
                self.tex.release()
            self.tex = self.ctx.texture(size, 4, data)
            self.tex.filter = (self.moderngl.LINEAR, self.moderngl.LINEAR)
            self.tex.repeat_x = False
            self.tex.repeat_y = False
            self._tex_size = size
        else:
            self.tex.write(data)

    def draw(self, left, top, w, h, head_dx, head_dy, roll_deg, opacity):
        if self.tex is None or not self.visible:
            return
        th = math.radians(roll_deg)
        p = self.prog
        p["u_screen"].value = (float(self.W), float(self.H))
        p["u_left_top"].value = (float(left), float(top))
        p["u_size"].value = (float(w), float(h))
        p["u_center"].value = (self.W * 0.5, self.H * 0.5)
        p["u_head"].value = (float(head_dx), float(head_dy))
        p["u_rot"].value = (math.cos(th), math.sin(th))
        p["u_opacity"].value = float(opacity)
        p["u_tex"].value = 0
        self.tex.use(0)
        self.ctx.viewport = (0, 0, self.W, self.H)
        self.ctx.clear(0.0, 0.0, 0.0, 0.0)
        self.vao.render(self.moderngl.TRIANGLES, vertices=6)
        self.glfw.swap_buffers(self.win)

    def show(self):
        if self.visible:
            return
        self.visible = True
        try:
            self.glfw.show_window(self.win)
        except Exception:
            pass
        try:
            # 置顶 + 全屏 + 不抢焦点：SWP_NOACTIVATE | SWP_SHOWWINDOW（不要 NOZORDER）
            self._user32.SetWindowPos(ctypes.c_void_p(self.hwnd), ctypes.c_void_p(0xFFFFFFFF),
                                      0, 0, self.W, self.H, 0x0010 | 0x0040)
        except Exception:
            pass

    def hide(self):
        if not self.visible:
            return
        self.visible = False
        try:
            self.glfw.hide_window(self.win)
        except Exception:
            pass

    def poll(self):
        try:
            self.glfw.poll_events()
        except Exception:
            pass

    def close(self):
        try:
            self.glfw.destroy_window(self.win)
        except Exception:
            pass
        try:
            self.glfw.terminate()
        except Exception:
            pass
