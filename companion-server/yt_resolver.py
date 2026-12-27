#!/usr/bin/env python3
"""
Companion YouTube resolver for the Tidox mod.

Run this on a PC on the same Wi-Fi/LAN as the phone (home IP is best -
YouTube bot-gates datacenter IPs). The phone app calls:

    GET http://<this-pc-lan-ip>:8765/resolve?id=<videoId>

and gets JSON like {"dash_url": ..., "title": ..., "projection": "flat_mono"}
or {"stream_url": <muxed mp4>, ...}. When separate audio+video formats are
picked, this server generates a DASH manifest at /yt/<id>/manifest.mpd
pointing at the googlevideo URLs, which the app's ExoPlayer plays directly.

Usage:
    pip install yt-dlp
    python yt_resolver.py [--port 8765] [--host 0.0.0.0] [--cookies cookies.txt]
"""
import argparse
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from xml.sax.saxutils import escape

MANIFESTS = {}  # video_id -> (expiry_epoch, mpd_bytes)
LOCK = threading.Lock()
ARGS = None


def fmt_num(f, key, default=0):
    v = f.get(key)
    return v if isinstance(v, (int, float)) else default


def pick_muxed(formats):
    best = None
    for f in formats:
        if not f.get("url"):
            continue
        if f.get("vcodec") in (None, "none") or f.get("acodec") in (None, "none"):
            continue
        h = fmt_num(f, "height")
        if h > 1080:
            continue
        if best is None or h > fmt_num(best, "height"):
            best = f
    return best


def pick_video(formats):
    candidates = []
    for f in formats:
        if not f.get("url"):
            continue
        if f.get("vcodec") in (None, "none"):
            continue
        if f.get("acodec") not in (None, "none"):
            continue  # video-only only here
        candidates.append(f)
    if not candidates:
        return None

    def score(f):
        h = fmt_num(f, "height")
        vcodec = str(f.get("vcodec") or "")
        # prefer H.264 (avc) <=1080p: best hardware decode on Samsung phones
        pref = 0
        if vcodec.startswith("avc") and h <= 1080:
            pref = 30000
        elif vcodec.startswith("avc"):
            pref = 10000
        elif h <= 1080:
            pref = 5000
        return (pref, h, fmt_num(f, "tbr"))

    candidates.sort(key=score)
    return candidates[-1]


def pick_audio(formats):
    candidates = []
    for f in formats:
        if not f.get("url"):
            continue
        if f.get("acodec") in (None, "none"):
            continue
        if f.get("vcodec") not in (None, "none"):
            continue
        if f.get("is_drc"):
            continue
        candidates.append(f)
    if not candidates:
        return None

    def score(f):
        acodec = str(f.get("acodec") or "")
        pref = 10000 if acodec.startswith("mp4a") else 0
        return (pref, fmt_num(f, "abr") or fmt_num(f, "tbr"))

    candidates.sort(key=score)
    return candidates[-1]


def guess_projection(fmt):
    note = str(fmt.get("format_note") or "").lower()
    if "mesh" in note:
        return "180_lr"  # VR180: best-effort equirect SBS mapping in Tidox
    if fmt.get("is_spherical"):
        return "360_mono"
    if "360" in note or "spherical" in note:
        return "360_mono"
    return "flat_mono"


def _seg_base(fmt):
    init = fmt.get("init_range") or {}
    idx = fmt.get("index_range") or {}
    init_range = f"{init.get('start', 0)}-{init.get('end', 0)}"
    index_range = f"{idx.get('start', 0)}-{idx.get('end', 0)}"
    return init_range, index_range


def generate_mpd(video, audio, duration_sec):
    dur = float(duration_sec or 0) or 0.0
    dur_str = f"PT{dur:.3f}S" if dur > 0 else "PT0S"

    def adaptation(fmt, kind):
        mime = fmt.get("mime_type") or ("video/mp4" if kind == "video" else "audio/mp4")
        codecs = fmt.get("vcodec") if kind == "video" else fmt.get("acodec")
        bw = int((fmt_num(fmt, "tbr") or 0) * 1000) or 1000000
        w = int(fmt_num(fmt, "width"))
        h = int(fmt_num(fmt, "height"))
        fps = fmt_num(fmt, "fps")
        init_range, index_range = _seg_base(fmt)
        attrs = f'mimeType="{escape(str(mime), {chr(34): "&quot;"})}" codecs="{escape(str(codecs or ""), {chr(34): "&quot;"})}" bandwidth="{bw}"'
        if kind == "video" and w and h:
            attrs += f' width="{w}" height="{h}"'
            if fps:
                attrs += f' frameRate="{int(fps)}"'
        s = f'    <AdaptationSet {attrs}>\n'
        if kind == "audio":
            ch = int(fmt_num(fmt, "audio_channels") or 2)
            s += f'      <AudioChannelConfiguration schemeIdUri="urn:mpeg:dash:23003:3:audio_channel_configuration:2011" value="{ch}"/>\n'
        rep = f'      <Representation id="{fmt.get("format_id")}" bandwidth="{bw}"'
        if kind == "video" and w and h:
            rep += f' width="{w}" height="{h}"'
        rep += f' codecs="{escape(str(codecs or ""), {chr(34): "&quot;"})}">{""}'
        s += rep + "\n"
        s += f'        <SegmentBase indexRange="{index_range}">\n'
        s += f'          <Initialization range="{init_range}" sourceURL="{escape(str(fmt.get("url")), {chr(34): "&quot;"})}"/>\n'
        s += "        </SegmentBase>\n      </Representation>\n    </AdaptationSet>\n"
        return s

    mpd = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<MPD xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xmlns="urn:mpeg:DASH:schema:MPD:2011" '
        'xsi:schemaLocation="urn:mpeg:DASH:schema:MPD:2011 DASH-MPD.xsd" '
        'minBufferTime="PT1.500S" profiles="urn:mpeg:dash:profile:isoff-main:2011" '
        f'type="static" mediaPresentationDuration="{dur_str}">\n'
        "  <Period>\n"
        + adaptation(video, "video")
        + adaptation(audio, "audio")
        + "  </Period>\n</MPD>\n"
    )
    return mpd.encode("utf-8")


