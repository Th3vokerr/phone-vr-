import re
t = open(r"C:\Users\Victus\stream-phone\work\v12-apktool\AndroidManifest.xml", errors="ignore").read()
for m in re.finditer(r"<intent-filter(.*?)</intent-filter>", t, re.S):
    blk = m.group(1)
    acts = re.findall(r'action android:name="([^"]+)"', blk)
    cats = re.findall(r'category android:name="([^"]+)"', blk)
    datas = re.findall(r"<data ([^/>]+)", blk)
    print("ACT:", acts)
    print("CAT:", cats)
    print("DATA:", datas)
    print("---")
# which activity precedes each filter: crude - print activity names in order with filter counts
for m in re.finditer(r'<activity[^>]*android:name="([^"]+)"[^>]*>(.*?)</activity>', t, re.S):
    name, body = m.group(1), m.group(2)
    if "<intent-filter" in body:
        print("ACTIVITY-FILTERS:", name, body.count("<intent-filter"))
for m in re.finditer(r'<activity[^>]*android:name="([^"]+)"[^>]*?(/?)>', t):
    print("ACT-DECL:", m.group(1), "selfclose" if m.group(2) == "/" else "")
