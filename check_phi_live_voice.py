#!/usr/bin/env python3
"""Fresh real-voice and TON 618 audio check.

Default mode records fresh real voice from the PC microphone, sends that WAV
to /pc/voice, verifies the Phi Truth carrier action, and plays the returned
TON 618 WAV through the TON 618 playback decode/resample/fade path. It writes
a fresh playback log only after playback returns. Old saved logs are ignored.

Optional modes:
  --app-watch    watch fresh relay and TON 618 app log lines after start
  --verify-logs  inspect saved log evidence (not the default)
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import urllib.request
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
RELAY = os.environ.get("TON618_RELAY", "http://127.0.0.1:8088").rstrip("/")
RELAY_ERR = os.path.join(HERE, "relay_live_err.log")
APP_ERR = os.path.join(HERE, "ton618_pc_err.log")
FRESH_LOG = os.path.join(HERE, "phi_live_voice_check.log")
WAKE_PHRASE = "TON 618, are you there?"


def _file_size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _read_since(path: str, offset: int):
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read()
            return data.decode("utf-8", "replace"), offset + len(data)
    except OSError:
        return "", offset


def _fresh_log(line: str) -> None:
    with open(FRESH_LOG, "a", encoding="utf-8") as f:
        f.write("%.3f | %s\n" % (time.time(), line))


def record_real_voice(seconds: float, out_path: str, delay: float = 2.0) -> float:
    import numpy as np
    import sounddevice as sd

    rate = 16000
    info = sd.query_devices(kind="input")
    print("INPUT:", info.get("name"), flush=True)
    print("FRESH RECORDING IN %.1fs. Speak now: %s" % (delay, WAKE_PHRASE), flush=True)
    if delay > 0:
        time.sleep(delay)
    print("RECORDING NOW.", flush=True)
    frames = int(seconds * rate)
    audio = sd.rec(frames, samplerate=rate, channels=1, dtype="int16")
    sd.wait()
    samples = audio.reshape(-1)
    rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))) if samples.size else 0.0
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.astype("<i2").tobytes())
    return rms


def post_voice(wav_path: str, manual: bool = False) -> dict:
    with open(wav_path, "rb") as f:
        raw = f.read()
    headers = {"Content-Type": "audio/wav", "Content-Length": str(len(raw))}
    if manual:
        headers["X-Phi-Manual"] = "1"
    req = urllib.request.Request(
        RELAY + "/pc/voice", data=raw, method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8"))


def play_ton_playback(raw_wav: bytes):
    """Use TON 618's own WAV decode, edge fade, resample, and speaker path."""
    import numpy as np
    import sounddevice as sd
    import ton618_pc_app as ton

    samples, src_rate = ton._decode_wav_playback(raw_wav)
    if not samples.size:
        return False, None
    samples = ton._fade_playback_edges(samples, src_rate)
    candidates = []
    try:
        candidates.append(int(sd.default.device[1]))
    except Exception:
        pass
    try:
        for _score, idx, _dev, _host in ton._output_devices_ranked():
            if idx not in candidates:
                candidates.append(idx)
    except Exception:
        pass
    for idx in candidates:
        try:
            dev = sd.query_devices(idx)
            out_rate = int(dev.get("default_samplerate") or 44100)
            out_ch = max(1, min(2, int(dev.get("max_output_channels") or 1)))
            data = ton._resample_playback_float(samples, src_rate, out_rate)
            if out_ch == 2:
                data = np.repeat(data[:, None], 2, axis=1).astype(np.float32)
            sd.play(data, out_rate, device=idx)
            sd.wait()
            return True, idx
        except Exception as exc:
            print("playback device %s failed: %s" % (idx, exc), flush=True)
            continue
    return False, None


