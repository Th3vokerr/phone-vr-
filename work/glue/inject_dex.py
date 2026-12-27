import zipfile, pathlib
src_apk = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\unsigned-stream.apk")
dex = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\dexout-stream2\classes.dex").read_bytes()
out_apk = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\unsigned-stream-dex.apk")
zin = zipfile.ZipFile(src_apk)
print("unsigned dexes:", [(n, zin.getinfo(n).file_size) for n in zin.namelist() if n.endswith(".dex")])
with zipfile.ZipFile(out_apk, "w") as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "classes2.dex":
            data = dex
            ct = zipfile.ZIP_DEFLATED
        else:
            ct = item.compress_type
        zout.writestr(item, data, compress_type=ct)
    if "classes2.dex" not in zin.namelist():
        zout.writestr("classes2.dex", dex, compress_type=zipfile.ZIP_DEFLATED)
        print("classes2.dex was missing, added")
zin.close()
z = zipfile.ZipFile(out_apk)
print("final dexes:", [(n, z.getinfo(n).file_size) for n in z.namelist() if n.endswith(".dex")])
print("libs:", [n for n in z.namelist() if n.startswith("lib/")])
print("size:", out_apk.stat().st_size)
