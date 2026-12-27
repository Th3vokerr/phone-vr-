import subprocess, time, re, sys
import xml.etree.ElementTree as ET

ADB = r"C:\Users\Victus\stream-phone\work\tools\scrcpy\scrcpy-win64-v5.2\adb.exe"

def adb(*args, timeout=60):
    r = subprocess.run([ADB] + list(args), capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")

def shell(cmd, timeout=60):
    return adb("shell", cmd, timeout=timeout)

print(adb("devices"))
shell("logcat -c")
shell("logcat -b crash -c")
out = shell("am start -n online.tidox.player.vr360/.VideoActivity -a android.intent.action.VIEW -d 'https://www.youtube.com/watch?v=aqz-KE-bpKQ' -t video/mp4")
print("start:", out.strip()[:200])
time.sleep(8)
print("pid after launch:", shell("pidof online.tidox.player.vr360").strip())
print("top:", [l for l in shell("dumpsys activity activities").splitlines() if "topResumedActivity" in l][:1])
# show controls, then pause so they stay visible
shell("input tap 540 1170")
time.sleep(1)
shell("input tap 540 2240")
time.sleep(1)
# dump UI hierarchy to find VR button bounds
shell("uiautomator dump /sdcard/ui.xml", timeout=60)
adb("pull", "/sdcard/ui.xml", r"C:\Users\Victus\stream-phone\work\out\ui.xml")
tree = ET.parse(r"C:\Users\Victus\stream-phone\work\out\ui.xml")
target = None
for node in tree.iter("node"):
    rid = node.get("resource-id", "")
    desc = node.get("content-desc", "")
    txt = node.get("text", "")
    if "enter_exit_vr" in rid or "Enter VR" in desc or "exit VR" in desc or "Enter VR" in txt:
        target = node
        print("found VR button:", rid, "| desc:", desc, "| bounds:", node.get("bounds"), "| clickable:", node.get("clickable"))
        break
if target is None:
    print("VR button NOT found in UI dump; nodes with VR in desc:")
    for node in tree.iter("node"):
        d = node.get("content-desc", "")
        if "VR" in d or "vr" in d.lower():
            print(" ", node.get("resource-id"), d, node.get("bounds"))
    sys.exit(1)
b = target.get("bounds")
nums = [int(x) for x in re.findall(r"\d+", b)]
cx, cy = (nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2
print(f"tapping VR button at {cx},{cy}")
shell(f"input tap {cx} {cy}")
time.sleep(9)
print("pid after VR tap:", shell("pidof online.tidox.player.vr360").strip())
tops = [l.strip() for l in shell("dumpsys activity activities").splitlines() if "topResumedActivity" in l]
print("top after:", tops[:1])
crash = adb("logcat", "-d", "-b", "crash")
hits = [l.strip()[:200] for l in crash.splitlines() if "Fatal signal" in l or "Abort message" in l]
print("crash hits:", hits[:4] if hits else "NONE")
shell("screencap -p /sdcard/t20vr3.png")
print(adb("pull", "/sdcard/t20vr3.png", r"C:\Users\Victus\stream-phone\work\out\t20vr3.png").strip().splitlines()[-1:])
# VRDBG counts after entry
log = adb("logcat", "-d", "-s", "TidoxMod:V")
open(r"C:\Users\Victus\stream-phone\work\out\vrdbg20c.log", "w", encoding="utf-8").write(log)
import collections
lines = log.splitlines()
entry = next((i for i, l in enumerate(lines) if "callOnSurfaceCreated" in l), None)
print("VR entry idx:", entry)
if entry is not None:
    c = collections.Counter()
    for l in lines[entry:]:
        m = re.search(r"VRDBG (\S+)", l)
        if m: c[m.group(1)] += 1
    print("AFTER VR counts:", dict(c))
