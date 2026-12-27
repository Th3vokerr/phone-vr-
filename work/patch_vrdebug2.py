import pathlib

LOG_TMPL = (
    b'    const-string v0, "TidoxMod"\n'
    b'    const-string v1, "VRDBG %s"\n'
    b'    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n'
    b'    move-result v0\n'
)

jobs = [
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\ba3.smali",
     b".method public final onDrawEye(Lcom/google/vr/sdk/base/Eye;)V", b"onDrawEye"),
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\jj1.smali",
     b".method public final b(Lhq0;)V", b"jj1-bind-entry"),
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\com\google\vr\sdk\base\CardboardViewNativeImpl$RendererHelper.smali",
     b".method private callOnSurfaceCreated(Ljavax/microedition/khronos/egl/EGLConfig;)V", b"callOnSurfaceCreated"),
]

for path, sig, msg in jobs:
    p = pathlib.Path(path)
    data = p.read_bytes()
    if b"VRDBG" in data:
        print("already patched", p.name)
        continue
    si = data.find(sig)
    assert si > 0, f"sig not found in {path}"
    # find end of .locals line following the signature
    li = data.find(b".locals", si)
    assert li > si, "locals not found"
    nl = data.find(b"\n", li)
    assert nl > 0
    data = data[:nl+1] + (LOG_TMPL % msg) + data[nl+1:]
    p.write_bytes(data)
    print("patched", p.name, msg)
print("done")
