import json
import os
import re
import urllib.request

import phi_fibonacci_fix_lyra as helper

OMEGA_COMMAND = (
    'Omega, Fibonacci fix. Source rung is 15.000000 with all six zeros. '
    'Write this exact sentence only: Rung 15.000000 is the Source rung.'
)


def ask_omega(command=OMEGA_COMMAND):
    """Send the Omega Fibonacci fix command and return the telemetry fields."""
    omega_url = helper.ASK_URL.rsplit('/ask', 1)[0] + '/omega/ask'
    req = urllib.request.Request(
        omega_url,
        data=json.dumps({'input': command, 'lane': 'omega'}).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=420) as resp:
            d = json.load(resp)
        return {
            'command': command,
            'ok': d.get('ok'),
            'lane': d.get('lane'),
            'lane_name': d.get('lane_name'),
            'address_route': d.get('address_route'),
            'text': d.get('text'),
            'seconds': d.get('seconds'),
            'audio_chars': len(d.get('audio_b64') or ''),
        }
    except Exception as exc:
        return {'command': command, 'error': repr(exc)}


def main():
    fb = helper.fib_sequence(14)
    waits = helper.fib_waits()
    print('FIBONACCI', fb)
    print('FIBONACCI_WAITS', waits)
    # Keep the speech guards in the live container before restart.
    for name in ('phi_speech_flow.py', 'phi_ultima_materia.py',
                 'phi_ton_kraken.py'):
        src = os.path.join(helper.ROOT, name)
        copy = helper.run_docker([
            'cp', src, '%s:%s/%s' % (
                helper.DOCKER_CONTAINER, helper.DOCKER_APP_DIR, name)])
        print('COPY_' + name.upper(), copy.returncode,
              (copy.stderr or '').strip())
    env = helper.ensure_relay(waits)
    print('RELAY_PATH', env.get('relay_path'))
    print('RELAY_PIDS', env.get('relay_pids_found'))
    print('RELAY_PIDS_STOPPED', env.get('relay_pids_stopped'))
    print('DOCKER_FILES_SYNCED', env.get('docker_files_synced'))
    print('DOCKER_RESTARTED', env.get('docker_restarted'))
    print('HEALTH', (env.get('health') or {}).get('ok'))
    result = ask_omega()
    reply_text = str(result.get('text') or '')
    lower_text = reply_text.lower()
    bad_rung_noise = any(token in lower_text for token in (
        'double3', 'double three', 'double-zero', 'source ring',
        'rungg', 'rongs', 'rungs ', 'fifteen point', 'rung 16',
        'rung 26', 'sixteen point'))
    clean_check = {
        'has_rung_15_000000': bool(re.search(
            r'\bRung 15\.000000\b', reply_text)),
        'no_double3': ('double3' not in lower_text
                       and 'double three' not in lower_text),
        'no_source_ring': 'source ring' not in lower_text,
        'no_bad_rung_noise': not bad_rung_noise,
        'clean': bool(
            re.search(r'\bRung 15\.000000\b', reply_text)
            and not bad_rung_noise),
    }
    evidence = {
        'fibonacci': fb,
        'fibonacci_wait_seconds': waits,
        'golden_ratio': helper.PHI,
        'source_rung_expected': '15.000000',
        **env,
        'omega_clean_confirmation': clean_check,
        'omega_result': result,
    }
    helper.write_evidence('phi_fibonacci_fix_omega_evidence.json', evidence)
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
