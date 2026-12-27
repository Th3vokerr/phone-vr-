#!/usr/bin/env python3
"""Enter VR mode in the already-open Tidox stream via adb taps, then screencap."""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = r"C:\Users\Victus\stream-phone\work\tools\scrcpy\scrcpy-win64-v5.2\adb.exe"


def adb(*a, timeout=60):
    r = subprocess.run([ADB] + list(a), capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def shell(cmd, timeout=60):
    return adb("shell", cmd, timeout=timeout)


def main():
    out_png = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Victus\AppData\Local\Temp\opencode\phone_vr_big.png"
    top = shell("dumpsys activity activities | grep topResumedActivity")
    print("top before:", top.strip()[:140])
    if "VrVideoActivity" in top:
        print("already in VR")
    else:
        shell("input tap 540 1170")  # show controls (portrait coords)
        time.sleep(1.2)
        shell("uiautomator dump /sdcard/ui.xml", timeout=60)
        adb("pull", "/sdcard/ui.xml", r"C:\Users\Victus\AppData\Local\Temp\opencode\ui_vr.xml")
        tree = ET.parse(r"C:\Users\Victus\AppData\Local\Temp\opencode\ui_vr.xml")
        target = None
        for node in tree.iter("node"):
            if "enter_exit_vr" in node.get("resource-id", ""):
                target = node
                break
        if target is None:
            print("VR button NOT found")
            sys.exit(1)
        nums = [int(x) for x in re.findall(r"\d+", target.get("bounds"))]
        cx, cy = (nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2
        print(f"tapping VR at {cx},{cy}")
        shell(f"input tap {cx} {cy}")
        time.sleep(6)
        top = shell("dumpsys activity activities | grep topResumedActivity")
        print("top after:", top.strip()[:140])
    shell("screencap -p /sdcard/vrbig.png")
    print(adb("pull", "/sdcard/vrbig.png", out_png).strip().splitlines()[-1:])
    print("saved:", out_png)


if __name__ == "__main__":
    main()
