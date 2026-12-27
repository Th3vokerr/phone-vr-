import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\online\tidox\player\vr360\VrVideoActivity.smali")
data = p.read_bytes()
# work on bytes to survive CRLF: find the if-nez line in the noreproj block
needle = b"if-nez v0, :cond_0"
idx = data.find(needle)
assert idx > 0, "needle not found"
# confirm nearby context contains tidox_noreproj within preceding 800 bytes
ctx = data[max(0, idx-800):idx]
assert b"tidox_noreproj" in ctx, "context mismatch"
data = data[:idx] + b"if-eqz v0, :cond_0" + data[idx+len(needle):]
p.write_bytes(data)
print("patched if-nez -> if-eqz at byte", idx)
