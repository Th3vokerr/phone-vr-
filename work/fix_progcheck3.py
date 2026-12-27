import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali")
data = p.read_bytes()
repls = [
    (b"iget-object v18, v1, Lgc2;->d:Lpp1;", b"iget-object v0, v1, Lgc2;->d:Lpp1;"),
    (b"if-eqz v18, :pc_null", b"if-eqz v0, :pc_null"),
    (b"iget v18, v18, Lpp1;->a:I", b"iget v0, v0, Lpp1;->a:I"),
    (b"    invoke-static/range {v18 .. v18}, Ljava/lang/String;->valueOf(I)Ljava/lang/String;",
     b"    move/from16 v18, v0\n\n    invoke-static/range {v18 .. v18}, Ljava/lang/String;->valueOf(I)Ljava/lang/String;"),
    (b"    const/4 v18, 0x0\n\n    aget v3, v2, v18",
     b"    const/4 v4, 0x0\n\n    aget v3, v2, v4"),
]
for a, b in repls:
    assert a in data, a
    data = data.replace(a, b, 1)
p.write_bytes(data)
print("progcheck regs fixed")
