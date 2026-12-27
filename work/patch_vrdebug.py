import pathlib

LOG = (
    b'\n    const-string v0, "TidoxMod"\n'
    b'    const-string v1, "VRDBG %s"\n'
    b'    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n'
    b'    move-result v0\n'
)

jobs = [
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\ba3.smali",
     b".method public final onDrawEye(Lcom/google/vr/sdk/base/Eye;)V\n    .locals 9\n", b"onDrawEye"),
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\jj1.smali",
     b".method public final b(Lhq0;)V\n    .locals 5\n", b"jj1-bind-entry"),
    (r"C:\Users\Victus\stream-phone\work\apktool-base\smali\com\google\vr\sdk\base\CardboardViewNativeImpl$RendererHelper.smali",
     b".method private callOnSurfaceCreated(Ljavax/microedition/khronos/egl/EGLConfig;)V\n    .locals 2\n", b"callOnSurfaceCreated"),
]

for path, anchor, msg in jobs:
    p = pathlib.Path(path)
    data = p.read_bytes()
    if b"VRDBG" in data:
        print("already patched", p.name)
        continue
    assert anchor in data, f"anchor not found in {path}"
    ins = LOG % msg
    data = data.replace(anchor, anchor + ins, 1)
    p.write_bytes(data)
    print("patched", p.name, msg)
print("done")