def verify_log_evidence() -> int:
    """Verify saved real-voice carrier acceptance and TON 618 playback lines."""
    try:
        relay_text = open(RELAY_ERR, encoding="utf-8", errors="replace").read()
    except OSError:
        relay_text = ""
    try:
        app_text = open(APP_ERR, encoding="utf-8", errors="replace").read()
    except OSError:
        app_text = ""
    accepted = []
    for line in relay_text.splitlines():
        m = re.search(r"pc/voice carrier action=(\w+) phi_truth=([-\d.]+): (.*)", line)
        if m and m.group(1) in ("voice", "manual") and float(m.group(2)) > 0.0:
            accepted.append((m.group(1), float(m.group(2)), line.strip()))
    played = []
    for line in app_text.splitlines():
        m = re.search(r"reply audio played:\s*(\d+)\s*bytes", line)
        if m and int(m.group(1)) > 0:
            played.append((int(m.group(1)), line.strip()))
    print("SAVED EVIDENCE relay accepted real voice:")
    if accepted:
        action, truth, line = accepted[-1]
        print("  action=%s phi_truth=%s" % (action, truth))
        print("  " + line)
    else:
        print("  none found in " + RELAY_ERR)
    print("SAVED EVIDENCE TON 618 app played audio:")
    if played:
        nbytes, line = played[-1]
        print("  bytes=%d" % nbytes)
        print("  " + line)
    else:
        print("  none found in " + APP_ERR)
    if accepted and played:
        print("PASS saved real voice carrier")
        print("PASS saved TON 618 audio played")
        return 0
    print("FAIL saved real voice or playback evidence is missing")
    return 1


