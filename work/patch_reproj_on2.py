import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\online\tidox\player\vr360\VrVideoActivity.smali")
data = p.read_bytes()
needle = b"if-eqz v0, :cond_0"
idx = -1
start = 0
while True:
    i = data.find(needle, start)
    if i < 0:
        break
    if b"tidox_noreproj" in data[max(0, i-800):i]:
        idx = i
        break
    start = i + len(needle)
assert idx > 0, "noreproj if-eqz not found"
data = data[:idx] + b"if-nez v0, :cond_0" + data[idx+len(needle):]
p.write_bytes(data)
print("reverted to if-nez (reprojection ON) at", idx)
