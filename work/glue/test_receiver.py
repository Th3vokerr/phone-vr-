import socket, struct, sys, time, pathlib
out_path = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Victus\stream-phone\work\glue\recv_test.h264"
dur = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", 5000))
sock.settimeout(0.5)
cur = bytearray()
aus = 0
keys = 0
cfgsps = cfgpps = 0
pkts = 0
start = time.time()
sps_data = pps_data = None
with open(out_path, "wb") as f:
    while time.time() - start < dur:
        try:
            data, _ = sock.recvfrom(4096)
        except socket.timeout:
            continue
        if len(data) < 8 or data[:4] != b"TDS1":
            print("BAD packet", len(data), data[:8])
            continue
        pkts += 1
        seq, flags = struct.unpack(">HBB", data[4:8])[0], data[6]
        payload = data[8:]
        if flags & 4:
            cfgsps += 1; sps_data = payload; continue
        if flags & 8:
            cfgpps += 1; pps_data = payload; continue
        if flags & 2:
            cur_key = True
        cur += payload
        if flags & 1:
            aus += 1
            if flags & 2:
                keys += 1
            f.write(bytes(cur))
            cur = bytearray()
        # key detect hack: check NAL type 5 in payload start
print(f"packets={pkts} AUs(last-flag)={aus} keyflagAUs={keys} SPS={cfgsps} PPS={cfgpps} spslen={len(sps_data) if sps_data else 0}")
print("sps head:", sps_data[:8].hex() if sps_data else None)
