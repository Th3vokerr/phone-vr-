import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\ba3.smali")
data = p.read_bytes()
if b"headdiag" in data:
    print("already patched")
    raise SystemExit
anchor = b".method public final onDrawEye(Lcom/google/vr/sdk/base/Eye;)V"
si = data.find(anchor)
assert si > 0, "onDrawEye not found"
li = data.find(b".locals", si)
nl = data.find(b"\n", li)
assert li > si and nl > 0

lines = [
    '    const-string v0, "TidoxMod"',
    '    new-instance v1, Ljava/lang/StringBuilder;',
    '    invoke-direct {v1}, Ljava/lang/StringBuilder;-><init>()V',
    '    iget-object v2, p0, Lba3;->a:Lgc2;',
    '    iget-object v9, v2, Lgc2;->n:[F',
    '    const-string v8, "VRDBG headdiag "',
    '    invoke-virtual {v1, v8}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/4 v3, 0x0',
    '    aget v4, v9, v3',
    '    invoke-virtual {v1, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    const-string v8, ","',
    '    invoke-virtual {v1, v8}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/4 v3, 0x5',
    '    aget v4, v9, v3',
    '    invoke-virtual {v1, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    const-string v8, ","',
    '    invoke-virtual {v1, v8}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/4 v3, 0xa',
    '    aget v4, v9, v3',
    '    invoke-virtual {v1, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    const-string v8, ","',
    '    invoke-virtual {v1, v8}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/4 v3, 0xf',
    '    aget v4, v9, v3',
    '    invoke-virtual {v1, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    const-string v8, ",o="',
    '    invoke-virtual {v1, v8}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    iget-boolean v4, v2, Lgc2;->o:Z',
    '    invoke-virtual {v1, v4}, Ljava/lang/StringBuilder;->append(Z)Ljava/lang/StringBuilder;',
    '    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;',
    '    move-result-object v1',
    '    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I',
    '    move-result v0',
    '',
]
block = ("\n".join(lines)).encode()
data = data[:nl+1] + block + data[nl+1:]
p.write_bytes(data)
print("headdiag log inserted")
