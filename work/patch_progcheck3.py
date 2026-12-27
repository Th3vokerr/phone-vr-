import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali")
data = p.read_bytes()
if b"progcheck" in data:
    print("already patched")
    raise SystemExit
lines = data.splitlines(keepends=True)
# find method b start
mstart = next(i for i, l in enumerate(lines) if b".method public final b([FI)V" in l)
idx = None
for i in range(mstart, len(lines)):
    if lines[i].strip() == b":cond_3":
        idx = i
        break
assert idx is not None, "cond_3 not found in method b"
block = [
    '    const-string v17, "TidoxMod"\n',
    '    iget-object v18, v1, Lgc2;->d:Lpp1;\n',
    '    if-eqz v18, :pc_null\n',
    '    iget v18, v18, Lpp1;->a:I\n',
    '    invoke-static/range {v18 .. v18}, Ljava/lang/String;->valueOf(I)Ljava/lang/String;\n',
    '    move-result-object v18\n',
    '    goto :pc_have\n',
    '    :pc_null\n',
    '    const-string v18, "null"\n',
    '    :pc_have\n',
    '    invoke-static/range {v17 .. v18}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
    '    move-result v17\n',
    '    const-string v17, "TidoxMod"\n',
    '    const/4 v18, 0x0\n',
    '    aget v3, v2, v18\n',
    '    move/from16 v18, v3\n',
    '    invoke-static/range {v18 .. v18}, Ljava/lang/String;->valueOf(F)Ljava/lang/String;\n',
    '    move-result-object v18\n',
    '    invoke-static/range {v17 .. v18}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
    '    move-result v17\n',
]
lines.insert(idx+1, "".join(block).encode())
p.write_bytes(b"".join(lines))
print("progcheck3 inserted after cond_3 at line", idx+1)
