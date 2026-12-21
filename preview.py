# -*- coding: utf-8 -*-
"""开发用：在普通深色窗口里画一帧 HUD，方便截图检查排版。"""
import ctypes
import sys
import time
import tkinter as tk
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
from hud.overlay import HudRenderer
from hud.demo import make_demo

scen = sys.argv[1] if len(sys.argv) > 1 else "scm"
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
W, H = 1600, 900
if len(sys.argv) > 4:
    W, H = int(sys.argv[3]), int(sys.argv[4])
root = tk.Tk()
root.overrideredirect(True)
root.geometry("%dx%d+0+0" % (W, H))
root.attributes("-topmost", True)
canvas = tk.Canvas(root, width=W, height=H, bg="#07130d", highlightthickness=0, bd=0)
canvas.pack()
r = HudRenderer(canvas, W, H)
t0 = time.time()
while time.time() - t0 < secs:
    r.update(make_demo(scen, time.time()), time.time())
    root.update()
    time.sleep(0.05)
root.destroy()
