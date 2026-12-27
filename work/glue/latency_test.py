#!/usr/bin/env python3
"""Glass-to-glass latency test for the Tidox PC streamer.

PC shows latency_pattern.py (binary counter, 5ms ticks) fullscreen ->
stream_sender.py -> phone (wi-fi) -> adb screencap decode.
Latency(sample) = screencap_time - pattern_time(decoded_value).

Usage:
  python latency_test.py --tag baseline --phone-ip 192.168.1.144 --fps 45
  python latency_test.py --tag c60 --fps 60 --warmup 5 --duration 10
"""
import argparse
import csv
import io
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ADB = r"C:\Users\Victus\stream-phone\work\tools\scrcpy\scrcpy-win64-v5.2\adb.exe"
SENDER = os.path.join(ROOT, "companion-server", "stream_sender.py")
PATTERN = os.path.join(HERE, "latency_pattern.py")


def adb(*a, timeout=30):
    r = subprocess.run([ADB] + list(a), capture_output=True, timeout=timeout)
    return r


def decode_counter(png_bytes, lay):
    from PIL import Image
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    W, H = img.size
    try:
        import numpy as np
        a = np.asarray(img).astype(int)
        magenta = (a[:, :, 0] > 170) & (a[:, :, 1] < 110) & (a[:, :, 2] > 170)
        ys, xs = np.where(magenta)
        if len(xs) < 200:
            return None, "no magenta"
        bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()

        def px(x, y):
            x0 = int(max(0, x - 4)); x1 = int(min(W, x + 5))
            y0 = int(max(0, y - 4)); y1 = int(min(H, y + 5))
            return a[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)

        def sample(cx, cy):
            return px(cx, cy)
    except ImportError:
        small = img.resize((W // 4, H // 4))
        sp = small.load()
        pts = [(x, y) for y in range(small.height) for x in range(small.width)
               if (lambda c: c[0] > 170 and c[1] < 110 and c[2] > 170)(sp[x, y])]
        if len(pts) < 20:
            return None, "no magenta (pil)"
        bx0 = min(p[0] for p in pts) * 4; bx1 = max(p[0] for p in pts) * 4
        by0 = min(p[1] for p in pts) * 4; by1 = max(p[1] for p in pts) * 4

        def sample(cx, cy):
            return img.getpixel((int(cx), int(cy)))

    # map pattern fractions (of PC logical screen) through magenta bbox:
    # bbox outer edge == lay["border"] outer edge
    pW, pH = lay["W"], lay["H"]
    ob = lay["border"]

    def to_phone(cx, cy):
        fx = (cx - ob[0]) / (ob[2] - ob[0])
        fy = (cy - ob[1]) / (ob[3] - ob[1])
        return bx0 + fx * (bx1 - bx0), by0 + fy * (by1 - by0)

    v = 0
    for (cx, cy) in lay["centers"]:
        pxv = sample(*to_phone(cx, cy))
        lum = float(pxv[0]) * 0.299 + float(pxv[1]) * 0.587 + float(pxv[2]) * 0.114
        v = (v << 1) | (1 if lum > 110 else 0)
    return v, (bx0, by0, bx1, by1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--phone-ip", default="192.168.1.144")
    ap.add_argument("--fps", type=int, default=45)
    ap.add_argument("--bitrate", type=int, default=12)
    ap.add_argument("--width", type=int, default=0)
    ap.add_argument("--height", type=int, default=0)
    ap.add_argument("--encoder", default="auto")
    ap.add_argument("--source-args", default="", help="extra stream_sender args, space separated")
    ap.add_argument("--warmup", type=float, default=5.0)
    ap.add_argument("--duration", type=float, default=12.0)
    ap.add_argument("--outdir", default=os.path.join(HERE, "latency_out"))
    ap.add_argument("--no-pattern", action="store_true", help="assume pattern already running")
    args = ap.parse_args()

    outdir = os.path.join(args.outdir, args.tag)
    os.makedirs(outdir, exist_ok=True)
    pat_log = os.path.join(outdir, "pattern.csv")
    pat_layout = os.path.join(outdir, "pattern_layout.json")
    sender_log = open(os.path.join(outdir, "sender.log"), "w")

    adb("shell", "logcat -c")
    pat = None
    if not args.no_pattern:
        pat = subprocess.Popen([sys.executable, "-u", PATTERN, "--log", pat_log,
                                "--layout", pat_layout])
        time.sleep(2.0)
    with open(pat_layout) as f:
        lay = json.load(f)

    sargs = [sys.executable, "-u", SENDER, "--ip", args.phone_ip,
             "--fps", str(args.fps), "--bitrate", str(args.bitrate),
             "--encoder", args.encoder]
    if args.width:
        sargs += ["--width", str(args.width)]
    if args.height:
        sargs += ["--height", str(args.height)]
    if args.source_args:
        sargs += args.source_args.split()
    print("sender:", " ".join(sargs[2:]), flush=True)
    sender = subprocess.Popen(sargs, stdout=sender_log, stderr=sender_log)
    try:
        time.sleep(args.warmup)
        if sender.poll() is not None:
            print("SENDER EXITED EARLY", sender.returncode)
        samples = []
        t_end_loop = time.perf_counter() + args.duration
        i = 0
        while time.perf_counter() < t_end_loop:
            t0 = time.perf_counter()
            r = adb("exec-out", "screencap", "-p", timeout=20)
            t1 = time.perf_counter()
            if r.returncode != 0 or not r.stdout:
                print(f"sample {i}: screencap failed rc={r.returncode}")
                i += 1
                continue
            fn = os.path.join(outdir, f"cap{i:03d}.png")
            with open(fn, "wb") as f:
                f.write(r.stdout)
            try:
                v, info = decode_counter(r.stdout, lay)
            except Exception as e:
                v, info = None, f"decode err {e}"
            samples.append(dict(i=i, t0_ms=t0 * 1000, t1_ms=t1 * 1000,
                                dur_ms=(t1 - t0) * 1000, value=v, info=str(info)))
            print(f"sample {i}: value={v} capdur={1000*(t1-t0):.0f}ms", flush=True)
            i += 1
    finally:
        sender.terminate()
        try:
            sender.wait(timeout=5)
        except subprocess.TimeoutExpired:
            sender.kill()
        if pat:
            pat.kill()
        sender_log.close()

    log = adb("logcat", "-d", "-s", "TidoxMod:V", timeout=30).stdout.decode(errors="ignore")
    with open(os.path.join(outdir, "logcat.txt"), "w") as f:
        f.write(log)
    stream_lines = [l for l in log.splitlines() if "stream fps" in l or "stream configure" in l or "stream decoder" in l]
    for l in stream_lines[-25:]:
        print("  phone:", l.strip()[:170])

    # pattern value -> perf_ms
    vmap = {}
    if not args.no_pattern or os.path.exists(pat_log):
        with open(pat_log) as f:
            for row in csv.DictReader(f):
                vmap[int(row["value"])] = float(row["perf_ms"])

    lat_mid, lat_lo, lat_hi, caps = [], [], [], []
    uniq = []
    for s in samples:
        if s["value"] is None or s["value"] not in vmap:
            continue
        if s["dur_ms"] > 1000:   # first-sample artifact (screencap hiccup)
            continue
        tpat = vmap[s["value"]]
        # screencap freeze happens early in the exec-out call (surface copy
        # precedes PNG encode/transfer); t0+100ms is the central estimate,
        # [t0, t1] are the hard bounds.
        lat_mid.append(s["t0_ms"] + 100 - tpat)
        lat_lo.append(s["t1_ms"] - tpat)
        lat_hi.append(s["t0_ms"] - tpat)
        caps.append(s["dur_ms"])
        uniq.append(s["value"])

    def stats(name, xs):
        if not xs:
            print(f"{name}: no valid samples"); return None
        xs = sorted(xs)
        def q(p):
            return xs[min(len(xs) - 1, int(p * len(xs)))]
        r = dict(n=len(xs), median=statistics.median(xs), p10=q(0.1), p90=q(0.9),
                 min=xs[0], max=xs[-1], stdev=statistics.pstdev(xs) if len(xs) > 1 else 0.0)
        print(f"{name}: n={r['n']} median={r['median']:.1f}ms p10={r['p10']:.1f} p90={r['p90']:.1f} "
              f"min={r['min']:.1f} max={r['max']:.1f} stdev={r['stdev']:.1f}")
        return r

    print(f"=== {args.tag} fps={args.fps} {args.width or 'native'}x{args.height or ''} br={args.bitrate} enc={args.encoder} src='{args.source_args}' ===")
    r_mid = stats("latency(midpoint)", lat_mid)
    stats("latency(latest bound, t_capture_end)", lat_lo)
    stats("latency(earliest bound, t_capture_start)", lat_hi)
    stats("screencap duration", caps)
    if uniq:
        span = (max(uniq) - min(uniq)) * 5 / 1000.0
        print(f"unique pattern values decoded: {len(set(uniq))}/{len(uniq)} span={span:.1f}s")
    result = dict(tag=args.tag, args=vars(args), latency=r_mid,
                  samples=[{k: s[k] for k in ("i", "value", "dur_ms")} for s in samples],
                  phone_stream=stream_lines[-40:])
    with open(os.path.join(outdir, "result.json"), "w") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    main()
