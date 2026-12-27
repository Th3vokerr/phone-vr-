# Companion YouTube resolver (optional mode)

The modded Tidox APK works **without** this server (on-device resolver).
This server is the more reliable mode: extraction runs on your PC at your
home IP with yt-dlp (kept up to date with `pip install -U yt-dlp`), instead of
on the phone.

## Run

```bat
pip install yt-dlp
python yt_resolver.py --port 8765
```

Optional cookies (for age-gated / bot-checked requests on your home IP):

```bat
python yt_resolver.py --cookies cookies.txt
```

## Configure the phone

1. Phone and PC on the same Wi-Fi/LAN.
2. Find the PC LAN IP (`ipconfig` on Windows, e.g. `192.168.1.50`).
3. In Tidox: **Settings → YouTube resolver URL (optional)** →
   `http://192.168.1.50:8765`
4. Paste/share a YouTube link into Tidox (Streams tab → Open URL, or Share →
   Tidox). Flat videos open as a cinema screen; use the projection toggle
   in-player if a video is actually 360/VR180 (server hints it automatically).

# PC screen streaming to Tidox (low-latency, video only v1)

Streams your PC screen into the modded Tidox VR cinema at up to
1920x1080@60 over UDP. Path: ffmpeg capture → NVENC (RTX, preset p1 /
low-latency tune, near-zero VRAM/CPU) or libx264 ultrafast+zerolatency
fallback → raw H.264/UDP → MediaCodec hardware decode (`low-latency`
mode) → Tidox's own VR rendering surface. No segment buffering anywhere;
the phone drops stale frames instead of queueing them.

**Not yet included:** PC audio, input forwarding (mouse/keyboard/gamepad
back to PC). Video-only prototype.

## Run

1. Install the stream build (`tidox-youtube-stream-mod.apk`, v2009;
   includes the YouTube mod) on the phone.
2. Phone and PC on the same Wi-Fi/LAN (5 GHz recommended). Find the
   phone's IP (phone Wi-Fi settings).
3. On the phone, in Tidox open the URL dialog and enter:

   ```
   http://127.0.0.1:5000/stream?w=1536&h=864&fps=60
   ```

   (Sender defaults to your native desktop size and prints the exact
   URL to paste; use `--width/--height` to override, e.g. 1920x1080.)

   You should see a black placeholder screen (that's expected — it only
   exists to create Tidox's VR surface) and a toast that the receiver is
   listening on UDP 5000. Put the headset on / enter VR.
4. On the PC:

   ```bat
   python stream_sender.py --ip <PHONE_IP>
   ```

   Options: `--bitrate 12` (Mbps, default 12), `--fps 60`,
   `--width 1920 --height 1080`, `--encoder x264` (force CPU encode),
   `--encoder nvenc` (force NVENC). Lower bitrate = less Wi-Fi load;
   8–16 Mbps is the useful range for 1080p60 on LAN.
   Capture auto-uses DXGI (`ddagrab`, `--capture` to override); UDP sends
   are paced at 2x bitrate (`--pace-mbps`). Measured glass-to-glass on
   Galaxy A15 + RTX 4050 dropped from ~0.83 s to the low hundreds of ms
   with these fixes (`work/glue/latency_test.py`).

Local loopback tests (sender → faithful receiver replica → ffmpeg):
clean LAN = packet-perfect, max frame 149 KB; 0.2% packet loss =
200/210 frames queued, recovery at keyframes every 0.5 s, no corrupt
frames fed to the decoder. Heavy loss (2%) freezes until an intact
keyframe — use 5 GHz Wi-Fi close to the router for gaming.

First frame should appear within ~1 s of starting the sender. If you see
nothing: check both devices are on the same subnet, Windows Firewall
allows python/ffmpeg on private networks, and no other app holds
UDP 5000 on the phone.
