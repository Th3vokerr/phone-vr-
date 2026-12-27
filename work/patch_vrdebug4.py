import pathlib

def logblock(msg):
    return (
        b'    const-string v17, "TidoxMod"\n'
        b'    const-string v18, "VRDBG ' + msg + b'"\n'
        b'    invoke-static/range {v17 .. v18}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n'
        b'    move-result v17\n'
    )

p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali")
data = p.read_bytes()
if b"VRDBG early-return" in data:
    print("already patched")
    raise SystemExit

# 1) early-return log: insert before the monitor-exit that follows the
#    "if-nez v3, :cond_0" inside method b (search from method start)
mstart = data.find(b".method public final b([FI)V")
assert mstart > 0
anchor = b"if-nez v3, :cond_0"
ai = data.find(anchor, mstart)
assert ai > mstart
mi = data.find(b"monitor-exit p0", ai)
assert mi > ai
data = data[:mi] + logblock(b"early-return-no-mesh") + data[mi:]
print("inserted early-return log at", mi)

# 2) mesh-swapped log: after pp1.b(I) invoke
anchor2 = b"invoke-virtual {v0, v3}, Lpp1;->b(I)V"
ai2 = data.find(anchor2, mstart)
assert ai2 > mstart, "pp1.b anchor not found"
nl = data.find(b"\n", ai2)
data = data[:nl+1] + logblock(b"mesh-swapped") + data[nl+1:]
print("inserted mesh-swapped log")

# 3) tex-updated log: after updateTexImage invoke
anchor3 = b"invoke-virtual {v0}, Landroid/graphics/SurfaceTexture;->updateTexImage()V"
ai3 = data.find(anchor3, mstart)
assert ai3 > mstart, "updateTexImage anchor not found"
nl3 = data.find(b"\n", ai3)
data = data[:nl3+1] + logblock(b"tex-updated") + data[nl3+1:]
print("inserted tex-updated log")

p.write_bytes(data)
print("gc2 patched ok")
