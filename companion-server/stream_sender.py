#!/usr/bin/env python3
"""
Tidox PC screen streamer (sender side).

Captures the PC screen with ffmpeg (gdigrab), encodes H.264 with
lowest-latency settings (NVENC p1/ll on NVIDIA, else libx264
ultrafast/zerolatency), and sends raw Annex-B access units over UDP
to the modded Tidox app on the phone.

Phone side: in Tidox, open URL dialog and enter
    http://127.0.0.1:5000/stream?w=1920&h=1080&fps=60
then run this script with the phone's LAN IP:

    python stream_sender.py --ip 192.168.1.50

Protocol (must match tidoxmod.StreamReceiver):
    header 8 bytes: magic "TDS1" | seq uint16 BE | flags uint8 | reserved
    flags: 1=last fragment, 2=keyframe AU, 4=SPS config, 8=PPS config
    payload: Annex-B H.264 bytes
"""

import argparse
import socket
import struct
import subprocess
import sys
import threading
import time

MAGIC = b"TDS1"
MAX_PAYLOAD = 1200  # keep under typical 1500 MTU incl. headers


def desktop_size():
    try:
        import ctypes
        u = ctypes.windll.user32
        return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    except Exception:
        return None


def build_cmd(args):
    if args.source == "desktop" and desktop_size() == (args.width, args.height):
        # display already at target size: skip scale/pad (big CPU saving)
        vf = f"setsar=1,fps={args.fps},format=yuv420p"
    else:
        vf = (
            f"scale={args.width}:{args.height}:force_original_aspect_ratio=decrease:"
            f"flags=fast_bilinear,pad={args.width}:{args.height}:-1:-1,"
            f"setsar=1,fps={args.fps},format=yuv420p"
        )
    if args.source == "test":
        src = ["-f", "lavfi", "-i",
               f"testsrc=size={args.width}x{args.height}:rate={args.fps}"]
    else:
        # always capture at display rate (60) and CFR-convert with the fps
        # filter: a capture timer at the output rate beats against the
        # 60Hz display refresh and judders
        src = ["-f", "gdigrab", "-framerate", "60", "-i", "desktop"]

    enc = args.encoder
    br = f"{args.bitrate}M"
    if enc in ("auto", "nvenc"):
        enc_args = [
            "-c:v", "h264_nvenc",
            "-preset", "p1",
            "-tune", "ll",
            "-profile:v", "high",
            "-b:v", br, "-maxrate", br, "-bufsize", "2M",
            "-rc", "cbr",
            "-spatial-aq", "0", "-temporal-aq", "0",
        ]
    else:
        enc_args = [
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "zerolatency",
            "-profile:v", "high",
            "-b:v", br, "-maxrate", br, "-bufsize", "1M",
        ]

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats_period", "5",
           "-fflags", "nobuffer", "-probesize", "32", "-analyzeduration", "0"]
    cmd += src
    cmd += ["-vf", vf]
    cmd += enc_args
    # 0.5s GOP: a lost packet kills its AU; picture recovers at the next
    # intact keyframe, so shorter GOP bounds freeze duration on lossy Wi-Fi
    gop = max(1, args.fps // 2)
    cmd += [
        "-g", str(gop),
        "-keyint_min", str(gop),
        "-sc_threshold", "0",
        "-fps_mode", "passthrough",
        "-flush_packets", "1",
        "-f", "h264",
        "-",
    ]
    return cmd


class UdpSender:
    def __init__(self, ip, port):
        self.addr = (ip, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4 * 1024 * 1024)
        except OSError:
            pass
        self.seq = 0
        self.packets = 0
        self.bytes_sent = 0

    def send_packet(self, flags, payload):
        hdr = struct.pack(">4sHBB", MAGIC, self.seq, flags, 0)
        self.seq = (self.seq + 1) & 0xFFFF
        self.sock.sendto(hdr + payload, self.addr)
        self.packets += 1
        self.bytes_sent += len(payload)

    def send_config(self, sps, pps):
        if sps:
            self.send_packet(4, sps)
        if pps:
            self.send_packet(8, pps)

    def send_au(self, au_bytes, is_key):
        if not au_bytes:
            return
        off = 0
        flags_base = 2 if is_key else 0
        while off < len(au_bytes):
            chunk = au_bytes[off:off + MAX_PAYLOAD]
            off += len(chunk)
            flags = flags_base | (1 if off >= len(au_bytes) else 0)
            self.send_packet(flags, chunk)


def find_start_codes(data):
    """Yield (pos_of_start_code, sc_len) for Annex-B start codes."""
    i = 0
    n = len(data)
    res = []
    while i < n - 2:
        if data[i] == 0 and data[i + 1] == 0:
            if i + 2 < n and data[i + 2] == 1:
                res.append((i, 3))
                i += 3
                continue
            if i + 3 < n and data[i + 2] == 0 and data[i + 3] == 1:
                res.append((i, 4))
                i += 4
                continue
        i += 1
    return res


def main():
    ap = argparse.ArgumentParser(description="Tidox PC screen streamer")
    ap.add_argument("--ip", required=True, help="phone LAN IP, e.g. 192.168.1.50")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--width", type=int, default=None,
                    help="default: native desktop size (no upscale), else 1920")
    ap.add_argument("--height", type=int, default=None)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--bitrate", type=int, default=12, help="video bitrate Mbps")
    ap.add_argument("--encoder", choices=["auto", "nvenc", "x264"], default="auto")
    ap.add_argument("--source", choices=["desktop", "test"], default="desktop")
    ap.add_argument("--seconds", type=int, default=0, help="0 = run until Ctrl+C")
    args = ap.parse_args()

    if args.width is None or args.height is None:
        ds = desktop_size() if args.source == "desktop" else None
        args.width = args.width or (ds[0] if ds else 1920)
        args.height = args.height or (ds[1] if ds else 1080)

    cmd = build_cmd(args)
    print("ffmpeg:", " ".join(cmd), flush=True)
    print(f"sending {args.width}x{args.height}@{args.fps} to {args.ip}:{args.port} (Ctrl+C to stop)", flush=True)
    print(f"enter on phone: http://127.0.0.1:{args.port}/stream?w={args.width}&h={args.height}&fps={args.fps}", flush=True)

    sender = UdpSender(args.ip, args.port)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    stop = threading.Event()
    start = time.time()

    def stats_loop():
        last = start
        last_bytes = 0
        while not stop.is_set():
            time.sleep(2)
            now = time.time()
            dt = now - last
            if dt <= 0:
                continue
            sent = sender.bytes_sent - last_bytes
            last_bytes = sender.bytes_sent
            last = now
            print(f"  {sender.packets} packets, ~{sent*8/dt/1e6:.1f} Mbit/s sent, seq={sender.seq}", flush=True)

    threading.Thread(target=stats_loop, daemon=True).start()

    buf = bytearray()
    au_nals = []       # list of (type, annexb_bytes) for current AU
    au_has_slice = False
    frames = 0

    def flush_au():
        nonlocal frames
        if not au_nals:
            return
        sps = pps = None
        is_key = False
        for ntype, annexb in au_nals:
            if ntype == 7:
                sps = annexb
            elif ntype == 8:
                pps = annexb
            elif ntype == 5:
                is_key = True
        if is_key and sps and pps:
            sender.send_config(sps, pps)
        # keep SPS/PPS inline too: harmless for MediaCodec (csd already set)
        # and makes the reassembled stream independently decodable
        au = b"".join(a for _, a in au_nals)
        sender.send_au(au, is_key)
        frames += 1
        au_nals.clear()

    try:
        while True:
            if args.seconds and time.time() - start > args.seconds:
                break
            chunk = proc.stdout.read1(65536)
            if not chunk:
                break
            buf += chunk
            while True:
                scs = find_start_codes(bytes(buf))
                if len(scs) < 2:
                    break
                # need start of NEXT nal to know where current ends;
                # process first complete NAL
                (p0, l0), (p1, _l1) = scs[0], scs[1]
                nal = bytes(buf[p0 + l0:p1])
                del buf[:p1]
                if not nal:
                    continue
                ntype = nal[0] & 0x1F
                annexb = b"\x00\x00\x00\x01" + nal
                if ntype in (1, 5):
                    if au_has_slice:
                        flush_au()
                        au_has_slice_local = False
                    else:
                        au_has_slice_local = au_has_slice
                    au_nals.append((ntype, annexb))
                    au_has_slice = True
                elif ntype in (7, 8, 9):
                    if ntype == 9 and au_has_slice:  # AUD: new AU boundary
                        flush_au()
                        au_has_slice = False
                    elif ntype != 9:
                        # SPS/PPS belong to upcoming AU; replace stale copy of same type
                        au_nals[:] = [(t, a) for (t, a) in au_nals if t != ntype]
                        au_nals.append((ntype, annexb))
                else:
                    au_nals.append((ntype, annexb))
                    if ntype in (1, 5):
                        au_has_slice = True
        flush_au()
    except KeyboardInterrupt:
        print("\nstopped by user")
    finally:
        stop.set()
        try:
            proc.terminate()
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        err = proc.stderr.read().decode(errors="ignore") if proc.stderr else ""
        if err.strip():
            print("ffmpeg stderr:\n", err[-2000:])
        print(f"done: {frames} frames, {sender.packets} packets, {sender.bytes_sent} bytes", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
