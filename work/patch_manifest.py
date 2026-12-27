import pathlib, re, shutil

base = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base")

# copy glue smali_classes2
src = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue-decode\smali_classes2")
dst = base / "smali_classes2"
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(src, dst)
print("copied smali_classes2:", [str(p.relative_to(dst)) for p in dst.rglob("*.smali")])

# manifest
p = base / "AndroidManifest.xml"
t = p.read_text()
t = t.replace(' android:requiredSplitTypes="base__abi,base__density"', "")
t = t.replace(' android:splitTypes=""', "")
t = t.replace('android:extractNativeLibs="false"', 'android:extractNativeLibs="true"')
for name in ["com.android.vending.splits.required", "com.android.vending.splits",
             "com.android.vending.derived.apk.id"]:
    pat = re.compile(r'\s*<meta-data android:name="' + re.escape(name) + r'"[^>]*/>')
    t2 = pat.sub("", t)
    print("manifest meta removed", name, t2 != t)
    t = t2
p.write_text(t)
print("manifest ok, extractNativeLibs=true:", 'extractNativeLibs="true"' in p.read_text())

# strings
sp = base / "res" / "values" / "strings.xml"
s = sp.read_text()
if "youtube_resolver_title" not in s:
    add = ('    <string name="youtube_resolver_title">YouTube resolver URL (optional)</string>\n'
           '    <string name="youtube_resolver_summary">Companion server e.g. http://192.168.1.50:8765 - leave empty for on-device</string>\n'
           '</resources>')
    assert "</resources>" in s
    s = s.replace("</resources>", add, 1)
    sp.write_text(s)
    print("strings patched")
else:
    print("strings already patched")

# preferences
pp = base / "res" / "xml" / "preferences.xml"
x = pp.read_text()
if "youtube_resolver_url" not in x:
    anchor = 'android:key="keep_screen_on"'
    idx = x.find(anchor)
    assert idx >= 0
    end = x.find("/>", idx)
    insert = ('\n        <EditTextPreference android:title="@string/youtube_resolver_title" '
              'android:summary="@string/youtube_resolver_summary" '
              'android:key="youtube_resolver_url" android:defaultValue="" />')
    x = x[:end + 2] + insert + x[end + 2:]
    pp.write_text(x)
    print("preferences patched")
else:
    print("preferences already patched")
print("done")
