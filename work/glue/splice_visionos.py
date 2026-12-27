import pathlib
p = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\src\tidoxmod\Resolver.java")
t = p.read_text()
snippet = pathlib.Path(r"C:\Users\Victus\stream-phone\work\glue\visionos_snippet.txt").read_text()

old_sig = "    private static Result resolveInnertube(String videoId) throws Exception {"
assert old_sig in t
# 1) insert snippet methods before resolveInnertube
t = t.replace(old_sig, snippet + "\n" + old_sig, 1)
# 2) change signature to include Context
t = t.replace(old_sig, "    private static Result resolveInnertube(Context ctx, String videoId) throws Exception {", 1)
# 3) at start of resolveInnertube body, try VISIONOS first. Body starts with ClientSpec[] specs
anchor = "        ClientSpec[] specs = new ClientSpec[]{"
assert anchor in t
prelude = """        try {
            Result vr = tryVisionOs(ctx, videoId);
            if (vr != null && vr.url != null) {
                return vr;
            }
        } catch (Exception e) {
            Log.e(TAG, "VISIONOS failed: " + e.getMessage());
        }
"""
t = t.replace(anchor, prelude + anchor, 1)
# 4) call site
old_call = "Result r = resolveInnertube(videoId);"
assert old_call in t
t = t.replace(old_call, "Result r = resolveInnertube(ctx, videoId);", 1)
p.write_text(t)
print("spliced visionos ok, len", len(t))
