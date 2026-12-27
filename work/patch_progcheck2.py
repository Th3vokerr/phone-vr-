import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali")
data = p.read_bytes()
if b"progcheck" in data:
    print("already patched")
    raise SystemExit
lines = data.splitlines(keepends=True)
idx = None
for i, l in enumerate(lines):
    if l.strip() == b":cond_3":
        idx = i
        break
assert idx is not None, "cond_3 line not found"
block_lines = [
    '    const-string v17, "TidoxMod"\n',
    '    new-instance v18, Ljava/lang/StringBuilder;\n',
    '    invoke-direct {v18}, Ljava/lang/StringBuilder;-><init>()V\n',
    '    const-string v0, "VRDBG progcheck prog="\n',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n',
    '    iget-object v0, v1, Lgc2;->d:Lpp1;\n',
    '    if-eqz v0, :vr_pc_null\n',
    '    iget v0, v0, Lpp1;->a:I\n',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;\n',
    '    goto :vr_pc_done\n',
    '    :vr_pc_null\n',
    '    const-string v0, "null"\n',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n',
    '    :vr_pc_done\n',
    '    const-string v0, " mvp0="\n',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n',
    '    const/4 v3, 0x0\n',
    '    aget v4, v2, v3\n',
    '    invoke-virtual {v18, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;\n',
    '    const-string v0, ","\n',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n',
    '    const/16 v3, 0x5\n',
    '    aget v4, v2, v3\n',
    '    invoke-virtual {v18, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;\n',
    '    const-string v0, ","\n',
    '    invoke-virtual {v18, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;\n',
    '    const/16 v3, 0xa\n',
    '    aget v4, v2, v3\n',
    '    invoke-virtual {v18, v4}, Ljava/lang/StringBuilder;->append(F)Ljava/lang/StringBuilder;\n',
    '    invoke-virtual {v18}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;\n',
    '    move-result-object v18\n',
    '    invoke-static {v17, v18}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
    '    move-result v17\n',
]
block = "".join(block_lines).encode()
lines.insert(idx+1, block)
p.write_bytes(b"".join(lines))
print("progcheck inserted after cond_3 line", idx+1)
