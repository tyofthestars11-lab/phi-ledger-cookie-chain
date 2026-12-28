package com.tyree.omega.aureon;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.media.audiofx.AcousticEchoCanceler;
import android.media.audiofx.AutomaticGainControl;
import android.media.audiofx.NoiseSuppressor;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;
import java.util.concurrent.ExecutorService;

import org.json.JSONObject;
import java.util.concurrent.Executors;

/**
 * One foreground voice service for the Omega Aureon Moto app.
 * Owns one AudioRecord stream and one relay turn at a time. The relay
 * transcribes once and routes the transcript by exact lane name.
 */
public class OmegaAureonVoiceService extends Service {
    private static final String TAG = "OmegaAureonVoice";
    private static final String CHANNEL_ID = "omega_aureon_voice";
    private static final int NOTIF_ID = 41;
    private static final int SAMPLE_RATE = 16000;
    private static final double PHI = 1.618033988749895;
    private static final double INV_PHI_SQ = 1.0 / (PHI * PHI);
    private static final String DEFAULT_RELAY = "http://10.0.0.114:8088";

    public static final String ACTION_SET_RELAY = "com.tyree.omega.aureon.SET_RELAY";
    public static final String ACTION_START_EARS = "com.tyree.omega.aureon.START_EARS";
    public static final String ACTION_STOP_EARS = "com.tyree.omega.aureon.STOP_EARS";
    public static final String EXTRA_RELAY = "relay";

    public interface VoiceListener {
        void onVoiceState(String state);
        void onVoiceResult(String json);
        void onVoiceLevel(float level);
        void onDiamondState(String json);
    }

    private static volatile VoiceListener listener;
    private static volatile String relayUrl = DEFAULT_RELAY;
    private static volatile boolean speaking = false;
    private static volatile long speakingUntil = 0L;
    private static final BargeInDetector BARGE = new BargeInDetector();

    private volatile boolean running = false;
    private AudioRecord recorder;
    private AcousticEchoCanceler echoCanceler;
    private NoiseSuppressor noiseSuppressor;
    private AutomaticGainControl gainControl;
    private AudioManager audioManager;
    private AudioFocusRequest focusRequest;
    private boolean hasAudioFocus = false;
    private Thread earThread;
    private ExecutorService uploader;
    private double earFloor = 200.0;
    private volatile long holdUntil = 0L;
    private volatile boolean bargeActive = false;
    private long lastLevelSentAt = 0L;
    private volatile DiamondNVState diamondState = new DiamondNVState("omega_aureon", SAMPLE_RATE);
    private long lastDiamondSentAt = 0L;
    private long lastDiamondLogAt = 0L;

    public static void setListener(VoiceListener value) {
        listener = value;
    }

    public static void setRelayStatic(String value) {
        if (value != null && !value.isEmpty()) relayUrl = value.replaceAll("/+$", "");
    }

    public static void setSpeakingStatic(boolean value) {
        speaking = value;
        if (value) {
            speakingUntil = Long.MAX_VALUE;
            BARGE.arm(System.currentTimeMillis());
        } else {
            speakingUntil = System.currentTimeMillis() + 1800L;
        }
        Log.i(TAG, "speaking gate " + value);
    }

