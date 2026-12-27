package tidoxmod;

import android.content.Context;
import android.media.MediaCodec;
import android.media.MediaFormat;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Surface;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.nio.ByteBuffer;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/**
 * Low-latency PC screen receiver.
 *
 * Protocol (UDP, sender side in companion-server/stream_sender.py):
 *   header 8 bytes: magic "TDS1" | seq uint16 BE | flags uint8 | reserved uint8
 *   flags: 1=last fragment of AU, 2=keyframe AU, 4=SPS config, 8=PPS config
 *   payload: Annex-B H.264 bytes of the access unit (or raw SPS/PPS NAL for config)
 *
 * Decodes via MediaCodec (low-latency mode) directly to the app's video
 * Surface (tw1 field "k"), bypassing ExoPlayer for video.
 */
public final class StreamReceiver implements Runnable {

    private static final String TAG = "TidoxMod";
    private static StreamReceiver current;

    private static final class Au {
        byte[] data;
        boolean key;
    }

    private final Context ctx;
    private final Object tw1Obj;
    private final int port;
    private final int width;
    private final int height;
    private final int fps;

    private volatile boolean running = false;
    private volatile boolean decoderReady = false;
    private DatagramSocket socket;
    private MediaCodec decoder;
    private Thread rxThread;
    private Thread decThread;
    private final LinkedBlockingQueue<Au> queue = new LinkedBlockingQueue<Au>(32);
    private volatile byte[] sps;
    private volatile byte[] pps;
    private volatile long lastPacketMs = 0;
    private volatile boolean warnedNoSignal = false;
    private volatile int statFed = 0;
    private volatile int statOut = 0;
    private volatile int statDrop = 0;

    private StreamReceiver(Context ctx, Object tw1Obj, int port, int width, int height, int fps) {
        this.ctx = ctx;
        this.tw1Obj = tw1Obj;
        this.port = port;
        this.width = width;
        this.height = height;
        this.fps = fps > 0 ? fps : 60;
    }

    public static synchronized void start(Context ctx, Object tw1Obj, int port, int width, int height, int fps) {
        stopLocked();
        StreamReceiver r = new StreamReceiver(ctx.getApplicationContext(), tw1Obj, port, width, height, fps);
        current = r;
        r.running = true;
        r.rxThread = new Thread(r, "tidoxmod-stream-rx");
        r.rxThread.start();
        r.decThread = new Thread(r, "tidoxmod-stream-dec");
        // decThread runs runDecoder via a wrapper: use a dedicated runnable below
        r.decThread = new Thread(new Runnable() {
            public void run() {
                r.runDecoder();
            }
        }, "tidoxmod-stream-dec");
        r.decThread.start();
        Log.i(TAG, "stream receiver starting on UDP " + port);
    }

    public static synchronized void stop() {
        stopLocked();
    }

    private static void stopLocked() {
        if (current != null) {
            StreamReceiver r = current;
            current = null;
            r.shutdown();
        }
    }

    private void shutdown() {
        running = false;
        try {
            if (socket != null) socket.close();
        } catch (Throwable ignored) {
        }
        Log.i(TAG, "stream receiver stopped");
    }

