import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\online\tidox\player\vr360\VrVideoActivity.smali")
data = p.read_bytes()
needle = b"if-eqz v0, :cond_0"
idx = data.find(needle)
assert idx > 0, "needle not found"
ctx = data[max(0, idx-800):idx]
assert b"tidox_noreproj" in ctx, "context mismatch"
data = data[:idx] + b"if-nez v0, :cond_0" + data[idx+len(needle):]
p.write_bytes(data)
print("reverted to if-nez (reprojection ON) at", idx)
