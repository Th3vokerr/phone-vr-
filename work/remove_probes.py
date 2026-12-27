import pathlib

def strip_block(path, marker, tag_prefix):
    p = pathlib.Path(path)
    lines = p.read_bytes().splitlines(keepends=True)
    idx = next((i for i, l in enumerate(lines) if marker in l), None)
    if idx is None:
        print("marker not found in", p.name)
        return
    # walk back to const-string TidoxMod line
    start = idx
    while start > 0 and b"TidoxMod" not in lines[start]:
        start -= 1
    assert b"TidoxMod" in lines[start], f"tag line not found before {marker}"
    # walk forward to move-result after Log.i invoke
    end = idx
    while end < len(lines) and b"move-result" not in lines[end]:
        end += 1
    assert end < len(lines), "move-result not found after marker"
    removed = end - start + 1
    del lines[start:end+1]
    p.write_bytes(b"".join(lines))
    print(p.name, "removed", removed, "lines for", marker)

strip_block(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali", b"VRDBG progcheck", b"v14")
strip_block(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\ba3.smali", b"VRDBG headdiag", b"v0")
print("done")
