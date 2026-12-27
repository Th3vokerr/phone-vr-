import pathlib

LOG_TMPL = (
    b'    const-string v0, "TidoxMod"\n'
    b'    const-string v1, "VRDBG %s"\n'
    b'    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n'
    b'    move-result v0\n'
)

jobs = [
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\el0.smali",
     b".method public final onFrameAvailable(Landroid/graphics/SurfaceTexture;)V", b"frameAvailable"),
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali",
     b".method public final b([FI)V", b"gc2-draw-entry"),
]

for path, sig, msg in jobs:
    p = pathlib.Path(path)
    data = p.read_bytes()
    tag = b"VRDBG " + msg
    if tag in data:
        print("already patched", p.name, msg)
        continue
    si = data.find(sig)
    assert si > 0, f"sig not found in {path}"
    li = data.find(b".locals", si)
    nl = data.find(b"\n", li)
    assert li > si and nl > 0
    data = data[:nl+1] + (LOG_TMPL % msg) + data[nl+1:]
    p.write_bytes(data)
    print("patched", p.name, msg)
print("done")
