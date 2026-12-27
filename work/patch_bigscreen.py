#!/usr/bin/env python3
"""Enlarge the flat VR cinema screen (mg1 FLAT quad) ~1.5x and make the
VR clear color black instead of gray.

mg1.m9909d FLAT branch (jadx):
  x extents      : -1.6f .. 1.6f        (width 3.2 at z=-2.5)
  height divisor : 3.2f / aspect / 2
-> width 4.8 (x +-2.4f), height divisor 4.8f.
l92.m9229c: glClearColor(0.5,0.5,0.5,1) -> (0,0,0,1).
Idempotent-ish: asserts original constants present exactly as expected.
"""
import pathlib
import shutil
import struct

BASE = pathlib.Path(r"C:\Users\Victus\stream-phone\work\v12-apktool\smali")
BACKUP = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\bigscreen-backup")
BACKUP.mkdir(parents=True, exist_ok=True)


def fbits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


mg1 = BASE / "mg1.smali"
l92 = BASE / "l92.smali"
for f in (mg1, l92):
    dst = BACKUP / f.name
    if not dst.exists():
        shutil.copy2(f, dst)
        print("backed up", dst)

t = mg1.read_text()
# :array_0 x extents
old_neg = "-0x40333333    # -1.6f"
old_pos = "0x3fcccccd    # 1.6f"
assert t.count(old_neg) == 2 and t.count(old_pos) == 2, (t.count(old_neg), t.count(old_pos))
t = t.replace(old_neg, f"-0x{fbits(2.4):08x}    # -2.4f")
t = t.replace(old_pos, f"0x{fbits(2.4):08x}    # 2.4f")
# height divisor const 3.2f -> 4.8f (only in the FLAT branch context)
old_c = f"const v3, 0x{fbits(3.2):08x}    # 3.2f"
assert t.count(old_c) == 1, t.count(old_c)
t = t.replace(old_c, f"const v3, 0x{fbits(4.8):08x}    # 4.8f")
mg1.write_text(t)
print("mg1 patched: x +-1.6->+-2.4, height const 3.2->4.8")

lines = l92.read_text().splitlines(keepends=True)
patched = 0
for i, line in enumerate(lines):
    if "glClearColor" in line:
        for j in range(i - 1, max(-1, i - 5), -1):
            if "0x3f000000" in lines[j] and "0.5f" in lines[j]:
                lines[j] = lines[j].replace("0x3f000000    # 0.5f", "0x0    # 0.0f")
                patched += 1
                break
assert patched == 1, patched
l92.write_text("".join(lines))
print("l92 patched: clear color 0.5 -> 0.0 (black)")

# bump versionCode 2014 -> 2015
y = BASE.parent / "apktool.yml"
yt = y.read_text()
assert "versionCode: 2014" in yt
y.write_text(yt.replace("versionCode: 2014", "versionCode: 2015"))
print("apktool.yml versionCode -> 2015")