def extract(video_id):
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("yt-dlp not installed: pip install yt-dlp")
    url = f"https://www.youtube.com/watch?v={video_id}"
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "extractor_args": {"youtube": {"player_client": ["android_vr"]}},
    }
    if ARGS and ARGS.cookies:
        opts["cookiefile"] = ARGS.cookies
    with yt_dlp.YoutubeDL(opts) as ydl:
        try:
            return ydl.extract_info(url, download=False)
        except Exception:
            # android_vr can be picky for some videos; retry with defaults
            opts.pop("extractor_args", None)
            with yt_dlp.YoutubeDL(opts) as ydl2:
                return ydl2.extract_info(url, download=False)


def resolve(video_id, host):
    info = extract(video_id)
    title = info.get("title")
    duration = info.get("duration")
    formats = info.get("formats") or []

    dash = info.get("dash_manifest_url") or info.get("manifest_url")
    if dash and "dash" in str(info.get("protocol") or "dash"):
        return {"dash_url": dash, "title": title, "projection": "flat_mono"}

    video = pick_video(formats)
    audio = pick_audio(formats)
    if video is not None and audio is not None and video.get("url") and audio.get("url"):
        if video.get("init_range") and audio.get("init_range"):
            mpd = generate_mpd(video, audio, duration)
            with LOCK:
                MANIFESTS[video_id] = (time.time() + 4 * 3600, mpd)
            # host is the Host header the phone used to reach us (LAN IP)
            return {
                "dash_url": f"http://{host}/yt/{video_id}/manifest.mpd",
                "title": title,
                "projection": guess_projection(video),
            }

    muxed = pick_muxed(formats)
    if muxed is not None:
        return {
            "stream_url": muxed.get("url"),
            "title": title,
            "projection": guess_projection(muxed),
        }
    if video is not None:
        # video-only fallback (no audio) - still better than nothing for 360
        return {
            "stream_url": video.get("url"),
            "title": title,
            "projection": guess_projection(video),
        }
    raise RuntimeError("no playable formats found")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[resolver] %s - %s\n" % (self.address_string(), fmt % args))

    def _json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path in ("/", "/health"):
            return self._json(200, {"ok": True, "service": "tidox-youtube-resolver"})
        m = re.match(r"^/yt/([A-Za-z0-9_-]{6,20})/manifest\.mpd$", path)
        if m:
            vid = m.group(1)
            with LOCK:
                item = MANIFESTS.get(vid)
            if item and item[0] > time.time():
                body = item[1]
                self.send_response(200)
                self.send_header("Content-Type", "application/dash+xml")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            return self._json(404, {"error": "manifest expired or unknown, re-resolve"})
        if path == "/resolve":
            qs = parse_qs(u.query)
            vid = (qs.get("id") or [None])[0]
            url_in = (qs.get("url") or [None])[0]
            if not vid and url_in:
                mm = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{6,20})", url_in)
                vid = mm.group(1) if mm else None
            if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", vid):
                return self._json(400, {"error": "missing/invalid id"})
            host = self.headers.get("Host") or f"{ARGS.host}:{ARGS.port}"
            try:
                result = resolve(vid, host)
                return self._json(200, result)
            except Exception as e:
                return self._json(502, {"error": str(e)[:400], "id": vid})
        return self._json(404, {"error": "not found: " + path})


def main():
    global ARGS
    ap = argparse.ArgumentParser(description="Tidox YouTube companion resolver")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--cookies", default=None, help="path to yt-dlp cookies.txt (optional)")
    ARGS = ap.parse_args()
    server = ThreadingHTTPServer((ARGS.host, ARGS.port), Handler)
    print(f"tidox-youtube-resolver listening on http://{ARGS.host}:{ARGS.port}  (GET /resolve?id=...)", flush=True)
    print("On the phone, Wi-Fi must reach this PC. Set in Tidox > Settings:", flush=True)
    print(f"  YouTube resolver URL = http://<this-pc-lan-ip>:{ARGS.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
