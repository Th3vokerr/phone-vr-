import pathlib, re, zipfile

base = pathlib.Path(r"C:\Users\Victus\stream-phone\work\v12-apktool")

# 1) lj6.D -> return false
p = base / "smali" / "lj6.smali"
data = p.read_bytes()
start = data.find(b".method public static D(Landroid/net/Uri;)Z")
assert start > 0, "lj6.D not found"
endmark = b".end method"
end = data.find(endmark, start)
assert end > start
end = end + len(endmark)
new_method = (
    b".method public static D(Landroid/net/Uri;)Z\n"
    b"    .locals 1\n"
    b"\n"
    b"    const/4 v0, 0x0\n"
    b"\n"
    b"    return v0\n"
    b".end method"
)
data = data[:start] + new_method + data[end:]
p.write_bytes(data)
print("lj6.D patched")

# 2) tw1.e entry intercept (insert after .locals line of method e)
p = base / "smali" / "tw1.smali"
lines = p.read_bytes().splitlines(keepends=True)
mstart = next(i for i, l in enumerate(lines) if b".method public e(Lv51;)V" in l)
lidx = next(i for i in range(mstart, mstart+5) if b".locals" in lines[i])
block = [
    b'    move-object/from16 v0, p0\n',
    b'\n',
    b'    move-object/from16 v1, p1\n',
    b'\n',
    b'    invoke-static/range {v0 .. v1}, Ltidoxmod/Resolver;->maybeResolve(Ljava/lang/Object;Ljava/lang/Object;)Z\n',
    b'\n',
    b'    move-result v0\n',
    b'\n',
    b'    if-eqz v0, :tidoxmod_orig\n',
    b'\n',
    b'    return-void\n',
    b'\n',
    b'    :tidoxmod_orig\n',
]
lines[lidx+1:lidx+1] = block
p.write_bytes(b"".join(lines))
print("tw1.e intercept inserted after locals at line", lidx+1)

# 3) manifest
p = base / "AndroidManifest.xml"
t = p.read_text()
t = t.replace(' android:requiredSplitTypes="base__abi,base__density"', "")
t = t.replace(' android:splitTypes=""', "")
t = t.replace('android:extractNativeLibs="false"', 'android:extractNativeLibs="true"')
for name in ["com.android.vending.splits.required", "com.android.vending.splits",
             "com.android.vending.derived.apk.id"]:
    pat = re.compile(r'\s*<meta-data android:name="' + re.escape(name) + r'"[^>]*/>')
    t = pat.sub("", t)
p.write_text(t)
print("manifest patched, extractNativeLibs=true:", 'extractNativeLibs="true"' in p.read_text())

# 4) strings + preferences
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

# 5) arm64 libs
with zipfile.ZipFile(r"C:\Users\Victus\stream-phone\work\v12-extracted\config.arm64_v8a.apk") as z:
    for n in z.namelist():
        if n.startswith("lib/") and n.endswith(".so"):
            dest = base / n
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(n))
            print("lib", n, dest.stat().st_size)

# 6) xhdpi drawables (skip .9.png and arsc)
with zipfile.ZipFile(r"C:\Users\Victus\stream-phone\work\v12-extracted\config.xhdpi.apk") as z:
    cnt = 0
    for n in z.namelist():
        if n.startswith("res/drawable") and not n.endswith("/") and not n.endswith(".9.png"):
            dest = base / n
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                dest.write_bytes(z.read(n))
                cnt += 1
    print("xhdpi drawables copied", cnt)
print("all v12 patches done")
