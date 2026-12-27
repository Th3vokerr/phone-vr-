"""Faithful local replica of tidoxmod.StreamReceiver packet logic.
Usage: test_receiver2.py <out.h264> <duration_s> [loss_rate]
Mirrors Java: TDS1 header, seq-gap drop-until-last, SPS/PPS config,
AU queue (writes queued AUs to file instead of MediaCodec).
"""
import socket, struct, sys, time, random
from collections import deque

out_path = sys.argv[1]
dur = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
loss = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
rng = random.Random(42)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", 5000))
sock.settimeout(0.5)

cur = bytearray(); cur_key = False
seq_init = False; expect = 0; dropping = False
queue = deque(maxlen=32)
stats = dict(pkts=0, lost_sim=0, gaps=0, dropped_au=0, queued=0, keys=0,
             corrupt=0, max_au=0, sps=0, pps=0, qdrop=0)
sps_data = pps_data = None
start = time.time()
au_times = []

with open(out_path, "wb") as f:
    while time.time() - start < dur:
        try:
            data, _ = sock.recvfrom(4096)
        except socket.timeout:
            continue
        if loss and rng.random() < loss:
            stats['lost_sim'] += 1
            continue
        stats['pkts'] += 1
        if len(data) < 8 or data[:4] != b"TDS1":
            continue
        seq = struct.unpack(">H", data[4:6])[0]
        flags = data[6]
        if flags & 4:
            sps_data = data[8:]; stats['sps'] += 1; continue
        if flags & 8:
            pps_data = data[8:]; stats['pps'] += 1; continue
        if not seq_init:
            seq_init = True; expect = seq
        if seq != expect:
            cur = bytearray(); cur_key = False; dropping = True; stats['gaps'] += 1
            expect = seq
        expect = (seq + 1) & 0xFFFF
        if dropping:
            if flags & 1:
                dropping = False; stats['dropped_au'] += 1
            continue
        if flags & 2: cur_key = True
        cur += data[8:]
        if flags & 1:
            au_times.append(time.monotonic())
            au = bytes(cur); cur = bytearray()
            if len(queue) >= 4:
                keep = None
                while queue:
                    qd, qk = queue.popleft()
                    if qk: keep = (qd, qk)
                if keep: queue.append(keep)
                if not cur_key:
                    stats['qdrop'] += 1; cur_key = False; continue
            queue.append((au, cur_key)); cur_key = False
            # drain "decoder" instantly to file
            while queue:
                qd, qk = queue.popleft()
                stats['queued'] += 1
                if qk: stats['keys'] += 1
                stats['max_au'] = max(stats['max_au'], len(qd))
                if not (qd[:4] == b"\x00\x00\x00\x01"):
                    stats['corrupt'] += 1
                else:
                    f.write(qd)
print(dict(stats))
print("sps:", sps_data[:8].hex() if sps_data else None, "pps:", pps_data[:8].hex() if pps_data else None)
if len(au_times) > 2:
    iv = [round((b - a) * 1000, 1) for a, b in zip(au_times, au_times[1:])]
    iv_sorted = sorted(iv)
    mean = sum(iv) / len(iv)
    print(f"AU intervals ms: n={len(iv)} mean={mean:.1f} p50={iv_sorted[len(iv)//2]} "
          f"p90={iv_sorted[int(len(iv)*0.9)]} max={iv_sorted[-1]} zeros={sum(1 for x in iv if x < 1)}")
