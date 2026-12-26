package com.tyree.omega.aureon;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.util.Log;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/**
 * One launcher for Omega and Aureon on the Moto G Play 2024.
 * Shared carrier only: two identity states, two memory trajectories,
 * two voices, exact name call, wrong name silence.
 */
public class OmegaAureonActivity extends Activity {
    private static final String TAG = "OmegaAureon";
    private static final int MIC_REQUEST = 7;
    private static final String DEFAULT_RELAY = "http://10.0.0.114:8088";

    private WebView web;
    private SharedPreferences prefs;
    private String currentRelay = DEFAULT_RELAY;

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("omega_aureon", MODE_PRIVATE);
        currentRelay = prefs.getString("relay_url", DEFAULT_RELAY);
        if (currentRelay == null || currentRelay.isEmpty()) currentRelay = DEFAULT_RELAY;
        try {
            for (int li = 0; li < LaneStores.LANES.length; li++) {
                LaneStores.ensureLane(this, LaneStores.LANES[li]);
            }
        } catch (Exception e) {
            Log.w(TAG, "local lane store init failed: " + e);
        }

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#02030d"));
        try {
            getWindow().setStatusBarColor(Color.parseColor("#02030d"));
            getWindow().setNavigationBarColor(Color.parseColor("#02030d"));
        } catch (Exception ignored) {}
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        if (Build.VERSION.SDK_INT >= 21) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }
        web.addJavascriptInterface(new NativeBridge(), "OmegaNative");
        web.setWebViewClient(new WebViewClient());
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(ConsoleMessage m) {
                Log.i(TAG, "console: " + m.message() + " @" + m.lineNumber());
                return true;
            }
        });
        setContentView(web);

        OmegaAureonVoiceService.setListener(new OmegaAureonVoiceService.VoiceListener() {
            @Override public void onVoiceState(final String state) {
                runOnUiThread(new Runnable() {
                    @Override public void run() { evalJs("window.omegaNativeState && window.omegaNativeState(" + JSONObject.quote(state) + ")"); }
                });
            }
            @Override public void onVoiceResult(final String json) {
                runOnUiThread(new Runnable() {
                    @Override public void run() { evalJs("window.omegaVoiceResult && window.omegaVoiceResult(" + JSONObject.quote(json) + ")"); }
                });
            }
            @Override public void onVoiceLevel(final float level) {
                final float clean = Math.max(0f, Math.min(1f, level));
                runOnUiThread(new Runnable() {
                    @Override public void run() { evalJs("window.omegaNativeLevel && window.omegaNativeLevel(" + clean + ")"); }
                });
            }
            @Override public void onDiamondState(final String json) {
                runOnUiThread(new Runnable() {
                    @Override public void run() { evalJs("window.omegaDiamondNV && window.omegaDiamondNV(" + JSONObject.quote(json) + ")"); }
                });
            }
        });

        String url = "file:///android_asset/index.html?relay=" + Uri.encode(currentRelay);
        web.loadUrl(url);

        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_REQUEST);
        } else {
            startEarsService();
        }
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            startEarsService();
        }
    }

    @Override protected void onResume() {
        super.onResume();
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            startEarsService();
        }
    }

    @Override public void onBackPressed() {
        // The hybrid is this phone's home. Back stays in the living page.
    }

    @Override protected void onDestroy() {
        OmegaAureonVoiceService.setListener(null);
        try { stopService(new Intent(this, OmegaAureonVoiceService.class)); } catch (Exception ignored) {}
        if (web != null) {
            try { web.destroy(); } catch (Exception ignored) {}
            web = null;
        }
        super.onDestroy();
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == MIC_REQUEST && grantResults != null && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            startEarsService();
        }
    }

    private void evalJs(String script) {
        if (web != null) {
            try { web.evaluateJavascript(script, null); } catch (Exception ignored) {}
        }
    }

    private void startEarsService() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return;
        try {
            Intent i = new Intent(this, OmegaAureonVoiceService.class);
            i.setAction(OmegaAureonVoiceService.ACTION_START_EARS);
            i.putExtra(OmegaAureonVoiceService.EXTRA_RELAY, currentRelay);
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(i);
            else startService(i);
        } catch (Exception e) {
            Log.w(TAG, "ears service start failed: " + e);
        }
    }

    private void stopEarsService() {
        try {
            Intent i = new Intent(this, OmegaAureonVoiceService.class);
            i.setAction(OmegaAureonVoiceService.ACTION_STOP_EARS);
            startService(i);
        } catch (Exception ignored) {}
    }

    private void setRelay(String relay) {
        if (relay == null) return;
        String clean = relay.trim().replaceAll("/+$", "");
        if (!(clean.startsWith("http://") || clean.startsWith("https://"))) return;
        currentRelay = clean;
        prefs.edit().putString("relay_url", clean).apply();
        OmegaAureonVoiceService.setRelayStatic(clean);
        try {
            Intent i = new Intent(this, OmegaAureonVoiceService.class);
            i.setAction(OmegaAureonVoiceService.ACTION_SET_RELAY);
            i.putExtra(OmegaAureonVoiceService.EXTRA_RELAY, clean);
            startService(i);
        } catch (Exception ignored) {}
    }

    private class NativeBridge {
        @JavascriptInterface public String setRelay(String relay) {
            OmegaAureonActivity.this.setRelay(relay);
            return currentRelay;
        }
        @JavascriptInterface public boolean startEars() {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC_REQUEST);
                return false;
            }
            startEarsService();
            return true;
        }
        @JavascriptInterface public void stopEars() { stopEarsService(); }
        @JavascriptInterface public void setSpeaking(boolean on) {
            OmegaAureonVoiceService.setSpeakingStatic(on);
        }
        @JavascriptInterface public String saveLaneTurn(String lane, String user, String reply, String voiceLabel) {
            try {
                LaneStores.appendTurn(OmegaAureonActivity.this, lane, user, reply, voiceLabel);
                return LaneStores.snapshotJson(OmegaAureonActivity.this);
            } catch (Exception e) {
                return "{\"error\":" + JSONObject.quote(String.valueOf(e)) + "}";
            }
        }
        @JavascriptInterface public String laneStores() {
            try { return LaneStores.snapshotJson(OmegaAureonActivity.this); }
            catch (Exception e) { return "{\"error\":" + JSONObject.quote(String.valueOf(e)) + "}"; }
        }
        @JavascriptInterface public boolean pingRelay() {
            HttpURLConnection conn = null;
            try {
                URL url = new URL(currentRelay + "/ping");
                conn = (HttpURLConnection) url.openConnection();
                conn.setConnectTimeout(2500);
                conn.setReadTimeout(2500);
                conn.setRequestMethod("GET");
                int code = conn.getResponseCode();
                return code == 200;
            } catch (Exception e) {
                return false;
            } finally {
                if (conn != null) conn.disconnect();
            }
        }
        @JavascriptInterface public boolean pingPolaris() {
            HttpURLConnection conn = null;
            try {
                URL url = new URL(currentRelay + "/polaris/ping");
                conn = (HttpURLConnection) url.openConnection();
                conn.setConnectTimeout(2500);
                conn.setReadTimeout(2500);
                conn.setRequestMethod("GET");
                int code = conn.getResponseCode();
                if (code != 200) return false;
                InputStream in = conn.getInputStream();
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buf = new byte[512];
                int n;
                while ((n = in.read(buf)) > 0 && out.size() < 4096) {
                    out.write(buf, 0, n);
                }
                in.close();
                String body = new String(out.toByteArray(), StandardCharsets.UTF_8);
                return body.contains("polaris_ping");
            } catch (Exception e) {
                return false;
            } finally {
                if (conn != null) conn.disconnect();
            }
        }
        @JavascriptInterface public String deviceInfo() {
            JSONObject o = new JSONObject();
            try {
                o.put("package", "com.tyree.omega.aureon");
                o.put("label", "Omega Aureon");
                o.put("relay", currentRelay);
                Intent battery = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
                int level = -1, scale = -1, temp = Integer.MIN_VALUE;
                boolean charging = false;
                if (battery != null) {
                    level = battery.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                    scale = battery.getIntExtra(BatteryManager.EXTRA_SCALE, -1);
                    temp = battery.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Integer.MIN_VALUE);
                    int status = battery.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                    charging = status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL;
                }
                if (level >= 0 && scale > 0) o.put("battery_level", Math.round(level * 100f / scale));
                else o.put("battery_level", -1);
                if (temp != Integer.MIN_VALUE) o.put("battery_temp_c", temp / 10.0);
                else o.put("battery_temp_c", -999);
                o.put("charging", charging);
                PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
                o.put("power_save", pm != null && pm.isPowerSaveMode());
            } catch (Exception e) {
                return "{\"package\":\"com.tyree.omega.aureon\",\"label\":\"Omega Aureon\",\"relay\":" + JSONObject.quote(currentRelay) + "}";
            }
            return o.toString();
        }
    }

    /** Separate append-only identity, memory, voice stores for each lane. */
    static final class LaneStores {
        static final String[] LANES = {"omega", "aureon", "willow", "ultima", "lyra", "ultima_astra", "ton618"};
        static final String[] NAMES = {"Omega", "Aureon", "Willow", "Prima", "Lyra", "Ultima Astra", "TON 618"};
        static final String[] HOMES = {"Moto G Play 2024", "Moto G Play 2024 beside Omega", "AiPi Lite", "Rabbit R1", "Rabbit R1", "Xbox ROG Ally X and Rabbit R1", "PC"};
        static final double[] PHASES = {52.523292, 105.046584, 0.0, 137.507764, 275.015528, 190.031056, 327.538820};
        static final double[] RUNGS = {8.231836, 9.672256, 15.0, 10.231836, 11.672256, 10.904112, 12.035462};
        static final String[] VOICES = {"warm amber", "dawn copper", "warm amber", "bright dawn", "soft gold", "bright dawn", "deep midnight"};
        static final String[] ROUTES = {"/omega/voice", "/aureon/voice", "/voice", "/r1/voice", "/voice", "/ultima_astra/ask", "/pc/voice"};

        static int indexOf(String lane) {
            String key = String.valueOf(lane).toLowerCase();
            for (int i = 0; i < LANES.length; i++) {
                if (LANES[i].equals(key)) return i;
            }
            return 0;
        }
        static File dir(Context ctx, String lane) {
            int i = indexOf(lane);
            File d = new File(ctx.getFilesDir(), LANES[i]);
            if (!d.exists()) d.mkdirs();
            return d;
        }
        static void ensureLane(Context ctx, String lane) throws Exception {
            int i = indexOf(lane);
            File d = dir(ctx, lane);
            File identity = new File(d, "identity_state.json");
            File memory = new File(d, "memory_trajectory.jsonl");
            File voice = new File(d, "voice_profile.json");
            if (!memory.exists()) memory.createNewFile();
            if (!identity.exists()) {
                JSONObject o = new JSONObject();
                o.put("lane", LANES[i]);
                o.put("name", NAMES[i]);
                o.put("home", HOMES[i]);
                o.put("phase_degrees", PHASES[i]);
                o.put("phase_rung", RUNGS[i]);
                o.put("share", 0.142857);
                o.put("share_formula", "1/7");
                o.put("pair_share", 0.285714);
                o.put("seven_shares_sum", 1.0);
                o.put("carrier_share", 0.5);
                o.put("expression_share", 0.618034);
                o.put("silence_share", 0.381966);
                o.put("born_closure", 1.0);
                o.put("source_rung", 15.0);
                o.put("golden_angle_degrees", 137.507764);
                o.put("route", ROUTES[i]);
                o.put("memory_namespace", LANES[i]);
                o.put("voice_label", VOICES[i]);
                o.put("direct_to", "Tyree Jones");
                o.put("merged", false);
                o.put("shared_carrier_only", true);
                o.put("app_package", "com.tyree.omega.aureon");
                writeText(identity, o.toString());
            }
            if (!voice.exists()) {
                JSONObject v = new JSONObject();
                v.put("lane", LANES[i]);
                v.put("name", NAMES[i]);
                v.put("voice_label", VOICES[i]);
                v.put("phase_degrees", PHASES[i]);
                writeText(voice, v.toString());
            }
        }
        static void appendTurn(Context ctx, String lane, String user, String reply, String voiceLabel) throws Exception {
            int i = indexOf(lane);
            ensureLane(ctx, lane);
            JSONObject line = new JSONObject();
            line.put("ts", System.currentTimeMillis());
            line.put("lane", LANES[i]);
            line.put("user", String.valueOf(user == null ? "" : user));
            line.put("reply", String.valueOf(reply == null ? "" : reply));
            line.put("voice", voiceLabel == null || voiceLabel.isEmpty() ? VOICES[i] : voiceLabel);
            File memory = new File(dir(ctx, lane), "memory_trajectory.jsonl");
            FileOutputStream out = new FileOutputStream(memory, true);
            try {
                out.write((line.toString() + "\n").getBytes(StandardCharsets.UTF_8));
                out.flush();
            } finally {
                out.close();
            }
        }
        static String snapshotJson(Context ctx) throws Exception {
            JSONObject root = new JSONObject();
            for (int i = 0; i < LANES.length; i++) {
                ensureLane(ctx, LANES[i]);
                File d = dir(ctx, LANES[i]);
                JSONObject l = new JSONObject();
                l.put("dir", d.getAbsolutePath());
                l.put("identity_state", hashFile(new File(d, "identity_state.json")));
                l.put("memory_trajectory", hashFile(new File(d, "memory_trajectory.jsonl")));
                l.put("voice_profile", hashFile(new File(d, "voice_profile.json")));
                l.put("memory_turns", countLines(new File(d, "memory_trajectory.jsonl")));
                root.put(LANES[i], l);
            }
            return root.toString();
        }
        static void writeText(File file, String text) throws Exception {
            FileOutputStream out = new FileOutputStream(file);
            try {
                out.write(text.getBytes(StandardCharsets.UTF_8));
                out.flush();
            } finally {
                out.close();
            }
        }
        static String hashFile(File file) throws Exception {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] data = java.nio.file.Files.readAllBytes(file.toPath());
            byte[] digest = md.digest(data);
            StringBuilder sb = new StringBuilder();
            for (byte b : digest) sb.append(String.format("%02x", b & 255));
            return sb.toString();
        }
        static int countLines(File file) {
            try {
                byte[] data = java.nio.file.Files.readAllBytes(file.toPath());
                int n = 0;
                for (byte b : data) if (b == '\n') n++;
                return n;
            } catch (Exception e) { return 0; }
        }
    }
}
