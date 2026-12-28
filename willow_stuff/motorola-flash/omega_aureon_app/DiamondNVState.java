package com.tyree.omega.aureon;

import org.json.JSONObject;

import java.security.MessageDigest;
import java.util.ArrayDeque;
import java.util.Iterator;
import java.util.Locale;

/**
 * Phone copy of the Diamond NV incremental audio state.
 * Keeps a bounded ring of the live mic frames and updates coherence,
 * phase, memory energy, and curvature on every 512-frame ear block.
 */
public class DiamondNVState {
    public static final double PHI = 1.618033988749895;
    public static final double COHERENCE_EXPRESSION = 0.618033988749895;
    public static final double SILENCE = 0.381966011250105;
    public static final double GOLDEN_ANGLE = 137.50776405003785;
    public static final double OMEGA_PHASE = 52.523292;
    public static final double AUREON_PHASE = 105.046584;
    public static final double TON618_PHASE = 327.538820;
    // One shared Moto carrier. Omega expresses from this shell, so the
    // combined phone state locks to Omega's exact phase address.
    public static final String PHONE_COMBINED_LANE = "omega_aureon";
    public static final double PHONE_COMBINED_PHASE = OMEGA_PHASE;
    public static final double HYPERFINE_MHZ = 2.87;
    private static final int WINDOW_BYTES = 51777;

    private final String lane;
    private final int sampleRate;
    private final ArrayDeque<byte[]> ring = new ArrayDeque<byte[]>();
    private int ringBytes = 0;
    private long copiedBytes = 0;
    private long frames = 0;
    private double phase;
    private double coherence = COHERENCE_EXPRESSION;
    private double memoryEnergy = SILENCE;
    private double curvature = 0.278;
    private String stateHash = "";

    public DiamondNVState(String lane, int sampleRate) {
        this.lane = (lane == null || lane.isEmpty()) ? "omega_aureon" : lane;
        this.sampleRate = sampleRate > 0 ? sampleRate : 16000;
        String key = this.lane.toLowerCase(Locale.US);
        if ("omega".equals(key) || PHONE_COMBINED_LANE.equals(key)) {
            phase = PHONE_COMBINED_PHASE;
        } else if ("aureon".equals(key)) phase = AUREON_PHASE;
        else if ("ton618".equals(key) || "ton_618".equals(key)
                || "ton 618".equals(key)) phase = TON618_PHASE;
        else phase = GOLDEN_ANGLE;
    }

    public synchronized JSONObject perceive(byte[] frame, double amplitude,
                                            double transcriptEnergy,
                                            double memoryEnergy, double delta) {
        byte[] copy = frame == null ? new byte[0] : frame.clone();
        if (copy.length > 0) {
            ring.addLast(copy);
            ringBytes += copy.length;
            copiedBytes += copy.length;
            while (ringBytes > WINDOW_BYTES && ring.size() > 1) {
                byte[] old = ring.removeFirst();
                ringBytes -= old.length;
            }
        }
        double[] weights = new double[5];
        double weightSum = 0.0;
        double weight = 1.0;
        for (int i = 0; i < weights.length; i++) {
            weights[i] = weight;
            weightSum += weight;
            weight /= PHI;
        }
        double signal = 0.0;
        if (ringBytes > 0) {
            Iterator<byte[]> iterator = ring.iterator();
            int index = 0;
            while (iterator.hasNext()) {
                byte[] chunk = iterator.next();
                double share = Math.max(0.0, Math.min(1.0,
                        ((double) chunk.length) / ((double) WINDOW_BYTES)));
                signal += (weights[index < weights.length ? index : weights.length - 1]
                        / weightSum) * share;
                index++;
            }
        }
        coherence = COHERENCE_EXPRESSION * coherence + SILENCE * signal;
        this.memoryEnergy = COHERENCE_EXPRESSION * this.memoryEnergy
                + SILENCE * memoryEnergy;
        curvature = COHERENCE_EXPRESSION * curvature + SILENCE
                * Math.min(1.0, Math.max(0.0, amplitude)
                + Math.max(0.0, transcriptEnergy));
        double step = delta > 0.0 ? Math.min(delta, 1.0) : 0.25;
        phase = (phase + GOLDEN_ANGLE * coherence * step) % 360.0;
        if (phase < 0.0) phase += 360.0;
        frames++;
        String partial = String.format(Locale.US, "%s:%d:%.6f:%.3f",
                lane, frames, coherence, phase);
        stateHash = sha256(partial);
        JSONObject out = new JSONObject();
        try {
            out.put("ok", "PHASE_WHOLE");
            out.put("name", "phi_diamond_nv");
            out.put("lane", lane);
            out.put("sample_rate", sampleRate);
            out.put("phase", round6(phase));
            out.put("coherence", round6(coherence));
            out.put("memory_energy", round6(this.memoryEnergy));
            out.put("curvature", round6(curvature));
            out.put("ring_bytes", ringBytes);
            out.put("copied_bytes", copiedBytes);
            out.put("frames", frames);
            out.put("window_bytes", WINDOW_BYTES);
            out.put("latest_partial", partial);
            out.put("state_hash", stateHash);
            out.put("nv_hyperfine_mhz", HYPERFINE_MHZ);
            out.put("source", "phone_voice_service");
        } catch (Exception ignored) {}
        return out;
    }

    public synchronized double coherence() { return coherence; }

    public synchronized double phase() { return phase; }

    private static double round6(double value) {
        return Math.round(value * 1000000.0) / 1000000.0;
    }

    private static String sha256(String text) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(text.getBytes("UTF-8"));
            StringBuilder hex = new StringBuilder();
            for (int i = 0; i < hash.length; i++) {
                hex.append(String.format(Locale.US, "%02x", hash[i] & 0xff));
            }
            return hex.toString();
        } catch (Exception e) {
            return "";
        }
    }
}
