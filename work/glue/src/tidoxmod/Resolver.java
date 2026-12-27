package tidoxmod;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Random;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Tidox mod glue: resolves YouTube watch URLs to a streamable URL
 * (DASH manifest or progressive MP4) and replays it through the
 * app's own player singleton (kz1.f(q81)) so all existing VR/mono
 * rendering, UI and projection handling is reused unchanged.
 *
 * Entry point is called from a smali patch at the start of
 * kz1.f(Lq81;)V. Class/field/method names of the obfuscated app
 * ("kz1", "q81", fields "b"/"h"/"a", methods "c"/"f"/"a") are
 * accessed reflectively - they are specific to Tidox 1.1.1.
 */
public final class Resolver {

    private static final String TAG = "TidoxMod";

    private static volatile String resolvingId = null;
    private static volatile long loadSeq = 0;

    private Resolver() {
    }

    /* ---------------- smali entry point ---------------- */

    /** @return true if the load was intercepted (YouTube URL). */
    public static boolean maybeResolve(Object kz1Obj, Object q81Obj) {
        try {
            if (kz1Obj == null || q81Obj == null) {
                return false;
            }
            Field fUri = q81Obj.getClass().getField("b");
            Object uriObj = fUri.get(q81Obj);
            if (uriObj == null) {
                return false;
            }
            String urlStr = String.valueOf(uriObj);
            if (isStreamUrl(urlStr)) {
                return handleStream(kz1Obj, urlStr);
            }
            StreamReceiver.stop();
            String videoId = extractVideoId(urlStr);
            if (videoId == null) {
                return false;
            }
            if (videoId.equals(resolvingId)) {
                Log.i(TAG, "already resolving " + videoId + ", swallowing duplicate load");
                return true;
            }
            Context ctx = null;
            try {
                Field fCtx = kz1Obj.getClass().getField("a");
                Object c = fCtx.get(kz1Obj);
                if (c instanceof Context) {
                    ctx = (Context) c;
                }
            } catch (Throwable ignored) {
            }
            if (ctx == null) {
                return false;
            }
            //remember what is currently loaded so a late completion
            //does not hijack a newer user selection
            String startCurrentUri = null;
            try {
                Field fCur = kz1Obj.getClass().getField("h");
                Object cur = fCur.get(kz1Obj);
                if (cur != null) {
                    Object curUri = cur.getClass().getField("b").get(cur);
                    if (curUri != null) {
                        startCurrentUri = String.valueOf(curUri);
                    }
                }
            } catch (Throwable ignored) {
            }
            resolvingId = videoId;
            final long mySeq = ++loadSeq;
            final Context appCtx = ctx.getApplicationContext();
            final Object kz1 = kz1Obj;
            final String origUrl = urlStr;
            final String startUri = startCurrentUri;
            final String vid = videoId;
            Thread t = new Thread(new Runnable() {
                public void run() {
                    Result res = null;
                    String error = null;
                    try {
                        res = resolve(appCtx, vid);
                    } catch (Throwable e) {
                        error = String.valueOf(e);
                    }
                    resolvingId = null;
                    final Result finalRes = res;
                    final String finalErr = error;
                    new Handler(Looper.getMainLooper()).post(new Runnable() {
                        public void run() {
                            applyResult(kz1, origUrl, startUri, vid, mySeq, finalRes, finalErr, appCtx);
                        }
                    });
                }
            }, "tidoxmod-resolve");
            t.start();
            Log.i(TAG, "resolving youtube id=" + videoId);
            return true;
        } catch (Throwable e) {
            Log.e(TAG, "maybeResolve failed, falling through", e);
            resolvingId = null;
            return false;
        }
    }

    private static boolean isStreamUrl(String u) {
        if (u == null) return false;
        String s = u.trim().toLowerCase(java.util.Locale.US);
        return s.startsWith("tidox-stream://")
                || s.startsWith("http://127.0.0.1:")
                || s.startsWith("http://localhost:");
    }

    private static int queryInt(String url, String key, int def) {
        try {
            int i = url.indexOf(key + "=");
            if (i < 0) return def;
            int j = i + key.length() + 1;
            int k = j;
            while (k < url.length() && Character.isDigit(url.charAt(k))) k++;
            if (k > j) return Integer.parseInt(url.substring(j, k));
        } catch (Throwable ignored) {
        }
        return def;
    }

    private static boolean handleStream(Object kz1Obj, String urlStr) {
        try {
            int port = 5000;
            try {
                int a = urlStr.indexOf("://");
                int c = a >= 0 ? urlStr.indexOf(':', a + 3) : -1;
                if (c > 0) {
                    int s = c + 1;
                    int e = s;
                    while (e < urlStr.length() && Character.isDigit(urlStr.charAt(e))) e++;
                    if (e > s) port = Integer.parseInt(urlStr.substring(s, e));
                }
            } catch (Throwable ignored) {
            }
            port = queryInt(urlStr, "port", port);
            int w = queryInt(urlStr, "w", 1920);
            int h = queryInt(urlStr, "h", 1080);
            int fps = queryInt(urlStr, "fps", 60);
            Context ctx = null;
            try {
                Object c = kz1Obj.getClass().getField("a").get(kz1Obj);
                if (c instanceof Context) ctx = (Context) c;
            } catch (Throwable ignored) {
            }
            if (ctx == null) return false;
            Context appCtx = ctx.getApplicationContext();
            java.io.File cache = new java.io.File(appCtx.getCacheDir(), "black.mp4");
            java.io.FileOutputStream fos = new java.io.FileOutputStream(cache);
            fos.write(BlackStub.data());
            fos.close();
            Class<?> v51Cls = Class.forName("v51");
            Method factory = v51Cls.getMethod("a", String.class, String.class, String.class, String.class);
            Object item = factory.invoke(null, "file://" + cache.getAbsolutePath(), "PC Stream", null, "flat_mono");
            Method load = kz1Obj.getClass().getMethod("e", v51Cls);
            load.invoke(kz1Obj, item);
            StreamReceiver.start(appCtx, kz1Obj, port, w, h, fps);
            Log.i(TAG, "stream mode port=" + port + " " + w + "x" + h + "@" + fps);
            return true;
        } catch (Throwable e) {
            Log.e(TAG, "handleStream failed", e);
            return false;
        }
    }

