#!/usr/bin/env python3
"""Hardcode VR render scale = 1.0 in VrVideoActivity.

Settings screen crashes in the rebuilt APK (missing appcompat drawable
resource), so the user cannot change it from the UI. Force v1 = 1.0f
right before setRenderTargetScale, regardless of the stored pref.
Also flips the pref default 0.75 -> 1.0 for consistency.
"""
import pathlib
import shutil

BASE = pathlib.Path(r"C:\Users\Victus\stream-phone\work\v12-apktool")
BACKUP = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\renderscale-backup")
BACKUP.mkdir(parents=True, exist_ok=True)

smali = BASE / "smali/online/tidox/player/vr360/VrVideoActivity.smali"
dst = BACKUP / smali.name
if not dst.exists():
    shutil.copy2(smali, dst)
    print("backed up", dst)

t = smali.read_text()
assert t.count('const-string v3, "0.75"') == 1
t = t.replace('const-string v3, "0.75"', 'const-string v3, "1.0"')
assert t.count("const/high16 v1, 0x3f400000    # 0.75f") == 1
t = t.replace("const/high16 v1, 0x3f400000    # 0.75f", "const/high16 v1, 0x3f800000    # 1.0f")
anchor = "    :goto_0\n    invoke-virtual {v0, v1}, Lcom/google/vr/sdk/base/GvrView;->setRenderTargetScale(F)V"
assert t.count(anchor) == 1
t = t.replace(anchor,
              "    :goto_0\n"
              "    const/high16 v1, 0x3f800000    # 1.0f (hardcoded; settings UI crashes)\n"
              "    invoke-virtual {v0, v1}, Lcom/google/vr/sdk/base/GvrView;->setRenderTargetScale(F)V")
smali.write_text(t)
print("VrVideoActivity.smali patched: render scale forced to 1.0")

pref = BASE / "res/xml/preferences.xml"
if pref.exists():
    dst2 = BACKUP / pref.name
    if not dst2.exists():
        shutil.copy2(pref, dst2)
    pt = pref.read_text()
    if 'android:defaultValue="0.75"' in pt:
        pref.write_text(pt.replace('android:defaultValue="0.75"', 'android:defaultValue="1.0"'))
        print("preferences.xml default -> 1.0")
    else:
        print("preferences.xml default already not 0.75 (skipped)")
else:
    print("no res/xml/preferences.xml (skipped)")
