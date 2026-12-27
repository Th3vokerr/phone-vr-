import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\pp1.smali")
data = p.read_bytes()
if b"pp1probe" in data:
    print("already patched")
    raise SystemExit
lines = data.splitlines(keepends=True)
mstart = next(i for i, l in enumerate(lines) if b".method public b(I)V" in l)
# bump locals 1 -> 6
assert b".locals 1" in lines[mstart+1], lines[mstart+1]
lines[mstart+1] = lines[mstart+1].replace(b".locals 1", b".locals 6")

entry = [
    '    const-string v2, "TidoxMod"\n',
    '    move/from16 v3, p1\n',
    '    invoke-static/range {v3 .. v3}, Ljava/lang/String;->valueOf(I)Ljava/lang/String;\n',
    '    move-result-object v3\n',
    '    invoke-static {v2, v3}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
    '    move-result v2\n',
]
# find end of method
mend = next(i for i in range(mstart, len(lines)) if lines[i].strip() == b".end method")
# find return-void before mend
ret = next(i for i in range(mend-1, mstart, -1) if lines[i].strip() == b"return-void")
exit_blocks = []
for field in [b"a", b"b", b"c", b"d", b"e", b"f"]:
    exit_blocks += [
        b'    iget v3, p0, Lpp1;->' + field + b':I\n',
        b'    invoke-static/range {v3 .. v3}, Ljava/lang/String;->valueOf(I)Ljava/lang/String;\n',
        b'    move-result-object v3\n',
        b'    const-string v2, "TidoxMod"\n',
        b'    invoke-static {v2, v3}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
        b'    move-result v2\n',
    ]
# insert exit blocks before return-void (do exit first to keep indices simple)
lines[ret:ret] = exit_blocks
lines[mstart+2:mstart+2] = [e.encode() for e in entry]
p.write_bytes(b"".join(lines))
print("pp1 probe inserted: entry at", mstart+2, "exit before return at", ret)
