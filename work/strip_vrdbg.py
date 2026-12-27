import pathlib

files = [
    r"C:\Users\Victus\stream-phone\work\apktool-base\smali\ba3.smali",
    r"C:\Users\Victus\stream-phone\work\apktool-base\smali\jj1.smali",
    r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali",
    r"C:\Users\Victus\stream-phone\work\apktool-base\smali\el0.smali",
    r"C:\Users\Victus\stream-phone\work\apktool-base\smali\com\google\vr\sdk\base\CardboardViewNativeImpl$RendererHelper.smali",
]

for path in files:
    p = pathlib.Path(path)
    if not p.exists():
        print("missing", path)
        continue
    lines = p.read_bytes().splitlines(keepends=True)
    out = []
    i = 0
    removed = 0
    while i < len(lines):
        if b"VRDBG" in lines[i]:
            # pop preceding const-string TidoxMod line
            if out and b"TidoxMod" in out[-1]:
                out.pop()
            # skip VRDBG line, invoke line, move-result line
            i += 1
            if i < len(lines) and b"Log;->i" in lines[i]:
                i += 1
            if i < len(lines) and b"move-result" in lines[i]:
                i += 1
            removed += 1
            continue
        out.append(lines[i])
        i += 1
    p.write_bytes(b"".join(out))
    print(p.name, "removed blocks:", removed)
print("done")
