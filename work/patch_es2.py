import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\com\google\vr\ndk\base\GvrSurfaceView$DefaultContextFactory.smali")
lines = p.read_bytes().splitlines(keepends=True)
for i, l in enumerate(lines):
    if b"access$200" in l:
        # find move-result v1 within next 6 lines
        for j in range(i, min(i+8, len(lines))):
            if b"move-result v1" in lines[j]:
                if j+1 < len(lines) and b"const/4 v1, 0x2" in lines[j+1]:
                    print("already patched at line", j+1)
                    raise SystemExit
                lines.insert(j+1, b"    const/4 v1, 0x2\n")
                p.write_bytes(b"".join(lines))
                print("ES2 forced after line", j+1)
                raise SystemExit
print("access$200 / move-result not found")
raise SystemExit(1)
