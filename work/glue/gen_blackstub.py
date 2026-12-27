import base64, pathlib
data = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\black.mp4").read_bytes()
b64 = base64.b64encode(data).decode()
chunks = [b64[i:i+100] for i in range(0, len(b64), 100)]
body = ' +\n        '.join('"' + c + '"' for c in chunks)
src = (
    "package tidoxmod;\n\n"
    "public final class BlackStub {\n"
    "    private BlackStub() {}\n"
    "    private static final String B64 =\n        " + body + ";\n"
    "    public static byte[] data() {\n"
    "        return android.util.Base64.decode(B64, android.util.Base64.DEFAULT);\n"
    "    }\n"
    "}\n"
)
out = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\src\tidoxmod\BlackStub.java")
out.write_text(src)
print("BlackStub.java written, b64 len", len(b64), "chunks", len(chunks))
