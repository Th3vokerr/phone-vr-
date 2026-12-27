import subprocess, time, re, sys
import xml.etree.ElementTree as ET

ADB = r"C:\Users\Victus\stream-phone\work\tools\scrcpy\scrcpy-win64-v5.2\adb.exe"

def adb(*args, timeout=90):
    r = subprocess.run([ADB] + list(args), capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")

def shell(cmd, timeout=90):
    return adb("shell", cmd, timeout=timeout)

print("devices:", adb("devices").strip().replace("\n", " | "))
print("force-stop:", shell("am force-stop online.tidox.player.vr360").strip()[:100])
shell("logcat -c")
shell("logcat -b crash -c")
out = shell("am start -n online.tidox.player.vr360/.VideoActivity -a android.intent.action.VIEW -d 'https://www.youtube.com/watch?v=aqz-KE-bpKQ' -t video/mp4")
print("start:", out.strip()[:220])
time.sleep(11)
print("pid:", shell("pidof online.tidox.player.vr360").strip())
print("top:", [l.strip()[:160] for l in shell("dumpsys activity activities").splitlines() if "topResumedActivity" in l][:1])
logs = adb("logcat", "-d", "-s", "TidoxMod:V")
for l in logs.splitlines():
    if "loaded resolved" in l or "picked" in l:
        print("log:", l.strip()[:200])
# show controls
shell("input tap 540 1170")
time.sleep(1)
shell("uiautomator dump /sdcard/ui.xml", timeout=60)
adb("pull", "/sdcard/ui.xml", r"C:\Users\Victus\stream-phone\work\out\ui2.xml")
tree = ET.parse(r"C:\Users\Victus\stream-phone\work\out\ui2.xml")
target = None
for node in tree.iter("node"):
    rid = node.get("resource-id", "")
    desc = node.get("content-desc", "")
    if "enter_exit_vr" in rid:
        target = node
        print("VR button:", rid, desc, node.get("bounds"), "clickable=", node.get("clickable"), "enabled=", node.get("enabled"))
        break
if target is None:
    print("VR button NOT FOUND. All clickable nodes:")
    for node in tree.iter("node"):
        if node.get("clickable") == "true":
            print(" ", node.get("resource-id"), "|", node.get("content-desc"), "|", node.get("bounds"))
    sys.exit(1)
nums = [int(x) for x in re.findall(r"\d+", target.get("bounds"))]
cx, cy = (nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2
print(f"tapping VR at {cx},{cy}")
shell(f"input tap {cx} {cy}")
time.sleep(10)
print("pid after VR:", shell("pidof online.tidox.player.vr360").strip())
print("top after:", [l.strip()[:160] for l in shell("dumpsys activity activities").splitlines() if "topResumedActivity" in l][:1])
crash = adb("logcat", "-d", "-b", "crash")
hits = [l.strip()[:220] for l in crash.splitlines() if "Fatal signal" in l or "Abort message" in l or "FATAL" in l]
print("crash hits:", hits[:3] if hits else "NONE")
shell("screencap -p /sdcard/tvrfin.png")
print(adb("pull", "/sdcard/tvrfin.png", r"C:\Users\Victus\stream-phone\work\out\tvrfin.png").strip().splitlines()[-1:])
log = adb("logcat", "-d", "-s", "TidoxMod:V")
open(r"C:\Users\Victus\stream-phone\work\out\vrfin.log", "w", encoding="utf-8").write(log)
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
