import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\apktool-base\smali\com\google\vr\sdk\base\HeadTransform.smali")
data = p.read_bytes()
assert b"<init>" not in data, "constructor already present"
ctor = (
    b"# direct methods\n"
    b".method public constructor <init>()V\n"
    b"    .locals 1\n"
    b"\n"
    b"    invoke-direct {p0}, Ljava/lang/Object;-><init>()V\n"
    b"\n"
    b"    const/16 v0, 0x10\n"
    b"\n"
    b"    new-array v0, v0, [F\n"
    b"\n"
    b"    iput-object v0, p0, Lcom/google/vr/sdk/base/HeadTransform;->headView:[F\n"
    b"\n"
    b"    return-void\n"
    b".end method\n"
    b"\n"
)
marker = b"# virtual methods"
idx = data.find(marker)
assert idx > 0
data = data[:idx] + ctor + data[idx:]
p.write_bytes(data)
print("HeadTransform constructor inserted")
