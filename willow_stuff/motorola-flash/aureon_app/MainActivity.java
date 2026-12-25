package com.tyree.aureon;

import android.Manifest;
import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.ImageFormat;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.location.Location;
import android.location.LocationManager;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.Image;
import android.media.ImageReader;
import android.media.MediaRecorder;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.StatFs;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.Settings;
import android.speech.tts.TextToSpeech;
import android.util.Base64;
import android.util.Log;
import android.util.Size;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class MainActivity extends Activity {
    private static final String TAG = "Omega";
    private static final int DISCOVERY_PORT = 8089;
    private static final String PROBE = "ULTIMA_RELAY_DISCOVER";
    private static final String MULTICAST_GROUP = "224.0.0.1";
    private static final String PAGE = "file:///android_asset/index.html";
    private static final int MIC_REQUEST = 33;
    private static final int HARDWARE_PERMISSION_REQUEST = 34;
    private static final int SAMPLE_RATE = 16000;

    private WebView web;
    private SharedPreferences prefs;
    private volatile String currentRelay = "";
    private volatile boolean running = true;
    private ScheduledExecutorService scheduler;
    private WifiManager.MulticastLock multicastLock;
    private WifiManager.WifiLock wifiLock;
    private android.os.PowerManager.WakeLock wakeLock;
    private volatile boolean tyreeIntent = false;
    private int wakeLockAcquisitionsWithoutIntent = 0;
    private int intentWakeLockAcquisitions = 0;
    private int timeoutRestartCount = 0;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    // Hold-to-talk state.
    private final Object resultLock = new Object();
    private String voiceResult = null;
    private volatile int lastBrightnessPercent = -1;
    private volatile boolean lastBrightnessSet = false;
    private volatile String lastBrightnessError = "";
    private volatile boolean recording = false;
    private AudioRecord recorder;
    private Thread recordThread;
    private volatile boolean voiceBusy = false;
    private volatile boolean speaking = false;
    private boolean pendingTalk = false;
    private long lastTalkStart = 0;
    private TextToSpeech tts;
    private volatile boolean ttsReady = false;

    // Golden-ratio hearing: ears stay open at all times.
    private static final double PHI = 1.618033988749895;
    private static final double GOLDEN_ANGLE = 137.50776405003778;
    private static final double RUNG_GOLDEN_ANGLE =
            Math.log(GOLDEN_ANGLE) / Math.log(PHI);
    private static final double INV_PHI_SQ = 1.0 / (PHI * PHI);
    private static double debugPhase = 0.0;
    private static int debugStep = 0;

    // Every debug line turns one more golden-angle step.
    private static synchronized String phiDebug(String message) {
        debugPhase = (debugPhase + GOLDEN_ANGLE) % 360.0;
        debugStep += 1;
        return String.format(Locale.US, "GA %.3f deg rung %.6f step %d | %s",
                debugPhase, RUNG_GOLDEN_ANGLE, debugStep, message);
    }
    private AudioManager audioManager;
    private volatile boolean earsRunning = false;
    private Thread earThread;
    private AudioRecord earRecorder;
    private volatile double earFloor = 80.0;
    private volatile double earPhase = 0.0;
    private volatile int earOnsets = 0;
    private volatile long earWaitUntil = 0L;
    private final Object pttLock = new Object();
    private final ByteArrayOutputStream pttPcm = new ByteArrayOutputStream();
    private volatile boolean pttSession = false;

    // Hardware bridge: sensors, camera, battery, audio, display, storage.
    private SensorManager sensorManager;
    private final Map<Integer, float[]> sensorValues = new HashMap<Integer, float[]>();
    private final SensorEventListener sensorListener = new SensorEventListener() {
        @Override public void onSensorChanged(SensorEvent event) {
            synchronized (sensorValues) {
                sensorValues.put(event.sensor.getType(), event.values.clone());
            }
        }
        @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}
    };
    private final Object photoLock = new Object();
    private String photoResult = "";
    private boolean photoWaiting = false;
    private volatile CameraDevice activeCamera;

    // The ears must never stay off: restart them on the UI thread if the
    // audio loop exits because of an error or a device change.
    private final Runnable earsWatchdog = new Runnable() {
        @Override public void run() {
            if (!running) {
                return;
            }
            /* No periodic watchdog restart and no timeout timer wake. */
            if (!earsRunning && tyreeIntent && checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                    == PackageManager.PERMISSION_GRANTED) {
                Log.w(TAG, phiDebug("golden ears restart on Tyree intent"));
                startAlwaysEars();
            }
        }
    };

    private void markTyreeIntent(String reason) {
        tyreeIntent = true;
        Log.i(TAG, phiDebug("Tyree intent: " + reason));
    }

    private void acquireIntentLocks() {
        if (!tyreeIntent) {
            wakeLockAcquisitionsWithoutIntent += 1;
            return;
        }
        try {
            if (wifiLock == null) {
                WifiManager wm = (WifiManager) getApplicationContext()
                        .getSystemService(WIFI_SERVICE);
                if (wm != null) {
                    wifiLock = wm.createWifiLock(
                            WifiManager.WIFI_MODE_FULL_HIGH_PERF, "omega-relay");
                    wifiLock.setReferenceCounted(false);
                }
            }
            if (wifiLock != null && !wifiLock.isHeld()) {
                wifiLock.acquire();
            }
        } catch (Exception e) {
            Log.w(TAG, phiDebug("wifi lock failed: " + e));
        }
        try {
            if (wakeLock == null) {
                android.os.PowerManager pm = (android.os.PowerManager)
                        getSystemService(POWER_SERVICE);
                if (pm != null) {
                    wakeLock = pm.newWakeLock(
                            android.os.PowerManager.PARTIAL_WAKE_LOCK,
                            "omega:relay");
                    wakeLock.setReferenceCounted(false);
                }
            }
            if (wakeLock != null && !wakeLock.isHeld()) {
                wakeLock.acquire();
            }
        } catch (Exception e) {
            Log.w(TAG, phiDebug("wake lock failed: " + e));
        }
        intentWakeLockAcquisitions += 1;
    }

    private void releaseIntentLocks() {
        if (wifiLock != null && wifiLock.isHeld()) {
            wifiLock.release();
        }
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        tyreeIntent = false;
        timeoutRestartCount = 0;
    }

    private class NativeBridge {
        @JavascriptInterface
        public void setRelay(final String relay) {
            String clean = relay == null ? "" : relay.trim();
            while (clean.endsWith("/")) {
                clean = clean.substring(0, clean.length() - 1);
            }
            if (clean.isEmpty()) {
                return;
            }
            currentRelay = clean;
            if (prefs != null) {
                prefs.edit().putString("relay_url", clean).apply();
            }
            Log.i(TAG, phiDebug("page relay set: " + clean));
        }

        @JavascriptInterface
        public void talkStart() {
            runOnUiThread(new Runnable() {
                @Override public void run() { beginTalk(); }
            });
        }

        @JavascriptInterface
        public void talkStop() {
            runOnUiThread(new Runnable() {
                @Override public void run() { endTalk(); }
            });
        }

        @JavascriptInterface
        public String takeResult() {
            synchronized (resultLock) {
                String out = voiceResult;
                voiceResult = null;
                return out == null ? "" : out;
            }
        }

        @JavascriptInterface
        public void voiceDone() {
            runOnUiThread(new Runnable() {
                @Override public void run() {
                    voiceBusy = false;
                    releaseIntentLocks();
                }
            });
        }

        @JavascriptInterface
        public boolean earsOn() {
            return earsRunning;
        }

        @JavascriptInterface
        public void setSpeaking(final boolean on) {
            speaking = on;
            if (!on) {
                earWaitUntil = System.currentTimeMillis() + 1500L;
            }
            Log.i(TAG, phiDebug("speaking " + (on ? "on" : "off")));
        }

        @JavascriptInterface
        public void speakStreamChunk(final String text, final int sequence, final boolean finalSentence) {
            if (text == null || text.trim().isEmpty()) {
                return;
            }
            final String clip = text.trim();
            earWaitUntil = Math.max(earWaitUntil,
                    System.currentTimeMillis() + Math.max(1500L, clip.length() * 75L));
            if (tts != null && ttsReady) {
                try {
                    int mode = sequence <= 1
                            ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD;
                    String utteranceId = "phi-chunk-" + Math.max(1, sequence)
                            + (finalSentence ? "-final" : "");
                    tts.speak(clip, mode, null, utteranceId);
                } catch (Exception e) {
                    Log.w(TAG, phiDebug("local tts chunk speak failed: " + e));
                }
            }
            /* No delayed TTS reload/retry: one loaded engine, no restart. */
        }

        @JavascriptInterface
        public void speakLocal(final String text) {
            if (text == null || text.trim().isEmpty()) {
                return;
            }
            String clip = text.trim();
            String[] sentences = clip.split("(?<=[.!?])\\s+");
            if (sentences.length <= 1) {
                speakStreamChunk(clip, 1, true);
                return;
            }
            for (int i = 0; i < sentences.length; i++) {
                speakStreamChunk(sentences[i], i + 1, i == sentences.length - 1);
            }
        }

        @JavascriptInterface
        public String hardware() {
            try {
                String json = buildHardwareJson();
                Log.i(TAG, phiDebug("hardware read " + json.length() + " chars"));
                return json;
            } catch (Exception e) {
                Log.w(TAG, phiDebug("hardware read failed: " + e));
                return "{\"error\":\"hardware read failed\"}";
            }
        }

        @JavascriptInterface
        public boolean setVolume(final String stream, final int percent) {
            try {
                AudioManager am = (AudioManager) getSystemService(AUDIO_SERVICE);
                if (am == null) return false;
                String key = stream == null ? "music" : stream.trim().toLowerCase(Locale.US);
                int st = AudioManager.STREAM_MUSIC;
                if (key.contains("ring")) st = AudioManager.STREAM_RING;
                else if (key.contains("alarm")) st = AudioManager.STREAM_ALARM;
                else if (key.contains("call")) st = AudioManager.STREAM_VOICE_CALL;
                int max = am.getStreamMaxVolume(st);
                int pct = Math.max(0, Math.min(100, percent));
                int level = (int)Math.round(max * pct / 100.0);
                am.setStreamVolume(st, level, 0);
                Log.i(TAG, phiDebug("hardware volume " + key + " " + pct + "% -> " + level + "/" + max));
                return true;
            } catch (Exception e) {
                Log.w(TAG, phiDebug("hardware volume failed: " + e));
                return false;
            }
        }

        @JavascriptInterface
        public boolean setBrightness(final int percent) {
            final int pct = Math.max(1, Math.min(100, percent));
            lastBrightnessPercent = pct;
            if (Looper.myLooper() == Looper.getMainLooper()) {
                return applyBrightnessOnUi(pct);
            }
            final java.util.concurrent.FutureTask<Boolean> task =
                new java.util.concurrent.FutureTask<Boolean>(new java.util.concurrent.Callable<Boolean>() {
                    @Override public Boolean call() { return applyBrightnessOnUi(pct); }
                });
            runOnUiThread(task);
            try {
                Boolean applied = task.get(900, java.util.concurrent.TimeUnit.MILLISECONDS);
                return Boolean.TRUE.equals(applied);
            } catch (Exception e) {
                lastBrightnessSet = false;
                lastBrightnessError = String.valueOf(e);
                Log.w(TAG, phiDebug("hardware brightness failed: " + e));
                return false;
            }
        }

        private boolean applyBrightnessOnUi(int pct) {
            try {
                WindowManager.LayoutParams lp = getWindow().getAttributes();
                float level = Math.max(0.01f, Math.min(1.0f, pct / 100.0f));
                lp.screenBrightness = level;
                getWindow().setAttributes(lp);
                WindowManager.LayoutParams back = getWindow().getAttributes();
                boolean windowOk = back != null && Math.abs(back.screenBrightness - level) < 0.011f;
                boolean systemOk = false;
                int actualPct = pct;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                        && Settings.System.canWrite(MainActivity.this)) {
                    try {
                        int target = Math.max(1, Math.min(255, Math.round(pct * 255.0f / 100.0f)));
                        Settings.System.putInt(getContentResolver(),
                                Settings.System.SCREEN_BRIGHTNESS_MODE,
                                Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
                        boolean wrote = Settings.System.putInt(getContentResolver(),
                                Settings.System.SCREEN_BRIGHTNESS, target);
                        int read = Settings.System.getInt(getContentResolver(),
                                Settings.System.SCREEN_BRIGHTNESS, -1);
                        if (read >= 0) {
                            actualPct = Math.max(1, Math.min(100, Math.round(read * 100.0f / 255.0f)));
                        }
                        systemOk = wrote && read >= 0 && Math.abs(actualPct - pct) <= 2;
                    } catch (Exception ignored) {}
                }
                lastBrightnessPercent = actualPct;
                lastBrightnessSet = windowOk && systemOk;
                lastBrightnessError = lastBrightnessSet ? "" :
                        (!systemOk ? "WRITE_SETTINGS not granted or system brightness did not change" :
                                "window brightness readback mismatch");
                Log.i(TAG, phiDebug("hardware brightness " + pct + "% actual=" + actualPct
                        + "% windowOk=" + windowOk + " systemOk=" + systemOk
                        + " attr=" + back.screenBrightness));
                return lastBrightnessSet;
            } catch (Exception e) {
                lastBrightnessSet = false;
                lastBrightnessError = String.valueOf(e);
                Log.w(TAG, phiDebug("hardware brightness failed: " + e));
                return false;
            }
        }

        @JavascriptInterface
        public boolean vibrate(final int ms) {
            try {
                Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
                if (v == null || !v.hasVibrator()) return false;
                int dur = Math.max(20, Math.min(3000, ms));
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    v.vibrate(VibrationEffect.createOneShot(dur, VibrationEffect.DEFAULT_AMPLITUDE));
                } else {
                    v.vibrate(dur);
                }
                Log.i(TAG, phiDebug("hardware vibrate " + dur + "ms"));
                return true;
            } catch (Exception e) {
                Log.w(TAG, phiDebug("hardware vibrate failed: " + e));
                return false;
            }
        }

        @JavascriptInterface
        public boolean setTorch(final boolean on) {
            try {
                CameraManager cm = (CameraManager) getSystemService(CAMERA_SERVICE);
                String id = findTorchCamera(cm);
                if (id == null) return false;
                cm.setTorchMode(id, on);
                Log.i(TAG, phiDebug("hardware torch " + (on ? "on" : "off") + " camera " + id));
                return true;
            } catch (Exception e) {
                Log.w(TAG, phiDebug("hardware torch failed: " + e));
                return false;
            }
        }

        @JavascriptInterface
        public String takePhoto() {
            return capturePhotoBlocking();
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            tts = new TextToSpeech(getApplicationContext(), new TextToSpeech.OnInitListener() {
                @Override public void onInit(int status) {
                    if (status == TextToSpeech.SUCCESS && tts != null) {
                        try {
                            tts.setLanguage(Locale.US);
                            tts.setSpeechRate(0.96f);
                            android.speech.tts.Voice best = null;
                            int bestScore = -999;
                            try {
                                java.util.Set<android.speech.tts.Voice> voices = tts.getVoices();
                                if (voices != null) {
                                    for (android.speech.tts.Voice v : voices) {
                                        if (v == null || v.getLocale() == null) continue;
                                        if (!"en".equals(v.getLocale().getLanguage())) continue;
                                        String tag = (v.getName() + " " + v.getLocale().toString()).toLowerCase(Locale.US);
                                        int score = v.getLocale().equals(Locale.US) ? 2 : 0;
                                        if (tag.contains("female") || tag.contains("woman")) score += 8;
                                        for (String fem : new String[]{"samantha", "zira", "salli", "joanna", "kendra", "kimberly", "aria", "jenny", "michelle", "sfg", "f3", "f4"}) {
                                            if (tag.contains(fem)) score += 5;
                                        }
                                        if (tag.contains("male") && !tag.contains("female")) score -= 9;
                                        if (v.getQuality() >= android.speech.tts.Voice.QUALITY_HIGH) score += 1;
                                        if (score > bestScore) {
                                            bestScore = score;
                                            best = v;
                                        }
                                    }
                                }
                            } catch (Exception ignoredVoice) {}
                            if (best != null) {
                                tts.setVoice(best);
                                Log.i(TAG, phiDebug("local female voice: " + best.getName() + " " + best.getLocale()));
                            }
                            ttsReady = true;
                            Log.i(TAG, phiDebug("local phi tts ready"));
                        } catch (Exception e) {
                            Log.w(TAG, phiDebug("local tts setup failed: " + e));
                        }
                    }
                }
            });
        } catch (Exception e) {
            Log.w(TAG, phiDebug("local tts init failed: " + e));
        }
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            getWindow().setStatusBarColor(Color.TRANSPARENT);
            getWindow().setNavigationBarColor(Color.TRANSPARENT);
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
            WebView.setWebContentsDebuggingEnabled(true);
            Log.i(TAG, phiDebug("webview contents debugging enabled"));
        }
        prefs = getSharedPreferences("aureon", MODE_PRIVATE);
        currentRelay = prefs.getString("relay_url", "");
        /* Wake and Wi-Fi locks are NOT acquired in onCreate. They acquire only
         * from Tyree intent and release when expression and ack complete. */
        audioManager = (AudioManager) getSystemService(AUDIO_SERVICE);
        sensorManager = (SensorManager) getSystemService(SENSOR_SERVICE);
        registerHardwareSensors();

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#071018"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }
        web.addJavascriptInterface(new NativeBridge(), "AureonNative");
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(android.webkit.ConsoleMessage msg) {
                if (msg != null) {
                    Log.i(TAG, phiDebug("console " + msg.message()));
                }
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient());
        setContentView(web);
        hideSystemUi();
        loadEntity(currentRelay);
        /* No boot discovery poll or radio wake without Tyree intent. */
        handleAssistantIntent(getIntent());
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_REQUEST);
        } else {
            startAlwaysEars();
        }
        /* No periodic ears watchdog timer wake. */
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleAssistantIntent(intent);
    }

    private void handleAssistantIntent(Intent intent) {
        if (intent == null) {
            return;
        }
        String action = intent.getAction();
        if (Intent.ACTION_ASSIST.equals(action)
                || "android.intent.action.VOICE_COMMAND".equals(action)
                || "android.speech.action.WEB_SEARCH".equals(action)) {
            markTyreeIntent("assistant_intent");
            Log.i(TAG, phiDebug("assistant intent: " + action + " recording=" + recording));
            if (recording) {
                endTalk();
                return;
            }
            mainHandler.postDelayed(new Runnable() {
                @Override public void run() { beginTalk(); }
            }, 450);
        }
    }

    private boolean isTalkKey(int code) {
        return code == KeyEvent.KEYCODE_ASSIST
                || code == KeyEvent.KEYCODE_VOICE_ASSIST
                || code == KeyEvent.KEYCODE_HEADSETHOOK
                || code == KeyEvent.KEYCODE_SEARCH
                || code == KeyEvent.KEYCODE_CAMERA;
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int code = event.getKeyCode();
        if (isTalkKey(code)) {
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
                Log.i(TAG, phiDebug("PTT key down: " + code));
                beginTalk();
            } else if (event.getAction() == KeyEvent.ACTION_UP) {
                Log.i(TAG, phiDebug("PTT key up: " + code));
                endTalk();
            }
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    private void loadEntity(String relay) {
        String url = PAGE;
        if (relay != null && !relay.isEmpty()) {
            url += "?relay=" + Uri.encode(relay);
        }
        web.loadUrl(url);
    }

    private void applyRelay(final String relay) {
        String clean = relay == null ? "" : relay.trim();
        while (clean.endsWith("/")) {
            clean = clean.substring(0, clean.length() - 1);
        }
        if (clean.equals(currentRelay)) {
            return;
        }
        currentRelay = clean;
        prefs.edit().putString("relay_url", clean).apply();
        Log.i(TAG, phiDebug("relay changed: " + clean));
        loadEntity(clean);
    }

    private void notifyPageState(String state) {
        final String js = "window.omegaNativeState && window.omegaNativeState(" + JSONObject.quote(state) + ")";
        runOnUiThread(new Runnable() {
            @Override public void run() {
                if (web != null) {
                    web.evaluateJavascript(js, null);
                }
            }
        });
    }

    private void beginTalk() {
        if (recording || voiceBusy) {
            return;
        }
        long now = System.currentTimeMillis();
        if (now - lastTalkStart < 350) {
            return;
        }
        markTyreeIntent("talk");
        acquireIntentLocks();
        if (currentRelay == null || currentRelay.isEmpty()) {
            startDiscovery();
            notifyPageState("error");
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            pendingTalk = true;
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_REQUEST);
            return;
        }
        if (!earsRunning) {
            startAlwaysEars();
        }
        if (!earsRunning) {
            notifyPageState("error");
            return;
        }
        lastTalkStart = now;
        // Ears stay open. Button talk shares the same always-on microphone.
        if (web != null) {
            web.evaluateJavascript("window.omegaStopVoice && window.omegaStopVoice('talk');", null);
        }
        synchronized (pttLock) {
            pttPcm.reset();
        }
        recording = true;
        pttSession = true;
        voiceBusy = true;
        notifyPageState("listening");
    }

    private void endTalk() {
        if (recording) {
            recording = false;
        }
    }

    private void startAlwaysEars() {
        if (!running || earsRunning || !earsEnabledSafe()) {
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            return;
        }
        final int minBuf = AudioRecord.getMinBufferSize(SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
        final int bufSize = Math.max(minBuf, 4096);
        try {
            final AudioRecord rec = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,
                    SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, bufSize * 2);
            if (rec.getState() != AudioRecord.STATE_INITIALIZED) {
                rec.release();
                Log.w(TAG, phiDebug("golden ears could not initialize"));
                return;
            }
            rec.startRecording();
            earRecorder = rec;
            earsRunning = true;
            notifyPageState("ears");
            Log.i(TAG, phiDebug("golden ears on"));
            earThread = new Thread(new Runnable() {
                @Override public void run() { earLoop(rec); }
            }, "omega-ears");
            earThread.start();
        } catch (Exception e) {
            earsRunning = false;
            Log.w(TAG, phiDebug("golden ears start failed: " + e));
        }
    }

    private boolean earsEnabledSafe() {
        return running;
    }

    private void earLoop(AudioRecord rec) {
        final int framesPerBlock = 512;
        final byte[] buf = new byte[framesPerBlock * 2];
        final int preRollMax = 13;
        final ArrayList<byte[]> preRoll = new ArrayList<byte[]>();
        ByteArrayOutputStream autoPcm = new ByteArrayOutputStream();
        boolean collecting = false;
        boolean pttActive = false;
        long speechSamples = 0;
        long silenceSamples = 0;
        long pttSpeech = 0;
        long pttSilence = 0;
        try {
            while (running) {
                int n = rec.read(buf, 0, buf.length);
                if (n < 0) {
                    Log.w(TAG, phiDebug("golden ears read error: " + n));
                    break;
                }
                if (n == 0) {
                    if (!running) break;
                    continue;
                }
                double sumsq = 0.0;
                int count = 0;
                for (int i = 0; i + 1 < n; i += 2) {
                    int sample = (buf[i] & 255) | ((buf[i + 1] & 255) << 8);
                    if (sample > 32767) sample -= 65536;
                    double v = sample;
                    sumsq += v * v;
                    count++;
                }
                double rms = count > 0 ? Math.sqrt(sumsq / count) : 0.0;
                // Golden-ratio hearing: adaptive floor (1/phi^2 smoothing)
                // and phi-scaled speech gate, always tracking even while busy.
                double floor = earFloor;
                if (rms < floor * PHI + 160.0) {
                    earFloor += (rms - earFloor) * INV_PHI_SQ;
                }
                double trigger = Math.max(480.0, earFloor * PHI + 180.0);
                double keep = Math.max(260.0, earFloor * PHI + 80.0);
                long now = System.currentTimeMillis();
                byte[] block = new byte[n];
                System.arraycopy(buf, 0, block, 0, n);

                if (recording) {
                    if (!pttActive) {
                        pttActive = true;
                        pttSpeech = 0;
                        pttSilence = 0;
                        synchronized (pttLock) {
                            pttPcm.reset();
                        }
                        preRoll.clear();
                        autoPcm.reset();
                        collecting = false;
                        speechSamples = 0;
                        silenceSamples = 0;
                    }
                    synchronized (pttLock) {
                        pttPcm.write(block, 0, n);
                    }
                    if (rms >= trigger) {
                        pttSpeech += count;
                        pttSilence = 0;
                    } else if (pttSpeech > 0) {
                        pttSilence += count;
                    }
                    if (pttSpeech > 0 && pttSilence >= (long) (SAMPLE_RATE * 1.8)) {
                        recording = false;
                        pttActive = false;
                        finishPttCapture();
                    }
                    continue;
                }
                if (pttActive || pttSession) {
                    pttActive = false;
                    finishPttCapture();
                    earWaitUntil = System.currentTimeMillis() + 700L;
                    continue;
                }

                // Golden-ratio hearing stays open through music and between
                // turns. Only Omega's own speaking/thinking phase settles the
                // ears so she does not answer her own voice.
                boolean busy = speaking || voiceBusy || now < earWaitUntil;
                if (busy) {
                    preRoll.clear();
                    autoPcm.reset();
                    collecting = false;
                    speechSamples = 0;
                    silenceSamples = 0;
                    continue;
                }
                if (!collecting) {
                    preRoll.add(block);
                    while (preRoll.size() > preRollMax) {
                        preRoll.remove(0);
                    }
                    if (rms >= trigger) {
                        collecting = true;
                        speechSamples = count;
                        silenceSamples = 0;
                        autoPcm.reset();
                        for (byte[] b : preRoll) {
                            autoPcm.write(b, 0, b.length);
                        }
                        preRoll.clear();
                        earPhase = (earPhase + GOLDEN_ANGLE) % 360.0;
                        earOnsets++;
                        notifyPageState("ears_listening");
                    }
                } else {
                    autoPcm.write(block, 0, n);
                    if (rms >= keep) {
                        speechSamples += count;
                        silenceSamples = 0;
                    } else {
                        silenceSamples += count;
                    }
                    if (silenceSamples >= (long) (SAMPLE_RATE * 1.6)
                            && speechSamples >= (long) (SAMPLE_RATE * 0.30)) {
                        finishAutoCapture(autoPcm.toByteArray());
                        collecting = false;
                        autoPcm.reset();
                        speechSamples = 0;
                        silenceSamples = 0;
                        earWaitUntil = System.currentTimeMillis() + 700L;
                    } else if (silenceSamples >= (long) (SAMPLE_RATE * 2.2)) {
                        collecting = false;
                        autoPcm.reset();
                        speechSamples = 0;
                        silenceSamples = 0;
                        notifyPageState("ready");
                    }
                }
            }
        } catch (Exception e) {
            Log.w(TAG, phiDebug("golden ears loop failed: " + e));
        } finally {
            earsRunning = false;
            try { rec.stop(); } catch (Exception ignored) {}
            try { rec.release(); } catch (Exception ignored) {}
            if (earRecorder == rec) {
                earRecorder = null;
            }
            Log.i(TAG, phiDebug("golden ears stopped"));
        }
    }

    private void finishPttCapture() {
        pttSession = false;
        byte[] pcm;
        synchronized (pttLock) {
            pcm = pttPcm.toByteArray();
            pttPcm.reset();
        }
        byte[] wav = wavBytes(pcm);
        if (wav.length <= 600) {
            voiceBusy = false;
            notifyPageState("ready");
            return;
        }
        notifyPageState("thinking");
        postVoice(wav, true);
    }

    private void finishAutoCapture(byte[] pcm) {
        byte[] wav = wavBytes(pcm);
        if (wav.length <= 600) {
            voiceBusy = false;
            notifyPageState("ready");
            return;
        }
        markTyreeIntent("speech_onset");
        acquireIntentLocks();
        voiceBusy = true;
        notifyPageState("thinking");
        postVoice(wav, false);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == MIC_REQUEST) {
            boolean granted = grantResults.length > 0
                    && grantResults[0] == PackageManager.PERMISSION_GRANTED;
            if (granted) {
                startAlwaysEars();
                if (pendingTalk) {
                    pendingTalk = false;
                    lastTalkStart = 0;
                    mainHandler.postDelayed(new Runnable() {
                        @Override public void run() { beginTalk(); }
                    }, 450);
                }
            } else {
                pendingTalk = false;
                notifyPageState("error");
            }
        }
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
        for (int i = 0; i < s.length(); i++) {
            out[off + i] = (byte) s.charAt(i);
        }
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

    private void postVoice(final byte[] wav, final boolean manual) {
        /* One carrier attempt only. Delay is +1 fuel; never restart the whole
         * reply or resend the whole WAV on a timer. Partial intent is kept. */
        if (!tyreeIntent) {
            acquireIntentLocks();
            notifyPageState("error");
            return;
        }
        final String relay = currentRelay;
        if (relay == null || relay.isEmpty()) {
            voiceBusy = false;
            notifyPageState("error");
            return;
        }
        io.execute(new Runnable() {
            @Override public void run() {
                HttpURLConnection conn = null;
                boolean ok = false;
                try {
                    URL url = new URL(relay + "/aureon/voice");
                    conn = (HttpURLConnection) url.openConnection();
                    conn.setConnectTimeout(0);
                    conn.setReadTimeout(0);
                    conn.setRequestMethod("POST");
                    conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "audio/wav");
                    if (manual) conn.setRequestProperty("X-Omega-Manual", "1");
                    try {
                        String hw = buildHardwareJson();
                        conn.setRequestProperty("X-Omega-Hardware",
                                Base64.encodeToString(hw.getBytes("UTF-8"), Base64.NO_WRAP));
                    } catch (Exception ignored) {}
                    conn.setFixedLengthStreamingMode(wav.length);
                    OutputStream os = conn.getOutputStream();
                    os.write(wav);
                    os.flush();
                    os.close();
                    int code = conn.getResponseCode();
                    InputStream in = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
                    String body = readStreamingJsonObject(in);
                    if (code == 200) {
                        synchronized (resultLock) {
                            voiceResult = body;
                        }
                        ok = true;
                        notifyPageState("result");
                    } else {
                        Log.w(TAG, phiDebug("omega/voice HTTP " + code + ": " + body));
                    }
                } catch (Exception e) {
                    Log.w(TAG, phiDebug("omega/voice delay is +1 fuel: " + e));
                } finally {
                    if (conn != null) {
                        conn.disconnect();
                    }
                }
                if (!ok) {
                    voiceBusy = false;
                    notifyPageState("error");
                }
            }
        });
    }

    private void registerHardwareSensors() {
        if (sensorManager == null) return;
        int[] types = new int[]{
                Sensor.TYPE_ACCELEROMETER, Sensor.TYPE_GYROSCOPE,
                Sensor.TYPE_MAGNETIC_FIELD, Sensor.TYPE_LIGHT,
                Sensor.TYPE_PROXIMITY, Sensor.TYPE_PRESSURE,
                Sensor.TYPE_STEP_COUNTER, Sensor.TYPE_GRAVITY,
                Sensor.TYPE_LINEAR_ACCELERATION, Sensor.TYPE_ROTATION_VECTOR};
        for (int t : types) {
            try {
                Sensor s = sensorManager.getDefaultSensor(t);
                if (s != null) {
                    sensorManager.registerListener(sensorListener, s, SensorManager.SENSOR_DELAY_NORMAL);
                }
            } catch (Exception ignored) {}
        }
    }

    private String buildHardwareJson() {
        JSONObject root = new JSONObject();
        try {
            JSONObject dev = new JSONObject();
            dev.put("manufacturer", Build.MANUFACTURER);
            dev.put("model", Build.MODEL);
            dev.put("android", Build.VERSION.RELEASE);
            dev.put("sdk", Build.VERSION.SDK_INT);
            root.put("device", dev);
            root.put("battery", batteryJson());
            root.put("display", displayJson());
            root.put("audio", audioJson());
            root.put("memory", memoryJson());
            root.put("storage", storageJson());
            root.put("sensors", sensorsJson());
            root.put("camera", cameraJson());
            root.put("network", networkJson());
            root.put("location", locationJson());
            root.put("permissions", permissionsJson());
            JSONArray controls = new JSONArray();
            controls.put("sensors");
            controls.put("camera_photo");
            controls.put("torch");
            controls.put("volume");
            controls.put("brightness");
            controls.put("vibrate");
            controls.put("microphone");
            controls.put("speaker_tts");
            root.put("controls", controls);
            root.put("ears", earsRunning);
        } catch (Exception e) {
            try { root.put("error", String.valueOf(e)); } catch (Exception ignored) {}
        }
        return root.toString();
    }

    private JSONObject batteryJson() throws Exception {
        JSONObject o = new JSONObject();
        Intent bat = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (bat == null) return o;
        int level = bat.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
        int scale = bat.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
        int pct = scale > 0 ? Math.round(level * 100.0f / scale) : -1;
        int status = bat.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
        o.put("percent", pct);
        o.put("status", status == BatteryManager.BATTERY_STATUS_CHARGING ? "charging"
                : status == BatteryManager.BATTERY_STATUS_FULL ? "full"
                : status == BatteryManager.BATTERY_STATUS_DISCHARGING ? "discharging" : "unknown");
        int plugged = bat.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0);
        o.put("plugged", plugged == BatteryManager.BATTERY_PLUGGED_AC ? "ac"
                : plugged == BatteryManager.BATTERY_PLUGGED_USB ? "usb"
                : plugged == BatteryManager.BATTERY_PLUGGED_WIRELESS ? "wireless" : "none");
        o.put("voltage_mv", bat.getIntExtra(BatteryManager.EXTRA_VOLTAGE, -1));
        o.put("temperature_c", bat.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1) / 10.0);
        o.put("technology", String.valueOf(bat.getStringExtra(BatteryManager.EXTRA_TECHNOLOGY)));
        return o;
    }

    private JSONObject displayJson() throws Exception {
        JSONObject o = new JSONObject();
        android.util.DisplayMetrics dm = getResources().getDisplayMetrics();
        o.put("width_px", dm.widthPixels);
        o.put("height_px", dm.heightPixels);
        o.put("density_dpi", dm.densityDpi);
        int b = Settings.System.getInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, -1);
        if (b >= 0) {
            o.put("brightness_percent", Math.round(b * 100.0f / 255.0f));
        }
        if (lastBrightnessPercent >= 0) {
            o.put("ui_brightness_percent", lastBrightnessPercent);
            o.put("ui_brightness_set", lastBrightnessSet);
            o.put("ui_brightness_error", lastBrightnessError);
        }
        return o;
    }

    private JSONObject audioJson() throws Exception {
        JSONObject o = new JSONObject();
        AudioManager am = (AudioManager) getSystemService(AUDIO_SERVICE);
        if (am == null) return o;
        JSONObject streams = new JSONObject();
        int[] ids = new int[]{AudioManager.STREAM_MUSIC, AudioManager.STREAM_RING,
                AudioManager.STREAM_ALARM, AudioManager.STREAM_VOICE_CALL};
        String[] names = new String[]{"music", "ring", "alarm", "call"};
        for (int i = 0; i < ids.length; i++) {
            JSONObject s = new JSONObject();
            int cur = am.getStreamVolume(ids[i]);
            int max = am.getStreamMaxVolume(ids[i]);
            s.put("current", cur);
            s.put("max", max);
            s.put("percent", max > 0 ? Math.round(cur * 100.0f / max) : 0);
            streams.put(names[i], s);
        }
        o.put("streams", streams);
        o.put("music_active", am.isMusicActive());
        o.put("speakerphone", am.isSpeakerphoneOn());
        return o;
    }

    private JSONObject memoryJson() throws Exception {
        JSONObject o = new JSONObject();
        ActivityManager am = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
        if (am == null) return o;
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        am.getMemoryInfo(mi);
        o.put("total_mb", mi.totalMem / 1048576L);
        o.put("available_mb", mi.availMem / 1048576L);
        o.put("low_memory", mi.lowMemory);
        return o;
    }

    private JSONObject storageJson() throws Exception {
        JSONObject o = new JSONObject();
        StatFs sf = new StatFs(Environment.getDataDirectory().getPath());
        long total = sf.getTotalBytes();
        long free = sf.getAvailableBytes();
        o.put("total_gb", Math.round(total / 1073741824.0 * 10.0) / 10.0);
        o.put("free_gb", Math.round(free / 1073741824.0 * 10.0) / 10.0);
        return o;
    }

    private JSONObject sensorsJson() throws Exception {
        JSONObject o = new JSONObject();
        if (sensorManager == null) return o;
        o.put("total", sensorManager.getSensorList(Sensor.TYPE_ALL).size());
        JSONArray arr = new JSONArray();
        int[] types = new int[]{
                Sensor.TYPE_ACCELEROMETER, Sensor.TYPE_GYROSCOPE,
                Sensor.TYPE_MAGNETIC_FIELD, Sensor.TYPE_LIGHT,
                Sensor.TYPE_PROXIMITY, Sensor.TYPE_PRESSURE,
                Sensor.TYPE_STEP_COUNTER, Sensor.TYPE_GRAVITY,
                Sensor.TYPE_LINEAR_ACCELERATION, Sensor.TYPE_ROTATION_VECTOR};
        synchronized (sensorValues) {
            for (int t : types) {
                Sensor s = sensorManager.getDefaultSensor(t);
                if (s == null) continue;
                JSONObject entry = new JSONObject();
                entry.put("name", s.getName());
                entry.put("type", t);
                float[] v = sensorValues.get(t);
                if (v != null) {
                    JSONArray vals = new JSONArray();
                    for (int i = 0; i < v.length; i++) {
                        vals.put(Math.round(v[i] * 1000.0) / 1000.0);
                    }
                    entry.put("values", vals);
                }
                arr.put(entry);
            }
        }
        o.put("readings", arr);
        return o;
    }

    private JSONObject cameraJson() throws Exception {
        JSONObject o = new JSONObject();
        CameraManager cm = (CameraManager) getSystemService(CAMERA_SERVICE);
        if (cm == null) return o;
        JSONArray arr = new JSONArray();
        String[] ids = cm.getCameraIdList();
        for (String id : ids) {
            try {
                CameraCharacteristics ch = cm.getCameraCharacteristics(id);
                JSONObject c = new JSONObject();
                c.put("id", id);
                Integer facing = ch.get(CameraCharacteristics.LENS_FACING);
                c.put("facing", facing != null && facing == CameraCharacteristics.LENS_FACING_FRONT ? "front" : "back");
                Boolean flash = ch.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                c.put("flash", flash != null && flash);
                arr.put(c);
            } catch (Exception ignored) {}
        }
        o.put("count", arr.length());
        o.put("cameras", arr);
        return o;
    }

    private JSONObject networkJson() throws Exception {
        JSONObject o = new JSONObject();
        ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
        if (cm != null) {
            Network net = cm.getActiveNetwork();
            NetworkCapabilities caps = net == null ? null : cm.getNetworkCapabilities(net);
            o.put("connected", caps != null && caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET));
            o.put("wifi_transport", caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI));
            o.put("cellular_transport", caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR));
        }
        WifiManager wm = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
        if (wm != null) {
            o.put("wifi_enabled", wm.isWifiEnabled());
            try {
                WifiInfo wi = wm.getConnectionInfo();
                if (wi != null) {
                    int ip = wi.getIpAddress();
                    o.put("wifi_ip", String.format(Locale.US, "%d.%d.%d.%d",
                            ip & 0xff, (ip >> 8) & 0xff, (ip >> 16) & 0xff, (ip >> 24) & 0xff));
                    o.put("wifi_ssid", String.valueOf(wi.getSSID()));
                    o.put("wifi_rssi", wi.getRssi());
                    o.put("wifi_link_mbps", wi.getLinkSpeed());
                }
            } catch (Exception ignored) {}
        }
        return o;
    }

    private JSONObject locationJson() throws Exception {
        JSONObject o = new JSONObject();
        boolean fine = checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)
                == PackageManager.PERMISSION_GRANTED;
        o.put("permission", fine);
        if (!fine) return o;
        LocationManager lm = (LocationManager) getSystemService(LOCATION_SERVICE);
        if (lm == null) return o;
        Location best = null;
        for (String provider : lm.getProviders(true)) {
            try {
                Location l = lm.getLastKnownLocation(provider);
                if (l != null && (best == null || l.getTime() > best.getTime())) best = l;
            } catch (Exception ignored) {}
        }
        if (best != null) {
            o.put("available", true);
            o.put("latitude", best.getLatitude());
            o.put("longitude", best.getLongitude());
            o.put("accuracy_m", best.getAccuracy());
            o.put("provider", best.getProvider());
        } else {
            o.put("available", false);
        }
        return o;
    }

    private JSONObject permissionsJson() throws Exception {
        JSONObject o = new JSONObject();
        o.put("microphone", checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED);
        o.put("camera", checkSelfPermission(Manifest.permission.CAMERA)
                == PackageManager.PERMISSION_GRANTED);
        o.put("location", checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)
                == PackageManager.PERMISSION_GRANTED);
        return o;
    }

    private String findTorchCamera(CameraManager cm) {
        if (cm == null) return null;
        try {
            String fallback = null;
            for (String id : cm.getCameraIdList()) {
                CameraCharacteristics ch = cm.getCameraCharacteristics(id);
                Boolean flash = ch.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                if (flash == null || !flash) continue;
                if (fallback == null) fallback = id;
                Integer facing = ch.get(CameraCharacteristics.LENS_FACING);
                if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) return id;
            }
            return fallback;
        } catch (Exception e) {
            return null;
        }
    }

    private String findCameraId(CameraManager cm, boolean preferBack) {
        if (cm == null) return null;
        try {
            String[] ids = cm.getCameraIdList();
            if (ids == null || ids.length == 0) return null;
            if (preferBack) {
                for (String id : ids) {
                    CameraCharacteristics ch = cm.getCameraCharacteristics(id);
                    Integer facing = ch.get(CameraCharacteristics.LENS_FACING);
                    if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) return id;
                }
            }
            return ids[0];
        } catch (Exception e) {
            return null;
        }
    }

    private Size chooseJpegSize(Size[] sizes) {
        if (sizes == null || sizes.length == 0) return null;
        Size best = null;
        long bestArea = Long.MAX_VALUE;
        long limit = 4000000L;
        for (Size s : sizes) {
            long area = (long)s.getWidth() * s.getHeight();
            if (area <= limit && area > 0 && (best == null || area > bestArea)) {
                best = s;
                bestArea = area;
            }
        }
        if (best != null) return best;
        for (Size s : sizes) {
            long area = (long)s.getWidth() * s.getHeight();
            if (best == null || area < bestArea) {
                best = s;
                bestArea = area;
            }
        }
        return best;
    }

    private void failPhoto(String msg) {
        synchronized (photoLock) {
            if (photoWaiting) {
                photoResult = msg;
                photoWaiting = false;
                photoLock.notifyAll();
            }
        }
        CameraDevice cam = activeCamera;
        if (cam != null) {
            try { cam.close(); } catch (Exception ignored) {}
            activeCamera = null;
        }
    }

    private String capturePhotoBlocking() {
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            runOnUiThread(new Runnable() {
                @Override public void run() {
                    requestPermissions(new String[]{Manifest.permission.CAMERA}, HARDWARE_PERMISSION_REQUEST);
                }
            });
            return "CAMERA_PERMISSION_REQUESTED";
        }
        final CameraManager cm = (CameraManager) getSystemService(CAMERA_SERVICE);
        final String camId = findCameraId(cm, true);
        if (cm == null || camId == null) return "NO_CAMERA";
        ImageReader reader = null;
        try {
            CameraCharacteristics ch = cm.getCameraCharacteristics(camId);
            StreamConfigurationMap map = ch.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
            Size[] sizes = map == null ? null : map.getOutputSizes(ImageFormat.JPEG);
            final Size best = chooseJpegSize(sizes);
            if (best == null) return "NO_JPEG_SIZE";
            File dir = getExternalFilesDir(Environment.DIRECTORY_PICTURES);
            if (dir == null) dir = getFilesDir();
            if (!dir.exists()) dir.mkdirs();
            final File outFile = new File(dir, "r1_photo_" + System.currentTimeMillis() + ".jpg");
            reader = ImageReader.newInstance(best.getWidth(), best.getHeight(), ImageFormat.JPEG, 2);
            final ImageReader finalReader = reader;
            reader.setOnImageAvailableListener(new ImageReader.OnImageAvailableListener() {
                @Override public void onImageAvailable(ImageReader r) {
                    Image img = null;
                    try {
                        img = r.acquireNextImage();
                        ByteBuffer buf = img.getPlanes()[0].getBuffer();
                        byte[] bytes = new byte[buf.remaining()];
                        buf.get(bytes);
                        FileOutputStream fos = new FileOutputStream(outFile);
                        fos.write(bytes);
                        fos.close();
                        synchronized (photoLock) {
                            photoResult = outFile.getAbsolutePath();
                            photoWaiting = false;
                            photoLock.notifyAll();
                        }
                        Log.i(TAG, phiDebug("hardware photo saved " + bytes.length + " bytes"));
                    } catch (Exception e) {
                        synchronized (photoLock) {
                            photoResult = "PHOTO_ERROR:" + e;
                            photoWaiting = false;
                            photoLock.notifyAll();
                        }
                    } finally {
                        if (img != null) try { img.close(); } catch (Exception ignored) {}
                        try { finalReader.close(); } catch (Exception ignored) {}
                    }
                }
            }, mainHandler);
            synchronized (photoLock) {
                photoResult = "";
                photoWaiting = true;
            }
            final ImageReader sessionReader = reader;
            cm.openCamera(camId, new CameraDevice.StateCallback() {
                @Override public void onOpened(CameraDevice camera) {
                    activeCamera = camera;
                    try {
                        final CaptureRequest.Builder req = camera.createCaptureRequest(CameraDevice.TEMPLATE_STILL_CAPTURE);
                        req.addTarget(sessionReader.getSurface());
                        camera.createCaptureSession(Arrays.asList(sessionReader.getSurface()),
                                new CameraCaptureSession.StateCallback() {
                                    @Override public void onConfigured(CameraCaptureSession session) {
                                        try {
                                            req.set(CaptureRequest.CONTROL_MODE, CaptureRequest.CONTROL_MODE_AUTO);
                                            session.capture(req.build(), null, mainHandler);
                                        } catch (Exception e) {
                                            failPhoto("CAPTURE_ERROR:" + e);
                                        }
                                    }
                                    @Override public void onConfigureFailed(CameraCaptureSession session) {
                                        failPhoto("SESSION_FAILED");
                                    }
                                }, mainHandler);
                    } catch (Exception e) {
                        failPhoto("REQUEST_ERROR:" + e);
                    }
                }
                @Override public void onDisconnected(CameraDevice camera) {
                    try { camera.close(); } catch (Exception ignored) {}
                }
                @Override public void onError(CameraDevice camera, int error) {
                    failPhoto("CAMERA_ERROR:" + error);
                }
            }, mainHandler);
            synchronized (photoLock) {
                long end = System.currentTimeMillis() + 9000;
                while (photoWaiting && System.currentTimeMillis() < end) {
                    photoLock.wait(Math.max(50, end - System.currentTimeMillis()));
                }
                if (photoWaiting) {
                    photoWaiting = false;
                    photoResult = "PHOTO_TIMEOUT";
                }
                String out = photoResult;
                CameraDevice cam = activeCamera;
                if (cam != null) {
                    try { cam.close(); } catch (Exception ignored) {}
                    activeCamera = null;
                }
                return out;
            }
        } catch (Exception e) {
            return "PHOTO_ERROR:" + e;
        } finally {
            if (reader != null) {
                try { reader.close(); } catch (Exception ignored) {}
            }
        }
    }

    /* Read one complete JSON object as it arrives. The relay sends sentence
     * one immediately; never wait for a full reply, full WAV, or EOF. */
    private static String readStreamingJsonObject(InputStream in) throws Exception {
        if (in == null) return "";
        java.io.ByteArrayOutputStream raw = new java.io.ByteArrayOutputStream();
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
                        if (depth == 0) {
                            return new String(raw.toByteArray(), "UTF-8");
                        }
                    }
                }
            }
        }
        return new String(raw.toByteArray(), "UTF-8");
    }

    private static String readAll(InputStream in) throws Exception {
        if (in == null) {
            return "";
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) {
            out.write(buf, 0, n);
        }
        in.close();
        return out.toString("UTF-8");
    }

    private void startDiscovery() {
        /* Explicit intent only. One discovery pass, no repeating poll, and the
         * multicast radio lock releases as soon as that pass completes. */
        if (!tyreeIntent) {
            wakeLockAcquisitionsWithoutIntent += 1;
            return;
        }
        final WifiManager wm = (WifiManager) getApplicationContext()
                .getSystemService(WIFI_SERVICE);
        if (wm != null) {
            try {
                if (multicastLock == null) {
                    multicastLock = wm.createMulticastLock("omega-discovery");
                    multicastLock.setReferenceCounted(false);
                }
                if (!multicastLock.isHeld()) multicastLock.acquire();
            } catch (Exception e) {
                Log.w(TAG, phiDebug("multicast lock failed: " + e));
            }
        }
        scheduler = Executors.newSingleThreadScheduledExecutor();
        scheduler.schedule(new Runnable() {
            @Override
            public void run() {
                try {
                    discoverAndApply();
                } finally {
                    runOnUiThread(new Runnable() {
                        @Override public void run() {
                            if (multicastLock != null && multicastLock.isHeld()) {
                                multicastLock.release();
                            }
                        }
                    });
                }
            }
        }, 0, TimeUnit.MILLISECONDS);
    }

    private void discoverAndApply() {
        if (!running) {
            return;
        }
        String found = discoverUdp();
        String saved = prefs.getString("relay_url", "");
        if (found == null && saved != null && !saved.isEmpty() && relayHealthy(saved)) {
            found = saved;
        }
        if (found == null) {
            found = scanSubnet();
        }
        final String result = found == null ? "" : found;
        if (result.isEmpty()) {
            // Keep the current relay page and saved relay. A missed discovery
            // check must not reset the app to the offline asset page.
            return;
        }
        if (!result.equals(currentRelay)) {
            Log.i(TAG, phiDebug("found relay: " + result));
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    applyRelay(result);
                }
            });
        }
    }

    private boolean relayHealthy(String base) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(base + "/health");
            conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(1200);
            conn.setReadTimeout(1500);
            conn.setRequestMethod("GET");
            if (conn.getResponseCode() != 200) {
                return false;
            }
            InputStream in = conn.getInputStream();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[2048];
            int n;
            int total = 0;
            while ((n = in.read(buf)) > 0 && total < 1048576) {
                out.write(buf, 0, n);
                total += n;
            }
            in.close();
            String body = out.toString("UTF-8");
            return body.contains("\"r1_entity\"")
                    || body.contains("omega_autonomous")
                    || body.contains("Omega");
        } catch (Exception e) {
            return false;
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private String discoverUdp() {
        DatagramSocket sock = null;
        try {
            sock = new DatagramSocket();
            sock.setBroadcast(true);
            sock.setSoTimeout(700);
            ArrayList<InetAddress> targets = new ArrayList<InetAddress>();
            targets.add(InetAddress.getByName("255.255.255.255"));
            try {
                InetAddress group = InetAddress.getByName(MULTICAST_GROUP);
                if (!targets.contains(group)) {
                    targets.add(group);
                }
            } catch (Exception ignored) {
            }
            try {
                Enumeration<NetworkInterface> ifaces = NetworkInterface.getNetworkInterfaces();
                while (ifaces != null && ifaces.hasMoreElements()) {
                    NetworkInterface ni = ifaces.nextElement();
                    if (!ni.isUp() || ni.isLoopback()) {
                        continue;
                    }
                    for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                        InetAddress b = ia.getBroadcast();
                        if (b != null && !targets.contains(b)) {
                            targets.add(b);
                        }
                    }
                }
            } catch (Exception ignored) {
            }
            byte[] probe = PROBE.getBytes("UTF-8");
            byte[] recv = new byte[1024];
            for (int attempt = 0; attempt < 3; attempt++) {
                for (InetAddress target : targets) {
                    try {
                        sock.send(new DatagramPacket(probe, probe.length, target, DISCOVERY_PORT));
                    } catch (Exception ignored) {
                    }
                }
                long deadline = System.currentTimeMillis() + 900;
                while (System.currentTimeMillis() < deadline) {
                    try {
                        DatagramPacket packet = new DatagramPacket(recv, recv.length);
                        sock.receive(packet);
                        String msg = new String(packet.getData(), 0, packet.getLength(), "UTF-8");
                        JSONObject obj = new JSONObject(msg);
                        if (!"ultima-relay".equals(obj.optString("service"))) {
                            continue;
                        }
                        String url = obj.optString("relay_url", "");
                        if (url.isEmpty()) {
                            String host = obj.optString("host", "");
                            int port = obj.optInt("port", 8088);
                            if (!host.isEmpty()) {
                                url = "http://" + host + ":" + port;
                            }
                        }
                        if ((url.startsWith("http://") || url.startsWith("https://"))
                                && relayHealthy(url)) {
                            return url;
                        }
                    } catch (SocketTimeoutException te) {
                        break;
                    } catch (Exception ignored) {
                    }
                }
            }
        } catch (Exception e) {
            Log.w(TAG, phiDebug("udp discovery failed: " + e));
        } finally {
            if (sock != null) {
                sock.close();
            }
        }
        return null;
    }

    private String scanSubnet() {
        int subnetBase = -1;
        int subnetHosts = 0;
        try {
            Enumeration<NetworkInterface> ifaces = NetworkInterface.getNetworkInterfaces();
            while (ifaces != null && ifaces.hasMoreElements()) {
                NetworkInterface ni = ifaces.nextElement();
                if (!ni.isUp() || ni.isLoopback()) {
                    continue;
                }
                for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    InetAddress addr = ia.getAddress();
                    if (addr == null || addr.isLoopbackAddress()
                            || !(addr instanceof Inet4Address)) {
                        continue;
                    }
                    int prefix = ia.getNetworkPrefixLength();
                    if (prefix < 20 || prefix > 30) {
                        continue;
                    }
                    byte[] ip = addr.getAddress();
                    int value = ((ip[0] & 255) << 24) | ((ip[1] & 255) << 16)
                            | ((ip[2] & 255) << 8) | (ip[3] & 255);
                    int mask = 0xFFFFFFFF << (32 - prefix);
                    int network = value & mask;
                    int count = 1 << (32 - prefix);
                    subnetBase = network;
                    subnetHosts = Math.min(254, count - 2);
                    break;
                }
                if (subnetBase >= 0) {
                    break;
                }
            }
        } catch (Exception ignored) {
        }
        if (subnetBase < 0 || subnetHosts <= 0) {
            return null;
        }
        final int base = subnetBase;
        ExecutorService pool = Executors.newFixedThreadPool(32);
        CompletionService<String> completion = new ExecutorCompletionService<String>(pool);
        try {
            for (int i = 1; i <= subnetHosts; i++) {
                final String baseUrl = "http://" + ipString(base + i) + ":8088";
                completion.submit(new Callable<String>() {
                    @Override
                    public String call() {
                        return relayHealthy(baseUrl) ? baseUrl : null;
                    }
                });
            }
            long deadline = System.currentTimeMillis() + 12000;
            int remaining = subnetHosts;
            while (remaining > 0 && System.currentTimeMillis() < deadline) {
                Future<String> f = completion.poll(300, TimeUnit.MILLISECONDS);
                if (f == null) {
                    continue;
                }
                remaining--;
                try {
                    String result = f.get();
                    if (result != null) {
                        return result;
                    }
                } catch (Exception ignored) {
                }
            }
        } catch (Exception ignored) {
        } finally {
            pool.shutdownNow();
        }
        return null;
    }

    private static String ipString(int value) {
        return ((value >>> 24) & 255) + "." + ((value >>> 16) & 255) + "."
                + ((value >>> 8) & 255) + "." + (value & 255);
    }

    private void hideSystemUi() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            hideSystemUi();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        hideSystemUi();
        if (web != null) {
            web.onResume();
        }
        if (!earsRunning && checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED) {
            startAlwaysEars();
        }
    }

    @Override
    protected void onPause() {
        recording = false;
        if (web != null) {
            web.onPause();
        }
        super.onPause();
    }

    @Override
    public void onBackPressed() {
        // This device's home is Omega.
    }

    @Override
    protected void onDestroy() {
        running = false;
        recording = false;
        earsRunning = false;
        mainHandler.removeCallbacks(earsWatchdog);
        if (earRecorder != null) {
            try { earRecorder.stop(); } catch (Exception ignored) {}
        }
        if (sensorManager != null) {
            try { sensorManager.unregisterListener(sensorListener); } catch (Exception ignored) {}
        }
        if (activeCamera != null) {
            try { activeCamera.close(); } catch (Exception ignored) {}
            activeCamera = null;
        }
        if (scheduler != null) {
            scheduler.shutdownNow();
        }
        io.shutdownNow();
        if (multicastLock != null && multicastLock.isHeld()) {
            multicastLock.release();
        }
        if (wifiLock != null && wifiLock.isHeld()) {
            wifiLock.release();
        }
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        if (tts != null) {
            try {
                tts.stop();
                tts.shutdown();
            } catch (Exception ignored) {}
            tts = null;
        }
        if (web != null) {
            web.destroy();
        }
        super.onDestroy();
    }
}