    private static void applyResult(Object kz1, String origUrl, String startUri, String vid,
                                    long mySeq, Result res, String err, Context ctx) {
        try {
            if (mySeq != loadSeq) {
                Log.i(TAG, "stale resolve for " + vid + ", ignoring");
                return;
            }
            // if user meanwhile opened something else, do not hijack
            try {
                Object cur = kz1.getClass().getField("h").get(kz1);
                if (cur != null) {
                    Object curUri = cur.getClass().getField("b").get(cur);
                    String curStr = curUri == null ? null : String.valueOf(curUri);
                    if (startUri != null && curStr != null && !curStr.equals(startUri)
                            && !curStr.equals(origUrl)) {
                        Log.i(TAG, "user moved to another item meanwhile, ignoring resolve");
                        return;
                    }
                }
            } catch (Throwable ignored) {
            }
            if (res == null || res.url == null) {
                Log.e(TAG, "resolve failed for " + vid + ": " + err);
                Toast.makeText(ctx, "YouTube resolve failed" + (err != null ? ": " + truncate(err, 120) : ""), Toast.LENGTH_LONG).show();
                return;
            }
            String title = res.title;
            if (title == null || title.length() == 0) {
                try {
                    // keep the title the app derived from the watch URL
                    Uri u = Uri.parse(origUrl);
                    String seg = u.getLastPathSegment();
                    title = seg != null ? seg : origUrl;
                } catch (Throwable ignored) {
                    title = origUrl;
                }
            }
            String projection = res.projection != null ? res.projection : "flat_mono";
            // q81.a(url, title, subtitle, projection) -> kind=3 (stream)
            Class<?> q81Cls = Class.forName("v51");
            Method m = q81Cls.getMethod("a", String.class, String.class, String.class, String.class);
            Object newItem = m.invoke(null, res.url, title, null, projection);
            Method load = kz1.getClass().getMethod("e", q81Cls);
            load.invoke(kz1, newItem);
            Log.i(TAG, "loaded resolved url for " + vid + " proj=" + projection);
        } catch (Throwable e) {
            Log.e(TAG, "applyResult failed", e);
            try {
                Toast.makeText(ctx, "YouTube playback failed: " + truncate(String.valueOf(e), 120), Toast.LENGTH_LONG).show();
            } catch (Throwable ignored) {
            }
        }
    }

    /* ---------------- resolution strategies ---------------- */

    private static final class Result {
        String url;
        String title;
        String projection;
    }

    private static Result resolve(Context ctx, String videoId) throws Exception {
        Exception last = null;

        // 1) companion server (yt-dlp on LAN/PC), if configured in Settings
        String companion = companionUrl(ctx);
        if (companion != null) {
            try {
                Result r = resolveCompanion(companion, videoId);
                if (r != null && r.url != null) {
                    Log.i(TAG, "resolved via companion");
                    return r;
                }
            } catch (Exception e) {
                last = e;
                Log.e(TAG, "companion resolve failed, trying on-device", e);
            }
        }

        // 2) on-device YouTube InnerTube (ANDROID_VR client)
        try {
            Result r = resolveInnertube(ctx, videoId);
            if (r != null && r.url != null) {
                Log.i(TAG, "resolved via innertube");
                return r;
            }
        } catch (Exception e) {
            last = e;
            Log.e(TAG, "innertube resolve failed, trying piped", e);
        }

        // 3) public Piped instances (best effort)
        String[] instances = new String[]{
                "https://pipedapi.kavin.rocks",
                "https://api.piped.private.coffee",
                "https://pipedapi.adminforge.de",
                "https://pipedapi.leptons.xyz"
        };
        for (int i = 0; i < instances.length; i++) {
            try {
                Result r = resolvePiped(instances[i], videoId);
                if (r != null && r.url != null) {
                    Log.i(TAG, "resolved via piped " + instances[i]);
                    return r;
                }
            } catch (Exception e) {
                last = e;
                Log.e(TAG, "piped failed " + instances[i], e);
            }
        }
        if (last != null) {
            throw last;
        }
        throw new Exception("no resolver succeeded");
    }

