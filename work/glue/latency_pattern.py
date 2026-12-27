#!/usr/bin/env python3
"""Fullscreen test pattern for glass-to-glass latency measurement.

Draws a 24-bit binary counter (value = elapsed_ms // TICK_MS) as large
black/white blocks, plus a magenta frame border for auto-location in phone
screencaps. Logs every drawn value with perf_counter + wall time to CSV.
"""
import argparse
import ctypes
import json
import time
import tkinter as tk

TICK_MS = 5
BITS = 24


def screen_size():
    u = ctypes.windll.user32
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


def layout(W, H):
    # Phone player center-crops/zooms the video, so keep the whole pattern
    # inside the central visible region (x 32%..68% of the frame).
    border = (0.32 * W, 0.08 * H, 0.68 * W, 0.92 * H)
    cols, rows = 12, 2
    bw = 0.30 * W / ((cols - 1) * 1.45 + 1)
    bh = 0.16 * H
    pitch = bw * 1.45
    total_w = (cols - 1) * pitch + bw          # must stay inside the border (0.36*W)
    x0 = (W - total_w) / 2 + bw / 2
    centers = []
    for r in range(rows):
        cy = H * (0.36 if r == 0 else 0.64)
        for c in range(cols):
            centers.append((x0 + c * pitch, cy))
    return {"W": W, "H": H, "border": border, "bw": bw, "bh": bh, "centers": centers}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default="pattern.csv")
    ap.add_argument("--layout", default="pattern_layout.json")
    args = ap.parse_args()

    W, H = screen_size()
    lay = layout(W, H)
    with open(args.layout, "w") as f:
        json.dump(lay, f)

    root = tk.Tk()
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)
    root.configure(bg="black")
    cv = tk.Canvas(root, width=W, height=H, bg="black", highlightthickness=0)
    cv.pack()
    root.update()

    bx0, by0, bx1, by1 = lay["border"]
    t = max(6, int(0.008 * W))  # magenta frame thickness
    for (x0, y0, x1, y1) in [
        (bx0, by0, bx1, by0 + t), (bx0, by1 - t, bx1, by1),
        (bx0, by0, bx0 + t, by1), (bx1 - t, by0, bx1, by1),
    ]:
        cv.create_rectangle(x0, y0, x1, y1, fill="#ff00ff", outline="")

    rects = []
    for (cx, cy) in lay["centers"]:
        rects.append(cv.create_rectangle(
            cx - lay["bw"] / 2, cy - lay["bh"] / 2,
            cx + lay["bw"] / 2, cy + lay["bh"] / 2, fill="black", outline="#333333"))

    lf = open(args.log, "w", buffering=1)
    lf.write("value,perf_ms,wall_s\n")
    t0 = time.perf_counter()
    last = -1
    while True:
        now = time.perf_counter()
        v = int((now - t0) * 1000) // TICK_MS
        if v != last:
            last = v
            for i, rid in enumerate(rects):
                bit = (v >> (BITS - 1 - i)) & 1
                cv.itemconfig(rid, fill="white" if bit else "#1a1a1a")
            root.update()
            lf.write(f"{v},{now*1000:.3f},{time.time():.6f}\n")
        else:
            root.update()
            time.sleep(0.001)


if __name__ == "__main__":
    main()
