import zipfile, re
z = zipfile.ZipFile(r"C:\Users\Victus\stream-phone\tidox-youtube-stream-mod.apk")
for name in ["classes.dex", "classes2.dex"]:
    d = z.read(name)
    defs = sorted(set(re.findall(rb"Ltidoxmod/[A-Za-z0-9$_]+;", d)))
    print(name, len(d), "tidoxmod descriptors:", defs)