    private static String companionUrl(Context ctx) {
        try {
            SharedPreferences p = android.preference.PreferenceManager.getDefaultSharedPreferences(ctx);
            String v = p.getString("youtube_resolver_url", "");
            if (v != null) {
                v = v.trim();
                while (v.endsWith("/")) {
                    v = v.substring(0, v.length() - 1);
                }
                if (v.length() > 0) {
                    return v;
                }
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private static Result resolveCompanion(String base, String videoId) throws Exception {
        String endpoint;
        if (base.contains("/resolve")) {
            endpoint = base + (base.contains("?") ? "&" : "?") + "id=" + videoId;
        } else {
            endpoint = base + "/resolve?id=" + videoId;
        }
        String body = httpGet(endpoint, 20000, null);
        if (body == null) {
            return null;
        }
        String t = body.trim();
        Result r = new Result();
        r.projection = "flat_mono";
        if (t.startsWith("http://") || t.startsWith("https://")) {
            // plain-text mode: first line is the stream url
            int nl = t.indexOf('\n');
            r.url = (nl >= 0 ? t.substring(0, nl) : t).trim();
            return r;
        }
        JSONObject o = new JSONObject(t);
        String u = optStr(o, "dash_url");
        if (u == null) u = optStr(o, "url");
        if (u == null) u = optStr(o, "stream_url");
        if (u == null) u = optStr(o, "mpd_url");
        if (u != null && u.startsWith("/")) {
            try {
                URL bu = new URL(base);
                u = bu.getProtocol() + "://" + bu.getAuthority() + u;
            } catch (Throwable ignored) {
            }
        }
        r.url = u;
        r.title = optStr(o, "title");
        String proj = optStr(o, "projection");
        if (proj != null && proj.length() > 0) {
            r.projection = proj;
        }
        return r;
    }

    private static final class ClientSpec {
        String name;
        String id;
        String version;
        String ua;
        String extra;

        ClientSpec(String n, String i, String v, String ua, String ex) {
            name = n;
            id = i;
            version = v;
            this.ua = ua;
            extra = ex;
        }
    }


    private static String visionOsContextJson(String visitorData) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\"context\":{\"client\":{");
        sb.append("\"clientName\":\"VISIONOS\",\"clientVersion\":\"1.04\",\"clientScreen\":\"WATCH\",\"platform\":\"MOBILE\"");
        if (visitorData != null && visitorData.length() > 0) {
            sb.append(",\"visitorData\":\"").append(visitorData).append("\"");
        }
        sb.append(",\"deviceMake\":\"Apple\",\"deviceModel\":\"RealityDevice17,1\",\"osName\":\"visionOS\",\"osVersion\":\"26.6.0.23O770\"");
        sb.append(",\"hl\":\"en\",\"gl\":\"US\",\"utcOffsetMinutes\":0}");
        sb.append(",\"request\":{\"internalExperimentFlags\":[],\"useSsl\":true}");
        sb.append(",\"user\":{\"lockedSafetyMode\":false}}}");
        return sb.toString();
    }

    private static Result tryVisionOs(Context ctx, String videoId) throws Exception {
        String ua = "com.google.visionos.youtube/1.04(RealityDevice17,1; U; CPU visionOS 26_6_0 like Mac OS X; US)";
        java.util.Map<String, String> hdrs = new java.util.HashMap<String, String>();
        hdrs.put("User-Agent", ua);
        hdrs.put("X-Goog-Api-Format-Version", "2");
        hdrs.put("Content-Type", "application/json");

        // 1) visitorData (required for valid player responses in 2026)
        String visitorResp;
        try {
            visitorResp = httpPost("https://www.youtube.com/youtubei/v1/visitor_id?prettyPrint=false",
                    visionOsContextJson(null), 20000, hdrs);
        } catch (Exception e) {
            Log.e(TAG, "VISIONOS visitor_id step failed", e);
            throw e;
        }
        String visitorData = null;
        try {
            JSONObject vo = new JSONObject(visitorResp);
            JSONObject rc = vo.optJSONObject("responseContext");
            if (rc != null) visitorData = rc.optString("visitorData", null);
        } catch (Throwable ignored) {
        }
        if (visitorData == null) {
            visitorData = jsonStringFieldAfter(visitorResp, "\"responseContext\"", "\"visitorData\"");
        }
        Log.i(TAG, "VISIONOS visitorData acquired: " + (visitorData != null && visitorData.length() > 0));

        // 2) player request via googleapis endpoint, top-level cpn
        String cpn = randomNonce(16);
        String cj = visionOsContextJson(visitorData);
        // strip final root '}' then append top-level player fields and re-close
        String body = cj.substring(0, cj.length() - 1)
                + ",\"videoId\":\"" + videoId + "\",\"cpn\":\"" + cpn + "\""
                + ",\"contentCheckOk\":true,\"racyCheckOk\":true}";
        String tParam = randomNonce(12);
        String endpoint = "https://youtubei.googleapis.com/youtubei/v1/player?prettyPrint=false&t=" + tParam + "&id=" + videoId;
        String resp = httpPost(endpoint, body, 20000, hdrs);
        if (resp == null) {
            return null;
        }
        Result r = new Result();
        r.projection = "flat_mono";
        r.title = jsonStringField(resp, "\"videoDetails\"", "\"title\"");
        String status = jsonStringFieldAfter(resp, "\"playabilityStatus\"", "\"status\"");
        String reason = jsonStringFieldAfter(resp, "\"playabilityStatus\"", "\"reason\"");
        Log.i(TAG, "VISIONOS status=" + status + " reason=" + reason);

        String dash = jsonStringFieldAfter(resp, "\"streamingData\"", "\"dashManifestUrl\"");
        if (dash != null && dash.length() > 0) {
            r.url = unescapeJson(dash);
            return r;
        }
        JSONObject root = new JSONObject(resp);
        JSONObject sd = root.optJSONObject("streamingData");
        if (sd == null) {
            if (reason != null && reason.length() > 0) throw new Exception(reason);
            return null;
        }
        // muxed formats first
        JSONArray fmts = sd.optJSONArray("formats");
        if (fmts != null) {
            String bestUrl = null;
            int bestH = -1;
            for (int i = 0; i < fmts.length(); i++) {
                JSONObject f = fmts.optJSONObject(i);
                if (f == null) continue;
                String fu = f.optString("url", null);
                if (fu == null || fu.length() == 0) continue;
                int h = f.optInt("height", 0);
                if (h > bestH && h <= 1080) { bestH = h; bestUrl = fu; }
            }
            Log.i(TAG, "VISIONOS muxed count=" + fmts.length() + " bestH=" + bestH);
            if (bestUrl != null) {
                r.url = bestUrl;
                return r;
            }
        }
        // adaptive: build a local DASH manifest from best video+audio
        JSONArray adap = sd.optJSONArray("adaptiveFormats");
        Log.i(TAG, "VISIONOS adaptive count=" + (adap == null ? 0 : adap.length()));
        if (adap != null && adap.length() > 0 && ctx != null) {
            JSONObject bestV = null;
            int bestVScore = -1;
            java.util.ArrayList<JSONObject> audios = new java.util.ArrayList<JSONObject>();
            for (int i = 0; i < adap.length(); i++) {
                JSONObject f = adap.optJSONObject(i);
                if (f == null) continue;
                String fu = f.optString("url", null);
                if (fu == null || fu.length() == 0) continue;
                if (f.optJSONObject("initRange") == null || f.optJSONObject("indexRange") == null) continue;
                String mime = f.optString("mimeType", "");
                int h = f.optInt("height", 0);
                int br = f.optInt("bitrate", 0);
                if (mime.startsWith("video")) {
                    int score = h * 1000 + br / 1000;
                    if (mime.contains("mp4") && h <= 1080 && h > 0) score += 10000000;
                    if (score > bestVScore) { bestVScore = score; bestV = f; }
                } else if (mime.startsWith("audio")) {
                    audios.add(f);
                }
            }
            // dedupe audio by language+codec (keep highest bitrate), sort device language first
            {
                java.util.HashMap<String, JSONObject> byLang = new java.util.HashMap<String, JSONObject>();
                for (int i = 0; i < audios.size(); i++) {
                    JSONObject f = audios.get(i);
                    String key = audioLang(f) + "|" + codecOf(f);
                    JSONObject prev = byLang.get(key);
                    if (prev == null || f.optInt("bitrate", 0) > prev.optInt("bitrate", 0)) {
                        byLang.put(key, f);
                    }
                }
                audios.clear();
                audios.addAll(byLang.values());
                final String devLang = java.util.Locale.getDefault().getLanguage();
                java.util.Collections.sort(audios, new java.util.Comparator<JSONObject>() {
                    public int compare(JSONObject x, JSONObject y) {
                        return Integer.valueOf(audioScore(y, devLang)).compareTo(Integer.valueOf(audioScore(x, devLang)));
                    }
                });
                while (audios.size() > 6) {
                    audios.remove(audios.size() - 1);
                }
            }
            if (bestV != null && !audios.isEmpty()) {
                long durSec = 0;
                try {
                    JSONObject vd = root.optJSONObject("videoDetails");
                    if (vd != null) durSec = vd.optLong("lengthSeconds", 0);
                } catch (Throwable ignored) {
                }
                String mpd = buildDashManifest(bestV, audios, durSec);
                java.io.File cache = new java.io.File(ctx.getCacheDir(), "yt_" + videoId + ".mpd");
                java.io.FileOutputStream fos = new java.io.FileOutputStream(cache);
                fos.write(mpd.getBytes("UTF-8"));
                fos.close();
                Log.i(TAG, "VISIONOS adaptive picked v=" + bestV.optInt("itag") + " audios=" + audios.size()
                        + " defaultLang=" + audioLang(audios.get(0))
                        + " wrote " + cache.getAbsolutePath());
                r.url = "file://" + cache.getAbsolutePath();
                return r;
            }
        }
        if (reason != null && reason.length() > 0 && !"OK".equals(status)) {
            throw new Exception(reason);
        }
        return null;
    }

    private static void debugFetchInit(JSONObject f, String visionUa) {
        try {
            String fu = f.optString("url", "");
            String range = rangeStr(f, "initRange");
            Log.i(TAG, "DBG itag=" + f.optInt("itag") + " initRange=" + range
                    + " indexRange=" + rangeStr(f, "indexRange")
                    + " urlHasVisionos=" + fu.contains("VISIONOS") + " urlLen=" + fu.length());
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(fu).openConnection();
                c.setRequestProperty("User-Agent", "TidoxPlayer360/1.1 (Android)");
                c.setRequestProperty("Range", "bytes=" + range);
                c.setConnectTimeout(15000);
                c.setReadTimeout(15000);
                int code = c.getResponseCode();
                java.io.InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
                byte[] buf = new byte[16];
                int n = in == null ? -1 : in.read(buf);
                String box = n >= 8 ? new String(buf, 4, 4, "US-ASCII") : "?";
                Log.i(TAG, "DBG GET init itag=" + f.optInt("itag") + " code=" + code + " firstBytes=" + n
                        + " box=" + box + " ctype=" + c.getHeaderField("Content-Type")
                        + " clen=" + c.getHeaderField("Content-Length"));
                c.disconnect();
            } catch (Throwable e) {
                Log.e(TAG, "DBG GET init failed itag=" + f.optInt("itag"), e);
            }
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(fu).openConnection();
                c.setRequestProperty("User-Agent", "TidoxPlayer360/1.1 (Android)");
                c.setRequestProperty("Range", "bytes=" + rangeStr(f, "indexRange"));
                c.setConnectTimeout(15000);
                c.setReadTimeout(15000);
                int code = c.getResponseCode();
                java.io.InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
                byte[] buf = new byte[16];
                int n = in == null ? -1 : in.read(buf);
                String box = n >= 8 ? new String(buf, 4, 4, "US-ASCII") : "?";
                Log.i(TAG, "DBG GET index itag=" + f.optInt("itag") + " code=" + code + " firstBytes=" + n
                        + " box=" + box + " ctype=" + c.getHeaderField("Content-Type")
                        + " clen=" + c.getHeaderField("Content-Length"));
                c.disconnect();
            } catch (Throwable e) {
                Log.e(TAG, "DBG GET index failed itag=" + f.optInt("itag"), e);
            }
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(fu + "&rn=0").openConnection();
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setRequestProperty("User-Agent", visionUa);
                c.setConnectTimeout(15000);
                c.setReadTimeout(15000);
                java.io.OutputStream os = c.getOutputStream();
                os.write(new byte[0]);
                os.close();
                int code = c.getResponseCode();
                java.io.InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
                byte[] buf = new byte[16];
                int n = in == null ? -1 : in.read(buf);
                String box = n >= 8 ? new String(buf, 4, 4, "US-ASCII") : "?";
                Log.i(TAG, "DBG POST init itag=" + f.optInt("itag") + " code=" + code + " firstBytes=" + n
                        + " box=" + box + " ctype=" + c.getHeaderField("Content-Type")
                        + " clen=" + c.getHeaderField("Content-Length"));
                c.disconnect();
            } catch (Throwable e) {
                Log.e(TAG, "DBG POST init failed itag=" + f.optInt("itag"), e);
            }
        } catch (Throwable ignored) {
        }
    }

    private static String xmlEscape(String s) {
        if (s == null) return "";
        return s.replace("&", "&amp;").replace("\"", "&quot;").replace("<", "&lt;").replace(">", "&gt;");
    }

    private static String rangeStr(JSONObject f, String key) {
        JSONObject r = f.optJSONObject(key);
        if (r == null) return "0-0";
        return r.optInt("start", 0) + "-" + r.optInt("end", 0);
    }

    private static String codecOf(JSONObject f) {
        String mime = f.optString("mimeType", "");
        int i = mime.indexOf("codecs=\"");
        if (i >= 0) {
            int j = mime.indexOf('\"', i + 8);
            if (j > i) return mime.substring(i + 8, j);
        }
        return mime.contains("mp4") ? "" : "";
    }

    private static String audioLang(JSONObject f) {
        String lang = f.optString("language", "");
        if (lang == null || lang.length() == 0) {
            JSONObject at = f.optJSONObject("audioTrack");
            if (at != null) {
                String aid = at.optString("id", "");
                int dot = aid.indexOf('.');
                lang = dot > 0 ? aid.substring(0, dot) : aid;
            }
        }
        if (lang == null) return "";
        lang = lang.trim().toLowerCase(java.util.Locale.US);
        int dash = lang.indexOf('-');
        return dash > 0 ? lang.substring(0, dash) : lang;
    }

    private static int audioScore(JSONObject f, String devLang) {
        int score = f.optInt("bitrate", 0);
        String mime = f.optString("mimeType", "");
        if (mime.contains("mp4")) score += 10000000;
        String lang = audioLang(f);
        if (devLang != null && devLang.length() > 0 && lang.startsWith(devLang)) score += 100000000;
        JSONObject at = f.optJSONObject("audioTrack");
        if (at != null && at.optBoolean("audioIsDefault", false)) score += 50000000;
        if (f.optBoolean("isDefault", false)) score += 50000000;
        return score;
    }

    private static long fetchSidxTimescale(JSONObject f) {
        try {
            String fu = f.optString("url", "");
            if (fu.length() == 0) return 0;
            String range = rangeStr(f, "indexRange");
            HttpURLConnection c = (HttpURLConnection) new URL(fu).openConnection();
            c.setRequestProperty("User-Agent", "TidoxPlayer360/1.1 (Android)");
            c.setRequestProperty("Range", "bytes=" + range);
            c.setConnectTimeout(15000);
            c.setReadTimeout(15000);
            int code = c.getResponseCode();
            if (code < 200 || code >= 300) {
                c.disconnect();
                return 0;
            }
            java.io.InputStream in = c.getInputStream();
            byte[] buf = new byte[24];
            int off = 0;
            while (off < 24) {
                int r = in.read(buf, off, 24 - off);
                if (r < 0) break;
                off += r;
            }
            c.disconnect();
            if (off < 20) return 0;
            String box = new String(buf, 4, 4, "US-ASCII");
            if (!"sidx".equals(box)) return 0;
            long ts = ((buf[16] & 0xffL) << 24) | ((buf[17] & 0xffL) << 16) | ((buf[18] & 0xffL) << 8) | (buf[19] & 0xffL);
            Log.i(TAG, "sidx timescale itag=" + f.optInt("itag") + " ts=" + ts);
            return ts;
        } catch (Throwable e) {
            return 0;
        }
    }

    private static String buildDashManifest(JSONObject video, java.util.List<JSONObject> audios, long durSec) {
        StringBuilder sb = new StringBuilder();
        sb.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
        sb.append("<MPD xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" xmlns=\"urn:mpeg:DASH:schema:MPD:2011\" xsi:schemaLocation=\"urn:mpeg:DASH:schema:MPD:2011 DASH-MPD.xsd\" minBufferTime=\"PT1.500S\" profiles=\"urn:mpeg:dash:profile:isoff-main:2011\" type=\"static\" mediaPresentationDuration=\"PT");
        sb.append(durSec).append(".000S\">\n<Period>\n");
        sb.append(adaptationXml(video, true));
        for (int i = 0; i < audios.size(); i++) {
            sb.append(adaptationXml(audios.get(i), false));
        }
        // (timescale is fetched per-format inside adaptationXml)
        sb.append("</Period>\n</MPD>\n");
        return sb.toString();
    }

    private static String adaptationXml(JSONObject f, boolean isVideo) {
        String mime = f.optString("mimeType", isVideo ? "video/mp4" : "audio/mp4");
        String codec = codecOf(f);
        int bw = f.optInt("bitrate", 1000000);
        int w = f.optInt("width", 0);
        int h = f.optInt("height", 0);
        int fps = f.optInt("fps", 0);
        StringBuilder sb = new StringBuilder();
        sb.append("<AdaptationSet mimeType=\"").append(xmlEscape(mime)).append("\" codecs=\"").append(xmlEscape(codec)).append("\" bandwidth=\"").append(bw).append("\"");
        if (!isVideo) {
            String lang = audioLang(f);
            if (lang.length() > 0) {
                sb.append(" lang=\"").append(xmlEscape(lang)).append("\"");
            }
        }
        if (isVideo && w > 0 && h > 0) {
            sb.append(" width=\"").append(w).append("\" height=\"").append(h).append("\"");
            if (fps > 0) sb.append(" frameRate=\"").append(fps).append("\"");
        }
        sb.append(">\n");
        if (!isVideo) {
            int ch = f.optInt("audioChannels", 2);
            sb.append("<AudioChannelConfiguration schemeIdUri=\"urn:mpeg:dash:23003:3:audio_channel_configuration:2011\" value=\"").append(ch).append("\"/>\n");
        }
        sb.append("<Representation id=\"").append(f.optInt("itag", isVideo ? 1 : 2)).append("\" bandwidth=\"").append(bw).append("\" codecs=\"").append(xmlEscape(codec)).append("\"");
        if (isVideo && w > 0 && h > 0) sb.append(" width=\"").append(w).append("\" height=\"").append(h).append("\"");
        sb.append(">\n");
        sb.append("<BaseURL>").append(xmlEscape(f.optString("url", ""))).append("</BaseURL>\n");
        long ts = fetchSidxTimescale(f);
        sb.append("<SegmentBase");
        if (ts > 0) {
            sb.append(" timescale=\"").append(ts).append("\"");
        }
        sb.append(" indexRange=\"").append(rangeStr(f, "indexRange")).append("\">");
        sb.append("<Initialization range=\"").append(rangeStr(f, "initRange")).append("\"/>");
        sb.append("</SegmentBase></Representation></AdaptationSet>\n");
        return sb.toString();
    }


    private static Result resolveInnertube(Context ctx, String videoId) throws Exception {
        try {
            Result vr = tryVisionOs(ctx, videoId);
            if (vr != null && vr.url != null) {
                return vr;
            }
        } catch (Exception e) {
            Log.e(TAG, "VISIONOS failed: " + e.getMessage());
        }
        ClientSpec[] specs = new ClientSpec[]{
                new ClientSpec("ANDROID_VR", "28", "1.65.10",
                        "com.google.android.apps.youtube.vr.oculus/1.65.10 (Linux; U; Android 12L; en_US; Quest 3)",
                        ",\"deviceMake\":\"Oculus\",\"deviceModel\":\"Quest 3\",\"osName\":\"Android\",\"osVersion\":\"12L\",\"androidSdkVersion\":32,\"platform\":\"MOBILE\""),
                new ClientSpec("TVHTML5", "7", "7.20250205.16.00",
                        "Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/4.0 Chrome/108.0.5359.128 TV Safari/537.36",
                        ",\"deviceMake\":\"Samsung\",\"deviceModel\":\"SmartTV\",\"osName\":\"Tizen\",\"osVersion\":\"6.0\""),
                new ClientSpec("IOS", "5", "19.09.3",
                        "com.google.ios.youtube/19.09.3 (iPhone16,2; U; CPU iPhone OS 17_5_1 like Mac OS X;)",
                        ",\"deviceMake\":\"Apple\",\"deviceModel\":\"iPhone16,2\",\"osName\":\"iPhone\",\"osVersion\":\"17.5.1.22F82\""),
                new ClientSpec("ANDROID", "3", "19.09.37",
                        "com.google.android.youtube/19.09.37 (Linux; U; Android 11) gzip",
                        ",\"androidSdkVersion\":30,\"platform\":\"MOBILE\",\"osName\":\"Android\",\"osVersion\":\"11\""),
                new ClientSpec("TVHTML5_SIMPLY_EMBEDDED_PLAYER", "56", "2.20250205.00.00",
                        "Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/4.0 Chrome/108.0.5359.128 TV Safari/537.36",
                        ",\"deviceMake\":\"Samsung\",\"deviceModel\":\"SmartTV\",\"osName\":\"Tizen\",\"osVersion\":\"6.0\"")
        };
        Exception last = null;
        for (int i = 0; i < specs.length; i++) {
            try {
                Result r = tryInnertubeClient(specs[i], videoId);
                if (r != null && r.url != null) {
                    Log.i(TAG, "innertube success via " + specs[i].name);
                    return r;
                }
                Log.i(TAG, "innertube " + specs[i].name + " returned no usable url");
            } catch (Exception e) {
                last = e;
                Log.e(TAG, "innertube " + specs[i].name + " failed: " + e.getMessage());
            }
        }
        if (last != null) {
            throw last;
        }
        return null;
    }

    private static Result tryInnertubeClient(ClientSpec spec, String videoId) throws Exception {
        String nonce = randomNonce(16);
        String bodyJson = "{\"context\":{\"client\":{"
                + "\"clientName\":\"" + spec.name + "\",\"clientVersion\":\"" + spec.version + "\""
                + spec.extra
                + ",\"hl\":\"en\",\"gl\":\"US\",\"utcOffsetMinutes\":0}},"
                + "\"playbackContext\":{\"contentPlaybackNonce\":\"" + nonce + "\",\"racyCheckOk\":true,\"contentCheckOk\":true},"
                + "\"videoId\":\"" + videoId + "\",\"racyCheckOk\":true,\"contentCheckOk\":true}";
        String endpoint = "https://www.youtube.com/youtubei/v1/player?key=AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8&prettyPrint=false";
        java.util.Map<String, String> hdrs = new java.util.HashMap<String, String>();
        hdrs.put("Content-Type", "application/json");
        hdrs.put("X-YouTube-Client-Name", spec.id);
        hdrs.put("X-YouTube-Client-Version", spec.version);
        hdrs.put("User-Agent", spec.ua);
        String resp = httpPost(endpoint, bodyJson, 20000, hdrs);
        if (resp == null) {
            return null;
        }
        Result r = new Result();
        r.projection = "flat_mono";
        r.title = jsonStringField(resp, "\"videoDetails\"", "\"title\"");

        String status = jsonStringFieldAfter(resp, "\"playabilityStatus\"", "\"status\"");
        String reason = jsonStringFieldAfter(resp, "\"playabilityStatus\"", "\"reason\"");
        Log.i(TAG, "client " + spec.name + " status=" + status + " reason=" + reason);

        // preferred: YouTube's own DASH manifest (audio+video adaptive)
        String dash = jsonStringFieldAfter(resp, "\"streamingData\"", "\"dashManifestUrl\"");
        if (dash != null && dash.length() > 0) {
            r.url = unescapeJson(dash);
            return r;
        }
        // fallback: best muxed progressive format with a plain url
        try {
            JSONObject root = new JSONObject(resp);
            JSONObject sd = root.optJSONObject("streamingData");
            if (sd != null) {
                JSONArray fmts = sd.optJSONArray("formats");
                JSONArray adap = sd.optJSONArray("adaptiveFormats");
                Log.i(TAG, "client " + spec.name + " formats="
                        + (fmts == null ? 0 : fmts.length())
                        + " adaptive=" + (adap == null ? 0 : adap.length()));
                if (fmts != null) {
                    String bestUrl = null;
                    int bestH = -1;
                    int plainUrls = 0;
                    for (int i = 0; i < fmts.length(); i++) {
                        JSONObject f = fmts.optJSONObject(i);
                        if (f == null) continue;
                        String fu = f.optString("url", null);
                        if (fu == null || fu.length() == 0) continue; // ciphered
                        plainUrls++;
                        int h = f.optInt("height", 0);
                        if (h > bestH && h <= 1080) {
                            bestH = h;
                            bestUrl = fu;
                        }
                    }
                    Log.i(TAG, "client " + spec.name + " muxed plain urls=" + plainUrls + " bestH=" + bestH);
                    if (bestUrl != null) {
                        r.url = bestUrl;
                        return r;
                    }
                }
            }
        } catch (Exception e) {
            Log.e(TAG, "client " + spec.name + " parse failed: " + e.getMessage());
        }
        if (reason != null && reason.length() > 0 && !"OK".equals(status)) {
            throw new Exception(reason);
        }
        return null;
    }

    private static Result resolvePiped(String instance, String videoId) throws Exception {
        String body = httpGet(instance + "/streams/" + videoId, 12000, null);
        if (body == null) {
            return null;
        }
        JSONObject o = new JSONObject(body);
        Result r = new Result();
        r.projection = "flat_mono";
        r.title = optStr(o, "title");
        String dash = optStr(o, "dash");
        if (dash != null && dash.length() > 0 && !"null".equals(dash)) {
            r.url = dash;
            return r;
        }
        JSONArray vs = o.optJSONArray("videoStreams");
        if (vs != null) {
            String best = null;
            int bestH = -1;
            for (int i = 0; i < vs.length(); i++) {
                JSONObject s = vs.optJSONObject(i);
                if (s == null) continue;
                if (s.optBoolean("videoOnly", false)) continue;
                int h = s.optInt("height", 0);
                String u = s.optString("url", null);
                if (u != null && h > bestH && h <= 1080) {
                    bestH = h;
                    best = u;
                }
            }
            r.url = best;
        }
        return r;
    }

    /* ---------------- http helpers ---------------- */

    private static String httpGet(String url, int timeoutMs, java.util.Map<String, String> hdrs) throws Exception {
        HttpURLConnection c = open(url, timeoutMs, hdrs);
        try {
            int code = c.getResponseCode();
            java.io.InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
            if (in == null) {
                throw new Exception("HTTP " + code + " for " + url);
            }
            String body = readAll(in);
            if (code < 200 || code >= 300) {
                throw new Exception("HTTP " + code + ": " + truncate(body, 160));
            }
            return body;
        } finally {
            c.disconnect();
        }
    }

    private static String httpPost(String url, String jsonBody, int timeoutMs, java.util.Map<String, String> hdrs) throws Exception {
        HttpURLConnection c = open(url, timeoutMs, hdrs);
        try {
            c.setRequestMethod("POST");
            c.setDoOutput(true);
            OutputStream os = c.getOutputStream();
            os.write(jsonBody.getBytes("UTF-8"));
            os.close();
            int code = c.getResponseCode();
            java.io.InputStream in = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
            if (in == null) {
                throw new Exception("HTTP " + code + " for " + url);
            }
            String body = readAll(in);
            if (code < 200 || code >= 300) {
                throw new Exception("HTTP " + code + ": " + truncate(body, 160));
            }
            return body;
        } finally {
            c.disconnect();
        }
    }

    private static HttpURLConnection open(String url, int timeoutMs, java.util.Map<String, String> hdrs) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(timeoutMs);
        c.setReadTimeout(timeoutMs);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("Accept", "application/json, text/plain, */*");
        c.setRequestProperty("Accept-Language", "en-US,en;q=0.9");
        if (hdrs != null) {
            java.util.Iterator<java.util.Map.Entry<String, String>> it = hdrs.entrySet().iterator();
            while (it.hasNext()) {
                java.util.Map.Entry<String, String> e = it.next();
                c.setRequestProperty(e.getKey(), e.getValue());
            }
        } else {
            c.setRequestProperty("User-Agent", "TidoxMod/1.0 (Android)");
        }
        return c;
    }

    private static String readAll(java.io.InputStream in) throws Exception {
        BufferedReader br = new BufferedReader(new InputStreamReader(in, "UTF-8"));
        StringBuilder sb = new StringBuilder();
        char[] buf = new char[8192];
        int n;
        while ((n = br.read(buf)) >= 0) {
            sb.append(buf, 0, n);
        }
        br.close();
        return sb.toString();
    }

    /* ---------------- url / json helpers ---------------- */

    public static String extractVideoId(String urlStr) {
        if (urlStr == null) {
            return null;
        }
        String host = null;
        String path = "";
        String query = "";
        try {
            Uri u = Uri.parse(urlStr.trim());
            host = u.getHost();
            if (u.getPath() != null) path = u.getPath();
            if (u.getQuery() != null) query = u.getQuery();
        } catch (Throwable ignored) {
            return null;
        }
        if (host == null) {
            return null;
        }
        host = host.toLowerCase();
        boolean yt = host.endsWith("youtube.com") || host.equals("youtu.be")
                || host.endsWith("youtube-nocookie.com");
        if (!yt) {
            return null;
        }
        if (host.equals("youtu.be")) {
            String id = path.startsWith("/") ? path.substring(1) : path;
            int slash = id.indexOf('/');
            if (slash >= 0) id = id.substring(0, slash);
            return validId(id) ? id : null;
        }
        // watch?v=ID
        Matcher m = Pattern.compile("(?:^|[?&])v=([A-Za-z0-9_-]{6,20})").matcher(query);
        if (m.find()) {
            return m.group(1);
        }
        // /shorts/ID /live/ID /embed/ID /v/ID /clip/ID(not a vid) etc
        Matcher p = Pattern.compile("^/(?:shorts|live|embed|v)/([A-Za-z0-9_-]{6,20})").matcher(path);
        if (p.find()) {
            return p.group(1);
        }
        return null;
    }

    private static boolean validId(String id) {
        return id != null && id.matches("[A-Za-z0-9_-]{6,20}");
    }

    private static String jsonStringField(String json, String objKey, String fieldKey) {
        int oi = json.indexOf(objKey);
        if (oi < 0) return null;
        return jsonStringFieldAfter(json.substring(oi), null, fieldKey);
    }

    private static String jsonStringFieldAfter(String json, String anchorKey, String fieldKey) {
        String hay = json;
        if (anchorKey != null) {
            int ai = json.indexOf(anchorKey);
            if (ai < 0) return null;
            hay = json.substring(ai + anchorKey.length());
        }
        String pat = fieldKey + "\"";
        int fi = hay.indexOf(pat);
        if (fi < 0) {
            return null;
        }
        int colon = hay.indexOf(':', fi + pat.length());
        if (colon < 0) {
            return null;
        }
        int q1 = hay.indexOf('"', colon + 1);
        if (q1 < 0) return null;
        StringBuilder sb = new StringBuilder();
        for (int i = q1 + 1; i < hay.length(); i++) {
            char c = hay.charAt(i);
            if (c == '\\' && i + 1 < hay.length()) {
                char nx = hay.charAt(++i);
                if (nx == 'n') sb.append('\n');
                else if (nx == 't') sb.append('\t');
                else if (nx == 'r') sb.append('\r');
                else if (nx == 'u' && i + 4 < hay.length()) {
                    try {
                        sb.append((char) Integer.parseInt(hay.substring(i + 1, i + 5), 16));
                        i += 4;
                    } catch (Throwable ignored) {
                        sb.append('u');
                    }
                } else {
                    sb.append(nx);
                }
                continue;
            }
            if (c == '"') {
                break;
            }
            sb.append(c);
        }
        return sb.toString();
    }

    private static String unescapeJson(String s) {
        if (s == null) return null;
        return s.replace("\\/", "/").replace("\\u0026", "&").replace("\\u003d", "=");
    }

    private static String optStr(JSONObject o, String key) {
        try {
            if (o.has(key) && !o.isNull(key)) {
                String v = o.optString(key, null);
                if (v != null && v.length() > 0 && !"null".equals(v)) {
                    return v;
                }
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private static String randomNonce(int len) {
        char[] cs = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-".toCharArray();
        Random rnd = new Random();
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < len; i++) {
            sb.append(cs[rnd.nextInt(cs.length)]);
        }
        return sb.toString();
    }

    private static String truncate(String s, int max) {
        if (s == null) return "";
        return s.length() > max ? s.substring(0, max) : s;
    }
}
