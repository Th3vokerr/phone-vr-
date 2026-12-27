#!/usr/bin/env python3
"""Restart Tidox stream receiver with given URL params (clean threads)."""
import argparse
import subprocess
import time

ADB = r"C:\Users\Victus\stream-phone\work\tools\scrcpy\scrcpy-win64-v5.2\adb.exe"


def adb(*a):
    r = subprocess.run([ADB] + list(a), capture_output=True, text=True, timeout=60)
    return (r.stdout or "") + (r.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--w", type=int, default=1536)
    ap.add_argument("--h", type=int, default=864)
    ap.add_argument("--fps", type=int, default=45)
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--wait", type=float, default=5.0)
    a = ap.parse_args()
    print(adb("shell", "am force-stop online.tidox.player.vr360").strip())
    adb("logcat", "-c")
    url = f"http://127.0.0.1:{a.port}/stream?w={a.w}&h={a.h}&fps={a.fps}"
    cmd = ("am start -n online.tidox.player.vr360/.VideoActivity "
           "-a android.intent.action.VIEW "
           f"-d '{url}' -t video/mp4")
    print("intent:", cmd)
    print(adb("shell", cmd).strip())
    time.sleep(a.wait)
    print("pid:", adb("shell", "pidof online.tidox.player.vr360").strip())
    for l in adb("logcat", "-d", "-s", "TidoxMod:V").splitlines():
        if "stream" in l and "fps fed" not in l:
            print(l.strip()[:200])


if __name__ == "__main__":
    main()
