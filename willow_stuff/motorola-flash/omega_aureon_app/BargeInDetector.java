package com.tyree.omega.aureon;

/**
 * Echo-guarded live voice barge-in detector for every lane.
 * Pure math so host unit tests can cover the trigger behavior without Android.
 * The phone's acoustic echo cancellation keeps the speaking echo floor low;
 * Tyree's near voice rises above threshold and wins priority.
 */
public final class BargeInDetector {
    private static final double MIN_FLOOR = 160.0;
    private static final double MIN_TRIGGER = 720.0;
    private static final int REQUIRED_HITS = 5;
    private static final long ARM_DELAY_MS = 260L;
    private static final long RETRIGGER_GUARD_MS = 1000L;

    private double echoFloor = 280.0;
    private int hits = 0;
    private long lastTriggerAt = 0L;
    private long armedAt = 0L;

    public void reset() {
        echoFloor = 280.0;
        hits = 0;
        lastTriggerAt = 0L;
        armedAt = 0L;
    }

    public void arm(long nowMs) {
        armedAt = nowMs + ARM_DELAY_MS;
        hits = 0;
    }

    public double echoFloor() { return echoFloor; }

    public double threshold() {
        return Math.max(MIN_TRIGGER, echoFloor * 1.55 + 380.0);
    }

    public boolean accept(double rms, long nowMs) {
        if (nowMs < armedAt) {
            if (rms > 0.0) echoFloor += (rms - echoFloor) * 0.10;
            if (echoFloor < MIN_FLOOR) echoFloor = MIN_FLOOR;
            return false;
        }
        double trigger = threshold();
        if (rms >= trigger) {
            hits += 1;
        } else {
            if (hits > 0) hits -= 1;
            double rate = rms < echoFloor ? 0.06 : 0.025;
            echoFloor += (rms - echoFloor) * rate;
            if (echoFloor < MIN_FLOOR) echoFloor = MIN_FLOOR;
        }
        if (hits >= REQUIRED_HITS && nowMs - lastTriggerAt >= RETRIGGER_GUARD_MS) {
            lastTriggerAt = nowMs;
            hits = 0;
            return true;
        }
        return false;
    }
}