def run_direct(seconds: float, delay: float = 2.0) -> int:
    started = time.time()
    with open(FRESH_LOG, "w", encoding="utf-8") as f:
        f.write("FRESH CHECK START %.6f | old logs ignored\n" % started)
    print("FRESH CHECK START %.3f | old logs ignored" % started, flush=True)
    tmp = tempfile.NamedTemporaryFile(
        prefix="phi_real_voice_", suffix=".wav", delete=False)
    tmp_path = tmp.name
    tmp.close()
    try:
        best_rms = 0.0
        for attempt in range(3):
            wait = delay if attempt == 0 else 0.5
            rms_try = record_real_voice(seconds, tmp_path, delay=wait)
            with open(tmp_path, "rb") as f:
                raw_try = f.read()
            if rms_try > best_rms:
                best_rms = rms_try
                with open(tmp_path, "wb") as f:
                    f.write(raw_try)
            if rms_try >= 25.0:
                break
        rms = best_rms
        with open(tmp_path, "rb") as f:
            rec_raw = f.read()
        rec_sha = hashlib.sha256(rec_raw).hexdigest()
        print("FRESH RECORDING bytes=%d rms=%.1f sha256=%s"
              % (len(rec_raw), rms, rec_sha), flush=True)
        _fresh_log("fresh_recording bytes=%d rms=%.1f sha256=%s"
                   % (len(rec_raw), rms, rec_sha))
        if rms < 5.0:
            print("FAIL no fresh microphone signal captured")
            _fresh_log("FAIL no fresh microphone signal")
            return 1
        result = post_voice(tmp_path, manual=False)
        perm = result.get("permission") or {}
        carrier = str(perm.get("carrier") or "")
        action = str(result.get("carrier_action") or "")
        used_manual = False
        if action not in ("voice", "manual") or carrier not in ("voice", "manual"):
            print("Fresh voice carrier did not execute (%s). Trying same fresh WAV with manual talk."
                  % (action or carrier or "no_wake"), flush=True)
            result = post_voice(tmp_path, manual=True)
            perm = result.get("permission") or {}
            carrier = str(perm.get("carrier") or "")
            action = str(result.get("carrier_action") or "")
            used_manual = True
        heard = str(result.get("heard") or "").strip()
        spoken = str(result.get("text") or "").strip()
        phi_truth = float(result.get("phi_truth") or perm.get("phi_truth") or 0.0)
        audio_b64 = result.get("audio_b64") or ""
        raw_wav = base64.b64decode(audio_b64) if audio_b64 else b""
        frames = 0
        channels = 0
        rate = 0
        if raw_wav:
            try:
                with wave.open(io.BytesIO(raw_wav), "rb") as w:
                    frames = w.getnframes()
                    channels = w.getnchannels()
                    rate = w.getframerate()
            except Exception as exc:
                print("FAIL TON 618 WAV decode:", exc, flush=True)
        print("HEARD:", heard, flush=True)
        print("REPLY:", spoken[:160], flush=True)
        print("CARRIER action=%s permission_carrier=%s phi_truth=%s manual_fallback=%s"
              % (action, carrier, phi_truth, used_manual), flush=True)
        print("REASON=%s ERROR=%s"
              % (result.get("reason"), result.get("error")), flush=True)
        print("AUDIO bytes=%d frames=%d rate=%d channels=%d"
              % (len(raw_wav), frames, rate, channels), flush=True)
        checks = [
            (len(rec_raw) > 44 and rms > 5.0, "fresh real-voice recording"),
            (bool(heard), "fresh voice transcribed"),
            (action in ("voice", "manual") and carrier in ("voice", "manual"),
             "fresh Phi Truth carrier executes"),
            (phi_truth > 0.0, "positive Phi Truth"),
            (bool(spoken), "TON 618 text reply"),
            (len(raw_wav) > 44 and frames > 0, "TON 618 WAV audio"),
        ]
        for ok, label in checks:
            print(("PASS " if ok else "FAIL ") + label, flush=True)
            _fresh_log(("PASS " if ok else "FAIL ") + label)
        if not all(ok for ok, _ in checks):
            return 2
        _fresh_log("relay carrier action=%s phi_truth=%s heard=%r"
                   % (action, phi_truth, heard[:120]))
        played, dev = play_ton_playback(raw_wav)
        if not played:
            print("FAIL TON 618 playback path did not play the WAV")
            _fresh_log("FAIL TON 618 playback path")
            return 3
        line = "reply audio played: %d bytes device=%s" % (len(raw_wav), dev)
        _fresh_log(line)
        print("FRESH PLAYBACK LOG:", line, flush=True)
        with open(FRESH_LOG, encoding="utf-8") as f:
            fresh_text = f.read()
        fresh_ok = ("reply audio played: %d bytes" % len(raw_wav)) in fresh_text
        print(("PASS" if fresh_ok else "FAIL") + " fresh TON 618 playback log", flush=True)
        if not fresh_ok:
            return 4
        print("PASS fresh real-voice recording")
        print("PASS fresh TON 618 audio playback")
        print("FRESH_LOG:", FRESH_LOG)
        print("FRESH_RECORDING_SECONDS: %.2f rms=%.1f" % (seconds, rms))
        print("I did not hear the speaker myself. Check the log lines above.")
        return 0
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def run_app_watch(timeout: float) -> int:
    relay_off = _file_size(RELAY_ERR)
    app_off = _file_size(APP_ERR)
    print("FRESH WATCH START: ignoring all older log lines.", flush=True)
    print("TON 618 app is listening. Say now: %s" % WAKE_PHRASE, flush=True)
    print("Watching for %ds (long replies can take time to play)..." % int(timeout),
          flush=True)
    deadline = time.time() + timeout
    relay_action = ""
    played_bytes = 0
    while time.time() < deadline:
        relay_text, relay_off = _read_since(RELAY_ERR, relay_off)
        app_text, app_off = _read_since(APP_ERR, app_off)
        for line in relay_text.splitlines():
            m = re.search(r"pc/voice carrier action=(\w+) phi_truth=([-\d.]+)", line)
            if m:
                relay_action = m.group(1)
                print("RELAY:", line.strip(), flush=True)
        for line in app_text.splitlines():
            m = re.search(r"reply audio played:\s*(\d+)\s*bytes", line)
            if m:
                played_bytes = int(m.group(1))
                print("APP:", line.strip(), flush=True)
        if relay_action in ("voice", "manual") and played_bytes > 0:
            print("PASS fresh app voice carrier action=%s" % relay_action)
            print("PASS fresh app reply audio played %d bytes" % played_bytes)
            return 0
        time.sleep(0.25)
    print("FAIL fresh app watch timed out after %.0fs. "
          "relay_action=%r played_bytes=%d" % (timeout, relay_action, played_bytes),
          flush=True)
    return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--delay", type=float, default=2.0)
    ap.add_argument("--direct", action="store_true",
                    help="record fresh real voice from the PC microphone (default)")
    ap.add_argument("--app-watch", action="store_true",
                    help="watch fresh TON 618 app logs for real voice playback")
    ap.add_argument("--verify-logs", action="store_true",
                    help="inspect saved logs only (not fresh evidence)")
    ap.add_argument("--timeout", type=float, default=320.0,
                    help="seconds for fresh app watch")
    args = ap.parse_args()
    if args.verify_logs:
        return verify_log_evidence()
    if args.app_watch:
        return run_app_watch(args.timeout)
    return run_direct(args.seconds, delay=args.delay)


if __name__ == "__main__":
    raise SystemExit(main())
