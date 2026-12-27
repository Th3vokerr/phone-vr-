import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali")
data = p.read_bytes()
if b"progcheck" in data:
    print("already patched")
    raise SystemExit

anchor = b"    :cond_3\n    iget-object v0, v1, Lgc2;->d:Lpp1;"
assert anchor in data, "cond_3 anchor not found"

lines = [
    '    const-string v17, "TidoxMod"',
    '    new-instance v18, Ljava/lang/StringBuilder;',
    '    invoke-direct {v18}, Ljava/lang/StringBuilder;-><init>()V',
    '    const-string v0, "VRDBG progcheck prog="',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    iget-object v0, v1, Lgc2;->d:Lpp1;',
    '    if-eqz v0, :vr_pc_null',
    '    iget v0, v0, Lpp1;->a:I',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;',
    '    goto :vr_pc_done',
    '    :vr_pc_null',
    '    const-string v0, "null"',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    :vr_pc_done',
    '    const-string v0, " mvp0="',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/4 v3, 0x0',
    '    aget v4, v2, v3',
    '    invoke-virtual {v18, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    const-string v0, ","',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/16 v3, 0x5',
    '    aget v4, v2, v3',
    '    invoke-virtual {v18, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    const-string v0, ","',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;',
    '    const/16 v3, 0xa',
    '    aget v4, v2, v3',
    '    invoke-virtual {v18, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;',
    '    invoke-virtual {v18}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;',
    '    move-result-object v18',
    '    invoke-static {v17, v18}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I',
    '    move-result v17',
    '',
]
block = ("\n".join(lines)).encode()
replacement = b"    :cond_3\n" + block + b"    iget-object v0, v1, Lgc2;->d:Lpp1;"
data = data.replace(anchor, replacement, 1)
p.write_bytes(data)
print("progcheck log inserted")