    private void toast(final String msg) {
        try {
            new Handler(Looper.getMainLooper()).post(new Runnable() {
                public void run() {
                    try {
                        Toast.makeText(ctx, msg, Toast.LENGTH_LONG).show();
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable ignored) {
        }
    }

    private static Method mGetInputBuffer;
    private static boolean mGetInputBufferTried;

    private static ByteBuffer inputBuffer(MediaCodec codec, int idx) {
        try {
            if (!mGetInputBufferTried) {
                mGetInputBufferTried = true;
                try {
                    mGetInputBuffer = MediaCodec.class.getMethod("getInputBuffer", int.class);
                } catch (Throwable ignored) {
                    mGetInputBuffer = null;
                }
            }
            if (mGetInputBuffer != null) {
                Object r = mGetInputBuffer.invoke(codec, Integer.valueOf(idx));
                if (r instanceof ByteBuffer) return (ByteBuffer) r;
            }
            ByteBuffer[] arr = codec.getInputBuffers();
            if (arr != null && idx >= 0 && idx < arr.length) return arr[idx];
        } catch (Throwable e) {
            Log.w(TAG, "inputBuffer failed", e);
        }
        return null;
    }

    /**
     * Hide the VR controls overlay strip (VideoUiView texture quad in
     * l92): with the player stopped it never auto-hides and shows as a
     * permanent black band across the cinema screen. Called on the
     * main thread from the surface-release block (runs on every
     * decoder (re)configure, incl. VR entry surface swaps).
     */
    private void suppressOverlay() {
        try {
            Object listObj = getField(tw1Obj, "f");
            if (!(listObj instanceof java.util.Collection)) return;
            for (Object o : (java.util.Collection<?>) listObj) {
                if (o == null) continue;
                if (!o.getClass().getName().endsWith("mg1")) continue;
                Object l92 = getField(o, "d");
                if (l92 == null) continue;
                Object v = getField(l92, "h");
                if (v instanceof android.view.View) {
                    ((android.view.View) v).setAlpha(0f);
                    Log.i(TAG, "stream overlay hidden (alpha=0)");
                }
            }
        } catch (Throwable e) {
            Log.w(TAG, "suppressOverlay failed", e);
        }
    }

    private static Object getField(Object o, String name) {
        try {
            Field f = o.getClass().getField(name);
            return f.get(o);
        } catch (Throwable e) {
            return null;
        }
    }

    // ---------- receiver threads (UDP + TCP-over-ADB share reassembly) ----------

    private final ByteArrayOutputStream cur = new ByteArrayOutputStream();
    private boolean curKey = false;
    private boolean seqInit = false;
    private boolean dropping = false;
    private int expectSeq = 0;

    /**
     * One TDS1 packet from a UDP datagram. Synchronized for safety.
     */
    private synchronized void processPacket(byte[] d, int len) {
        if (len < 8) return;
        if (!(d[0] == 'T' && d[1] == 'D' && d[2] == 'S' && d[3] == '1')) return;
        int seq = ((d[4] & 0xff) << 8) | (d[5] & 0xff);
        int flags = d[6] & 0xff;
        if ((flags & 4) != 0) {
            sps = copyOf(d, 8, len);
            return;
        }
        if ((flags & 8) != 0) {
            pps = copyOf(d, 8, len);
            return;
        }
        if (!seqInit) {
            seqInit = true;
            expectSeq = seq;
        }
        if (seq != expectSeq) {
            // gap: drop this partial AU entirely until its last
            // fragment, then resync on the next AU boundary
            cur.reset();
            curKey = false;
            dropping = true;
            expectSeq = seq;
        }
        expectSeq = (seq + 1) & 0xffff;
        if (dropping) {
            if ((flags & 1) != 0) dropping = false;
            return;
        }
        if ((flags & 2) != 0) curKey = true;
        cur.write(d, 8, len - 8);
        if ((flags & 1) != 0) {
            Au au = new Au();
            au.data = cur.toByteArray();
            au.key = curKey;
            cur.reset();
            curKey = false;
            if (au.key) {
                // new GOP supersedes everything queued: feed it next
                queue.clear();
            } else {
                // lagging: drop OLDEST queued frames, keep the newest
                // (incoming). The old logic flushed the queue but then
                // dropped the incoming AU, so the decoder kept chewing
                // stale frames while fresh ones were discarded - that
                // added up to seconds of lag under any frame-rate excess.
                while (queue.size() >= 2) {
                    if (queue.poll() == null) break;
                    statDrop++;
                }
            }
            queue.offer(au);
        }
    }

    public void run() {
        try {
            socket = new DatagramSocket(port);
            try {
                socket.setReceiveBufferSize(4 * 1024 * 1024);
            } catch (Throwable ignored) {
            }
            socket.setSoTimeout(2000);
            toast("PC Stream: listening on UDP " + port + " - start the sender on your PC");
            Log.i(TAG, "stream listening UDP " + port);
            byte[] buf = new byte[2048];
            while (running) {
                DatagramPacket pkt = new DatagramPacket(buf, buf.length);
                try {
                    socket.receive(pkt);
                } catch (java.net.SocketTimeoutException timeout) {
                    if (!warnedNoSignal && decoderReady == false && System.currentTimeMillis() - lastPacketMs > 8000 && lastPacketMs > 0) {
                        warnedNoSignal = true;
                        toast("PC Stream: no packets yet - start the sender on your PC (same WiFi)");
                    }
                    continue;
                }
                lastPacketMs = System.currentTimeMillis();
                warnedNoSignal = false;
                processPacket(pkt.getData(), pkt.getLength());
            }
        } catch (Throwable e) {
            if (running) Log.e(TAG, "stream receiver error", e);
        } finally {
            try {
                if (socket != null) socket.close();
            } catch (Throwable ignored) {
            }
        }
    }

    private static byte[] normalizeAnnexB(byte[] nal) {
        if (nal == null || nal.length == 0) return nal;
        if (nal.length >= 4 && nal[0] == 0 && nal[1] == 0 && nal[2] == 0 && nal[3] == 1) return nal;
        if (nal.length >= 3 && nal[0] == 0 && nal[1] == 0 && nal[2] == 1) return nal;
        byte[] r = new byte[nal.length + 4];
        r[2] = 1;
        System.arraycopy(nal, 0, r, 4, nal.length);
        return r;
    }

    private void drainOutputs(MediaCodec codec, MediaCodec.BufferInfo info) {
        int outIdx;
        while (running && (outIdx = codec.dequeueOutputBuffer(info, 0)) >= 0) {
            codec.releaseOutputBuffer(outIdx, true);
            statOut++;
        }
    }

    private static byte[] copyOf(byte[] d, int off, int len) {
        byte[] r = new byte[len - off];
        System.arraycopy(d, off, r, 0, r.length);
        return r;
    }

    // ---------- decoder thread ----------

    private void runDecoder() {
      while (running) {
        try {
            // wait for app video surface (created by player load of placeholder item)
            Surface surface = null;
            while (running && surface == null) {
                Object s = getField(tw1Obj, "k");
                if (s instanceof Surface && ((Surface) s).isValid()) {
                    surface = (Surface) s;
                }
                if (surface == null) {
                    try {
                        Thread.sleep(100);
                    } catch (InterruptedException ignored) {
                    }
                }
            }
            if (surface == null) {
                return;
            }
            // Release ExoPlayer's hold on the surface before configuring our
            // decoder on it: MTK codec2 rejects a second configure on a
            // surface still owned by another codec (empty-message IAE).
            // Player calls must run on the app (main) thread; mirror the
            // app's own surface-cleanup sequence (mg1.j): r1(), f1(), k1(null), d1(0,0).
            try {
                final Object player = getField(tw1Obj, "g");
                if (player != null) {
                    final java.util.concurrent.CountDownLatch latch =
                            new java.util.concurrent.CountDownLatch(1);
                    new Handler(Looper.getMainLooper()).post(new Runnable() {
                        public void run() {
                            try {
                                Class<?> pc = player.getClass();
                                try { pc.getMethod("S", boolean.class).invoke(player, Boolean.FALSE); } catch (Throwable e) { Log.w(TAG, "pause S failed", e); }
                                try { pc.getMethod("r1").invoke(player); } catch (Throwable e) { Log.w(TAG, "r1 failed", e); }
                                try { pc.getMethod("f1").invoke(player); } catch (Throwable e) { Log.w(TAG, "f1 failed", e); }
                                try { pc.getMethod("k1", Surface.class).invoke(player, (Surface) null); } catch (Throwable e) { Log.w(TAG, "k1(null) failed", e); }
                                try { pc.getMethod("d1", int.class, int.class).invoke(player, Integer.valueOf(0), Integer.valueOf(0)); } catch (Throwable e) { Log.w(TAG, "d1 failed", e); }
                                suppressOverlay();
                                Log.i(TAG, "player surface released");
                            } finally {
                                latch.countDown();
                            }
                        }
                    });
                    latch.await(3, TimeUnit.SECONDS);
                    try {
                        Thread.sleep(300);
                    } catch (InterruptedException ignored) {
                    }
                }
            } catch (Throwable e) {
                Log.w(TAG, "release player surface failed", e);
            }
            // wait briefly for SPS/PPS config (sender sends them first)
            long cfgDeadline = System.currentTimeMillis() + 3000;
            while (running && (sps == null || pps == null) && System.currentTimeMillis() < cfgDeadline) {
                try {
                    Thread.sleep(50);
                } catch (InterruptedException ignored) {
                }
            }
            MediaFormat fmt = MediaFormat.createVideoFormat("video/avc", width, height);
            fmt.setInteger("frame-rate", fps);
            // Low-latency decoder mode (documented key): reduces codec
            // internal buffering. Earlier empty-message configure failures
            // were traced to surface ownership, not format keys.
            try {
                fmt.setInteger("low-latency", 1);
            } catch (Throwable ignored) {
            }
            try {
                fmt.setInteger("max-input-size", 4194304);
            } catch (Throwable ignored) {
            }
            sps = normalizeAnnexB(sps);
            pps = normalizeAnnexB(pps);
            if (sps != null) {
                try {
                    fmt.setByteBuffer("csd-0", ByteBuffer.wrap(sps));
                } catch (Throwable ignored) {
                }
            }
            if (pps != null) {
                try {
                    fmt.setByteBuffer("csd-1", ByteBuffer.wrap(pps));
                } catch (Throwable ignored) {
                }
            }
            // Surface may have been released/recreated while waiting for
            // config (app recreates it on video-size events): take the
            // freshest valid one right before configure.
            Surface fresh = null;
            while (running && fresh == null) {
                Object s2 = getField(tw1Obj, "k");
                if (s2 instanceof Surface && ((Surface) s2).isValid()) {
                    fresh = (Surface) s2;
                } else {
                    try {
                        Thread.sleep(100);
                    } catch (InterruptedException ignored) {
                    }
                }
            }
            if (fresh == null) {
                throw new IllegalStateException("no valid surface");
            }
            surface = fresh;
            Log.i(TAG, "stream configure fmt=" + fmt + " surfaceValid=" + surface.isValid());
            decoder = MediaCodec.createDecoderByType("video/avc");
            decoder.configure(fmt, surface, null, 0);
            decoder.start();
            decoderReady = true;
            Log.i(TAG, "stream decoder configured " + width + "x" + height + "@" + fps + " csd=" + (sps != null));
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            // Synthetic PTS steps at the URL fps rate: wall-clock PTS was
            // tried (v2012) and caused judder + added latency. Match the
            // URL fps param to the sender's actual output rate instead.
            long ptsUs = 0;
            long frameDurUs = 1000000L / fps;
            long statLastMs = System.currentTimeMillis();
            while (running) {
                long nowMs = System.currentTimeMillis();
                if (nowMs - statLastMs >= 2000) {
                    Log.i(TAG, "stream fps fed=" + (statFed / 2) + " out=" + (statOut / 2)
                            + " dropped=" + statDrop + " queue=" + queue.size());
                    statFed = 0;
                    statOut = 0;
                    statDrop = 0;
                    statLastMs = nowMs;
                }
                // VR entry/exit makes the app swap in a new Surface
                // (tw1.k): if it changed under us, reconfigure on it.
                Object curSurf = getField(tw1Obj, "k");
                if (curSurf != null && curSurf != surface) {
                    Log.i(TAG, "stream surface changed, reconfiguring");
                    queue.clear();
                    break;
                }
                Au au = queue.poll(5, TimeUnit.MILLISECONDS);
                if (au != null) {
                    // Drain outputs first to free codec buffers, then take an
                    // input buffer with short waits (draining between tries).
                    // Never blind-wait 50ms (adds latency) and avoid dropping
                    // an AU (skipped P-frame freezes output until next IDR).
                    int inIdx = -1;
                    long feedDeadline = System.currentTimeMillis() + 120;
                    while (running && inIdx < 0 && System.currentTimeMillis() < feedDeadline) {
                        inIdx = decoder.dequeueInputBuffer(3000);
                        if (inIdx < 0) {
                            drainOutputs(decoder, info);
                        }
                    }
                    if (inIdx >= 0) {
                        ByteBuffer ib = inputBuffer(decoder, inIdx);
                        if (ib != null && au.data.length <= ib.capacity()) {
                            ib.clear();
                            ib.put(au.data);
                            decoder.queueInputBuffer(inIdx, 0, au.data.length, ptsUs, 0);
                            ptsUs += frameDurUs;
                            statFed++;
                        } else if (ib != null) {
                            Log.w(TAG, "stream AU too big for input buffer: " + au.data.length + " > " + ib.capacity());
                        }
                    } else if (running) {
                        statDrop++;
                        Log.w(TAG, "stream input busy 120ms, AU dropped");
                    }
                }
                drainOutputs(decoder, info);
            }
        } catch (Throwable e) {
            if (running) {
                Log.e(TAG, "stream decoder error (will retry)", e);
            }
            queue.clear();
        } finally {
            try {
                if (decoder != null) {
                    try {
                        decoder.stop();
                    } catch (Throwable ignored) {
                    }
                    try {
                        decoder.release();
                    } catch (Throwable ignored) {
                    }
                }
            } catch (Throwable ignored) {
            }
            decoderReady = false;
            decoder = null;
        }
        try {
            Thread.sleep(500);
        } catch (InterruptedException ignored) {
        }
      }
    }
}
