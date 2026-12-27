#!/usr/bin/env python3
"""Set Tidox VR render scale to Sharp (100%) via the settings UI."""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = r"C:\Users\Victus\stream-phone\work\tools\scrcpy\scrcpy-win64-v5.2\adb.exe"
DUMP = r"C:\Users\Victus\AppData\Local\Temp\opencode\ui_scale.xml"


def adb(*a, timeout=60):
    r = subprocess.run([ADB] + list(a), capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def shell(cmd, timeout=60):
    return adb("shell", cmd, timeout=timeout)


def tap_node(node, label):
    b = node.get("bounds")
    nums = [int(x) for x in re.findall(r"\d+", b)]
    cx, cy = (nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2
    print(f"tapping {label} at {cx},{cy} bounds={b}")
    shell(f"input tap {cx} {cy}")
    time.sleep(1.5)


def dump_tree():
    shell("uiautomator dump /sdcard/ui.xml", timeout=60)
    adb("pull", "/sdcard/ui.xml", DUMP)
    return ET.parse(DUMP)


def find(tree, *subs):
    out = []
    for node in tree.iter("node"):
        hay = " ".join([node.get("text", ""), node.get("content-desc", ""), node.get("resource-id", "")]).lower()
        if any(s.lower() in hay for s in subs):
            out.append(node)
    return out


def main():
    # exit VR if needed
    top = shell("dumpsys activity activities | grep topResumedActivity")
    print("top:", top.strip()[:130])
    if "VrVideoActivity" in top:
        shell("input keyevent 4")
        time.sleep(2)
    # open library (launcher/main)
    print(shell("am start -n online.tidox.player.vr360/.library.LibraryActivity").strip()[:160])
    time.sleep(3)
    # dismiss rating dialog if present
    for _ in range(3):
        tree = dump_tree()
        later = find(tree, "later")
        if not later:
            break
        tap_node(later[0], "Later (dismiss dialog)")
        time.sleep(1)
    tree = dump_tree()
    cands = find(tree, "settings")
    if not cands:
        # gear icon: clickable node in top-right corner
        for node in tree.iter("node"):
            if node.get("clickable") == "true":
                nums = [int(x) for x in re.findall(r"\d+", node.get("bounds", ""))]
                if len(nums) == 4 and nums[1] < 300 and nums[0] > 800:
                    cands.append(node)
    print("settings candidates:", [(c.get("content-desc"), c.get("text"), c.get("bounds")) for c in cands][:6])
    if not cands:
        shell("screencap -p /sdcard/lib.png")
        adb("pull", "/sdcard/lib.png", r"C:\Users\Victus\AppData\Local\Temp\opencode\phone_lib.png")
        print("no settings button found; screencap saved phone_lib.png")
        return 1
    tap_node(cands[0], "settings")
    tree = dump_tree()
    # scroll if needed: find render scale row text
    rows = find(tree, "render", "vr scale", "sharp")
    print("rows:", [(c.get("text"), c.get("bounds")) for c in rows][:8])
    if not rows:
        shell("input swipe 540 1800 540 700 300")
        time.sleep(1)
        tree = dump_tree()
        rows = find(tree, "render", "vr scale", "sharp")
        print("rows after scroll:", [(c.get("text"), c.get("bounds")) for c in rows][:8])
    if not rows:
        alltext = [n.get("text") for n in tree.iter("node") if n.get("text")]
        print("visible texts:", alltext[:30])
        return 1
    # tap the row's clickable parent: tap the text node itself (ListPreference row)
    tap_node(rows[0], "vr render scale row")
    tree = dump_tree()
    opts = find(tree, "sharp", "balanced", "battery")
    print("options:", [(c.get("text"), c.get("bounds")) for c in opts][:8])
    sharp = [c for c in opts if "sharp" in c.get("text", "").lower()]
    if not sharp:
        print("Sharp option not found")
        return 1
    tap_node(sharp[0], "Sharp (100%)")
    tree = dump_tree()
    rows = find(tree, "sharp", "88", "render")
    print("after:", [(c.get("text"), c.get("bounds")) for c in rows][:8])
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
