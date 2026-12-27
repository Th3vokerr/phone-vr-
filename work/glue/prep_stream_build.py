import pathlib, shutil, re
base = pathlib.Path(r"C:\Users\Victus\stream-phone\work\v12-apktool")
# backup old tidoxmod smali (replaced by injected classes2.dex)
src = base / "smali_classes2" / "tidoxmod"
bak = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\smali-old-backup")
if src.exists():
    bak.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        shutil.copy2(f, bak / f.name)
    shutil.rmtree(src)
    print("moved tidoxmod smali to backup, files:", len(list(bak.iterdir())))
else:
    print("no tidoxmod smali present")
# bump versionCode 2000 -> 2001
y = base / "apktool.yml"
t = y.read_text()
m = re.search(r"versionCode: (\d+)", t)
print("old versionCode:", m.group(1) if m else None)
t2 = re.sub(r"versionCode: 2000", "versionCode: 2001", t)
y.write_text(t2)
print("new versionCode: 2001" if "versionCode: 2001" in y.read_text() else "BUMP FAILED")
# verify native libs
libs = list((base / "lib").rglob("*.so"))
print("native libs:", len(libs), "bytes:", sum(f.stat().st_size for f in libs))
# verify hook still present
tw1 = (base / "smali" / "tw1.smali").read_text(errors="ignore")
print("tw1 hook present:", "Ltidoxmod/Resolver;->maybeResolve" in tw1)
