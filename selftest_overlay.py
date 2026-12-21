# -*- coding: utf-8 -*-
"""自测：在真实桌面上短暂显示透明 HUD（演示数据），并测 CPU 占用。"""
import ctypes, sys, time, tkinter as tk
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
from hud.overlay import OverlayWindow
from hud.demo import make_demo

secs = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0
root = tk.Tk()
root.withdraw()
W, H = root.winfo_screenwidth(), root.winfo_screenheight()
ov = OverlayWindow(root, W, H, user_scale=1.0)
ov.show()
t0 = time.perf_counter()
c0 = time.process_time()
n = 0
nxt = t0
while time.perf_counter() - t0 < secs:
    now = time.time()
    ov.update(make_demo("scm", now), now)
    root.update()
    n += 1
    nxt += 0.05
    rest = nxt - time.perf_counter()
    if rest > 0:
        time.sleep(rest)
el = time.perf_counter() - t0
cpu = time.process_time() - c0
ov.hide()
root.destroy()
print("screen=%dx%d frames=%d elapsed=%.2fs cpu=%.2fs (%.1f%% of one core) fps=%.1f" % (W, H, n, el, cpu, 100.0 * cpu / el, n / el))