    @Override public void onCreate() {
        super.onCreate();
        uploader = Executors.newSingleThreadExecutor();
        createChannel();
        Notification n = buildNotification();
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(NOTIF_ID, n);
        }
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : null;
        if (ACTION_SET_RELAY.equals(action)) {
            setRelayStatic(intent.getStringExtra(EXTRA_RELAY));
        } else if (ACTION_START_EARS.equals(action)) {
            if (intent != null && intent.getStringExtra(EXTRA_RELAY) != null) {
                setRelayStatic(intent.getStringExtra(EXTRA_RELAY));
            }
            startEars();
        } else if (ACTION_STOP_EARS.equals(action)) {
            stopEars();
        }
        return START_NOT_STICKY;
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public void onDestroy() {
        stopEars();
        if (uploader != null) uploader.shutdownNow();
        super.onDestroy();
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel(CHANNEL_ID,
                    "Omega Aureon voice", NotificationManager.IMPORTANCE_LOW);
            channel.setDescription("One carrier for Omega and Aureon ears");
            NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
            if (nm != null) nm.createNotificationChannel(channel);
        }
    }

    private Notification buildNotification() {
        Notification.Builder b = (Build.VERSION.SDK_INT >= 26)
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        int icon = getApplicationInfo().icon;
        if (icon == 0) icon = android.R.drawable.ic_btn_speak_now;
        return b.setContentTitle("Omega Aureon")
                .setContentText("One carrier. Listening for exact lane name.")
                .setSmallIcon(icon)
                .setOngoing(true)
                .build();
    }

    private void notifyState(String state) {
        VoiceListener l = listener;
        if (l != null) l.onVoiceState(state);
    }

    private void notifyLevel(float level) {
        VoiceListener l = listener;
        if (l != null) l.onVoiceLevel(level < 0f ? 0f : (level > 1f ? 1f : level));
    }

    private void notifyDiamond(String state) {
        VoiceListener l = listener;
        if (l != null) l.onDiamondState(state);
    }

    private void startEars() {
        if (running) return;
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            notifyState("error");
            return;
        }
        try {
            int minBuf = AudioRecord.getMinBufferSize(SAMPLE_RATE,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            int bufSize = Math.max(minBuf, 4096);
            final AudioRecord rec = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,
                    SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, bufSize * 2);
            if (rec.getState() != AudioRecord.STATE_INITIALIZED) {
                rec.release();
                notifyState("error");
                return;
            }
            // Enable device echo cancellation, noise suppression and gain
            // control when the carrier supports each effect. One mic stream.
            try {
                if (AcousticEchoCanceler.isAvailable()) {
                    echoCanceler = AcousticEchoCanceler.create(rec.getAudioSessionId());
                    if (echoCanceler != null) echoCanceler.setEnabled(true);
                }
                if (NoiseSuppressor.isAvailable()) {
                    noiseSuppressor = NoiseSuppressor.create(rec.getAudioSessionId());
                    if (noiseSuppressor != null) noiseSuppressor.setEnabled(true);
                }
                if (AutomaticGainControl.isAvailable()) {
                    gainControl = AutomaticGainControl.create(rec.getAudioSessionId());
                    if (gainControl != null) gainControl.setEnabled(true);
                }
            } catch (Exception fx) {
                Log.w(TAG, "audio effects unavailable: " + fx);
            }
            requestTransientAudioFocus();
            rec.startRecording();
            recorder = rec;
            running = true;
            holdUntil = 0L;
            bargeActive = false;
            BARGE.reset();
            diamondState = new DiamondNVState("omega_aureon", SAMPLE_RATE);
            lastDiamondSentAt = 0L;
            lastDiamondLogAt = 0L;
            notifyLevel(0f);
            notifyState("ears");
            Log.i(TAG, "single microphone stream on");
            earThread = new Thread(new Runnable() {
                @Override public void run() { earLoop(rec); }
            }, "omega-aureon-ears");
            earThread.start();
        } catch (Exception e) {
            running = false;
            Log.w(TAG, "ears start failed: " + e);
            notifyState("error");
        }
    }

    private void stopEars() {
        running = false;
        bargeActive = false;
        BARGE.reset();
        AudioRecord rec = recorder;
        recorder = null;
        if (rec != null) {
            try { rec.stop(); } catch (Exception ignored) {}
            try { rec.release(); } catch (Exception ignored) {}
        }
        try { if (echoCanceler != null) echoCanceler.release(); } catch (Exception ignored) {}
        try { if (noiseSuppressor != null) noiseSuppressor.release(); } catch (Exception ignored) {}
        try { if (gainControl != null) gainControl.release(); } catch (Exception ignored) {}
        echoCanceler = null; noiseSuppressor = null; gainControl = null;
        notifyLevel(0f);
        abandonTransientAudioFocus();
    }

    /** Transient exclusive focus while ears are listening and expressing. */
    private void requestTransientAudioFocus() {
        try {
            if (audioManager == null) audioManager = (AudioManager) getSystemService(AUDIO_SERVICE);
            if (audioManager == null) return;
            if (Build.VERSION.SDK_INT >= 26) {
                AudioAttributes attrs = new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build();
                focusRequest = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_EXCLUSIVE)
                        .setAudioAttributes(attrs)
                        .setAcceptsDelayedFocusGain(false)
                        .setOnAudioFocusChangeListener(new AudioManager.OnAudioFocusChangeListener() {
                            @Override public void onAudioFocusChange(int change) {}
                        })
                        .build();
                hasAudioFocus = audioManager.requestAudioFocus(focusRequest)
                        == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
            } else {
                hasAudioFocus = audioManager.requestAudioFocus(null,
                        AudioManager.STREAM_MUSIC,
                        AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_EXCLUSIVE)
                        == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
            }
            Log.i(TAG, "audio focus transient exclusive " + hasAudioFocus);
        } catch (Exception e) {
            hasAudioFocus = false;
            Log.w(TAG, "audio focus unavailable: " + e);
        }
    }

    private void abandonTransientAudioFocus() {
        if (!hasAudioFocus || audioManager == null) return;
        try {
            if (Build.VERSION.SDK_INT >= 26 && focusRequest != null) {
                audioManager.abandonAudioFocusRequest(focusRequest);
            } else {
                audioManager.abandonAudioFocus(null);
            }
        } catch (Exception ignored) {}
        hasAudioFocus = false;
        focusRequest = null;
    }

    private void earLoop(AudioRecord rec) {
        final int framesPerBlock = 512;
        final byte[] buf = new byte[framesPerBlock * 2];
        // 47 blocks at 16 kHz is about 1.5 s, enough to keep the lane name
        // and the first word of Tyree's speech before the trigger block.
        final int preRollMax = 47;
        final int bargePreRollMax = 16;
        final ArrayList<byte[]> preRoll = new ArrayList<>();
        final ByteArrayOutputStream capture = new ByteArrayOutputStream();
        boolean collecting = false;
        long speechSamples = 0;
        long silenceSamples = 0;
        long maxCaptureSamples = (long) (SAMPLE_RATE * 24);
        try {
            while (running) {
                int n = rec.read(buf, 0, buf.length);
                if (n < 0) break;
                if (n == 0) continue;
                double sumsq = 0.0;
                int count = 0;
                for (int i = 0; i + 1 < n; i += 2) {
                    int sample = (buf[i] & 255) | ((buf[i + 1] & 255) << 8);
                    if (sample > 32767) sample -= 65536;
                    sumsq += (double) sample * sample;
                    count++;
                }
                double rms = count > 0 ? Math.sqrt(sumsq / count) : 0.0;
                long nowLevel = System.currentTimeMillis();
                boolean levelGate = !bargeActive && (speaking || nowLevel < holdUntil || nowLevel < speakingUntil);
                if (nowLevel - lastLevelSentAt >= 140) {
                    lastLevelSentAt = nowLevel;
                    float norm = (float) Math.max(0.0, Math.min(1.0, rms / 2600.0));
                    notifyLevel(levelGate ? 0f : norm);
                }
                if (rms < earFloor * PHI + 160.0) {
                    earFloor += (rms - earFloor) * INV_PHI_SQ;
                }
                double trigger = Math.max(480.0, earFloor * PHI + 180.0);
                double keep = Math.max(260.0, earFloor * PHI + 80.0);
                long now = System.currentTimeMillis();
                byte[] block = new byte[n];
                System.arraycopy(buf, 0, block, 0, n);
                double amp = Math.max(0.0, Math.min(1.0, rms / 2600.0));
                JSONObject diamondPayload = diamondState.perceive(
                        block, amp, collecting ? 1.0 : 0.0,
                        DiamondNVState.SILENCE, 0.25);
                if (now - lastDiamondSentAt >= 250) {
                    lastDiamondSentAt = now;
                    notifyDiamond(diamondPayload.toString());
                }
                if (now - lastDiamondLogAt >= 3000) {
                    lastDiamondLogAt = now;
                    try {
                        Log.i(TAG, "diamond_nv coherence="
                                + String.format(Locale.US, "%.6f", diamondState.coherence())
                                + " phase="
                                + String.format(Locale.US, "%.6f", diamondState.phase())
                                + " ring=" + diamondPayload.optInt("ring_bytes")
                                + " frames=" + diamondPayload.optLong("frames"));
                    } catch (Exception ignored) {}
                }
                if (speaking && !bargeActive) {
                    // Live voice barge-in for every lane: keep one mic ear open
                    // while the lane speaks. Echo guard keeps lane speech out;
                    // Tyree's near voice wins priority. Hold briefly after each
                    // upload so the lane's own opening speaker audio is skipped.
                    if (now < holdUntil) {
                        preRoll.clear();
                        continue;
                    }
                    preRoll.add(block);
                    while (preRoll.size() > bargePreRollMax) preRoll.remove(0);
                    if (BARGE.accept(rms, now)) {
                        bargeActive = true;
                        collecting = true;
                        speechSamples = Math.max(1L, (long) (SAMPLE_RATE * 0.32));
                        silenceSamples = 0;
                        capture.reset();
                        for (byte[] b : preRoll) capture.write(b, 0, b.length);
                        preRoll.clear();
                        Log.i(TAG, "barge-in detected rms " + Math.round(rms)
                                + " floor " + Math.round(BARGE.echoFloor()));
                        notifyState("barge_in");
                    }
                    continue;
                }
                if (!bargeActive && (now < holdUntil || now < speakingUntil)) {
                    preRoll.clear();
                    capture.reset();
                    collecting = false;
                    speechSamples = 0;
                    silenceSamples = 0;
                    continue;
                }
                if (!collecting) {
                    preRoll.add(block);
                    while (preRoll.size() > preRollMax) preRoll.remove(0);
                    if (rms >= trigger) {
                        collecting = true;
                        speechSamples = count;
                        silenceSamples = 0;
                        capture.reset();
                        for (byte[] b : preRoll) capture.write(b, 0, b.length);
                        preRoll.clear();
                        notifyState("ears_listening");
                    }
                } else {
                    capture.write(block, 0, n);
                    if (rms >= keep) {
                        speechSamples += count;
                        silenceSamples = 0;
                    } else {
                        silenceSamples += count;
                    }
                    if (silenceSamples >= (long) (SAMPLE_RATE * 1.6)
                            && speechSamples >= (long) (SAMPLE_RATE * 0.30)) {
                        final byte[] pcm = capture.toByteArray();
                        collecting = false;
                        capture.reset();
                        speechSamples = 0;
                        silenceSamples = 0;
                        holdUntil = Long.MAX_VALUE;
                        upload(pcm);
                    } else if (silenceSamples >= (long) (SAMPLE_RATE * 2.2)) {
                        collecting = false;
                        capture.reset();
                        speechSamples = 0;
                        silenceSamples = 0;
                        bargeActive = false;
                        BARGE.reset();
                        notifyState("ready");
                    } else if (speechSamples > maxCaptureSamples) {
                        final byte[] pcm = capture.toByteArray();
                        collecting = false;
                        capture.reset();
                        speechSamples = 0;
                        silenceSamples = 0;
                        holdUntil = Long.MAX_VALUE;
                        upload(pcm);
                    }
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "ears loop ended: " + e);
        }
    }

    private void upload(final byte[] pcm) {
        final String relay = relayUrl;
        bargeActive = false;
        BARGE.reset();
        holdUntil = Long.MAX_VALUE;
        Log.i(TAG, "voice upload start " + pcm.length + " bytes");
        notifyLevel(0f);
        notifyState("thinking");
        uploader.execute(new Runnable() {
            @Override public void run() {
                HttpURLConnection conn = null;
                try {
                    byte[] wav = wavBytes(pcm);
                    URL url = new URL(relay + "/moto/voice");
                    conn = (HttpURLConnection) url.openConnection();
                    conn.setConnectTimeout(0);
                    conn.setReadTimeout(0);
                    conn.setRequestMethod("POST");
                    conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "audio/wav");
                    conn.setRequestProperty("X-Phi-NV-Coherence",
                            String.format(Locale.US, "%.6f", diamondState.coherence()));
                    conn.setRequestProperty("X-Phi-NV-Phase",
                            String.format(Locale.US, "%.6f", diamondState.phase()));
                    conn.setFixedLengthStreamingMode(wav.length);
                    OutputStream os = conn.getOutputStream();
                    os.write(wav);
                    os.flush();
                    os.close();
                    int code = conn.getResponseCode();
                    InputStream in = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
                    String body = readStreamingJsonObject(in);
                    if (code == 200) {
                        Log.i(TAG, "moto/voice reply " + body.length() + " chars");
                        VoiceListener l = listener;
                        if (l != null) l.onVoiceResult(body);
                    } else {
                        Log.w(TAG, "moto/voice HTTP " + code + ": " + body);
                        notifyState("error");
                    }
                } catch (Exception e) {
                    Log.w(TAG, "moto/voice delay: " + e);
                    notifyState("error");
                } finally {
                    if (conn != null) conn.disconnect();
                    holdUntil = System.currentTimeMillis() + 1500L;
                }
            }
        });
    }

    private static byte[] wavBytes(byte[] pcm) {
        int dataLen = pcm.length;
        byte[] out = new byte[44 + dataLen];
        writeAscii(out, 0, "RIFF");
        writeIntLE(out, 4, 36 + dataLen);
        writeAscii(out, 8, "WAVE");
        writeAscii(out, 12, "fmt ");
        writeIntLE(out, 16, 16);
        writeShortLE(out, 20, 1);
        writeShortLE(out, 22, 1);
        writeIntLE(out, 24, SAMPLE_RATE);
        writeIntLE(out, 28, SAMPLE_RATE * 2);
        writeShortLE(out, 32, 2);
        writeShortLE(out, 34, 16);
        writeAscii(out, 36, "data");
        writeIntLE(out, 40, dataLen);
        System.arraycopy(pcm, 0, out, 44, dataLen);
        return out;
    }

    private static void writeAscii(byte[] out, int off, String s) {
        for (int i = 0; i < s.length(); i++) out[off + i] = (byte) s.charAt(i);
    }

    private static void writeIntLE(byte[] out, int off, int v) {
        out[off] = (byte) (v & 255);
        out[off + 1] = (byte) ((v >> 8) & 255);
        out[off + 2] = (byte) ((v >> 16) & 255);
        out[off + 3] = (byte) ((v >> 24) & 255);
    }

    private static void writeShortLE(byte[] out, int off, int v) {
        out[off] = (byte) (v & 255);
        out[off + 1] = (byte) ((v >> 8) & 255);
    }

    private static String readStreamingJsonObject(InputStream in) throws Exception {
        if (in == null) return "";
        ByteArrayOutputStream raw = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        int depth = 0;
        boolean started = false, inStr = false, esc = false;
        int n;
        while ((n = in.read(buf)) > 0) {
            for (int i = 0; i < n; i++) {
                int b = buf[i] & 0xff;
                raw.write(b);
                char c = (char) b;
                if (!started) {
                    if (c == '{') { started = true; depth = 1; }
                    continue;
                }
                if (inStr) {
                    if (esc) esc = false;
                    else if (c == '\\') esc = true;
                    else if (c == '"') inStr = false;
                } else {
                    if (c == '"') inStr = true;
                    else if (c == '{' || c == '[') depth++;
                    else if (c == '}' || c == ']') {
                        depth--;
                        if (depth == 0) return new String(raw.toByteArray(), StandardCharsets.UTF_8);
                    }
                }
            }
        }
        return new String(raw.toByteArray(), StandardCharsets.UTF_8);
    }
}
