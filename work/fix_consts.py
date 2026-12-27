import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\ba3.smali")
data = p.read_bytes()
for a, b in [(b"0x3f800000", b"0x3f80"), (b"0x42a00000", b"0x42a0"),
             (b"0x3dcc0000", b"0x3dcc"), (b"0x42c80000", b"0x42c8")]:
    assert a in data, a
    data = data.replace(a, b)
p.write_bytes(data)
print("const literals fixed")
