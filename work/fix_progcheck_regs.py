import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\gc2.smali")
data = p.read_bytes()
pi = data.find(b"VRDBG progcheck")
assert pi > 0, "progcheck not found"
start = data.rfind(b"const-string v17", 0, pi)
assert start > 0, "block start not found"
endmark = b"move-result v17"
ei = data.find(endmark, pi)
assert ei > pi, "block end not found"
ei = ei + len(endmark)
block = data[start:ei]
newblock = block.replace(b"v17", b"v14").replace(b"v18", b"v15")
data = data[:start] + newblock + data[ei:]
p.write_bytes(data)
print("progcheck regs remapped v17->v14 v18->v15, block bytes", len(block))
