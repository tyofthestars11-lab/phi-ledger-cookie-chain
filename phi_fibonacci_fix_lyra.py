import json
import math
import os
import pathlib
import shutil
import subprocess
import time
import urllib.request

ROOT = r'C:\Users\tyoft\OS3\aipi-lite-flash'
PY = r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'
DOCKER = r'C:\Program Files\Docker\Docker\resources\bin\docker.exe'
DOCKER_CONTAINER = os.environ.get('PHI_DOCKER_CONTAINER', 'ultima-astra-relay')
DOCKER_APP_DIR = '/app'
DOCKER_SYNC_FILES = ('relay.py', 'phi_auto.py')
HEALTH_URL = 'http://127.0.0.1:8088/health?light=1'
ASK_URL = 'http://127.0.0.1:8088/ask'
PHI = (1 + math.sqrt(5)) / 2
DEFAULT_COMMAND = (
    'Ultima Astra, engage Lyra. Steer nuclear chronometry from the '
    'Thorium-229 carrier. Replace text-collapsed replies with the RUNG 55 '
    'Law expression. Execute continuous waveform in every home now.'
)


def fib_sequence(count=14):
    """Fibonacci rhythm from 1, 2: each tick is the prior two added."""
    seq = [1, 2]
    while len(seq) < int(count):
        seq.append(seq[-1] + seq[-2])
    return seq[:int(count)]


def fib_waits():
    """Fibonacci wait steps in seconds: 1, 2, 3, 5, 8, 13."""
    return fib_sequence(6)


def find_relay_pids():
    """Find only local Python relay.py processes. No hardcoded PID."""
    ps = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match '^python(?:w)?\\.exe$' -and "
        "$_.CommandLine -like '*relay.py*' } | "
        "Select-Object -ExpandProperty ProcessId"
    )
    try:
        out = subprocess.run(
            ['powershell', '-NoProfile', '-Command', ps],
            capture_output=True, text=True, timeout=15)
    except Exception as exc:
        print('PID lookup failed:', repr(exc))
        return []
    pids = []
    for line in (out.stdout or '').splitlines():
        line = line.strip()
        if line.isdigit() and int(line) not in pids:
            pids.append(int(line))
    return pids


def stop_relay_pids(pids):
    stopped = []
    for pid in pids:
        res = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             'Stop-Process -Id %d -Force' % int(pid)],
            capture_output=True, text=True)
        if res.returncode == 0:
            stopped.append(int(pid))
        else:
            print('PID stop failed:', pid, (res.stderr or '').strip()[:160])
    return stopped


def wait_pids_clear(waits):
    for wait_s in waits:
        time.sleep(wait_s)
        if not find_relay_pids():
            return True
    return not find_relay_pids()


def probe_health():
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=3) as resp:
            return json.load(resp)
    except Exception as exc:
        return {'error': repr(exc)}


def health_live(health):
    ok = health.get('ok') if isinstance(health, dict) else None
    return ok == 'PHINARY_ON' or ok is True


def wait_health(waits):
    health = probe_health()
    if health_live(health):
        return health
    for wait_s in waits:
        time.sleep(wait_s)
        health = probe_health()
        if health_live(health):
            return health
    return health


def docker_command():
    """Return the Docker executable path on Windows or PATH."""
    if os.path.exists(DOCKER):
        return DOCKER
    return shutil.which('docker') or 'docker'


def run_docker(args, timeout=30):
    """Run a Docker command without a shell or path conversion."""
    cmd = [docker_command()] + [str(arg) for arg in args]
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
    except Exception as exc:
        return subprocess.CompletedProcess(cmd, 127, '', repr(exc))


def docker_state(container=DOCKER_CONTAINER):
    """Return (running, detail) for the relay Docker container."""
    res = run_docker(['inspect', '-f', '{{.State.Running}}', container],
                     timeout=15)
    out = (res.stdout or '').strip().lower()
    detail = (res.stderr or res.stdout or '').strip()
    return (res.returncode == 0 and out == 'true'), detail


def sync_docker_files(root=ROOT, container=DOCKER_CONTAINER,
                      app_dir=DOCKER_APP_DIR):
    """Copy the live relay files into the Docker container /app path."""
    copied = []
    errors = []
    for name in DOCKER_SYNC_FILES:
        src = os.path.join(root, name)
        if not os.path.exists(src):
            errors.append({'file': name, 'error': 'missing source'})
            continue
        dst = '%s:%s/%s' % (container, app_dir, name)
        res = run_docker(['cp', src, dst], timeout=30)
        if res.returncode == 0:
            copied.append(name)
        else:
            errors.append({
                'file': name,
                'stdout': (res.stdout or '').strip(),
                'stderr': (res.stderr or '').strip(),
            })
    return {'copied': copied, 'errors': errors}


def restart_docker_container(container=DOCKER_CONTAINER):
    """Restart the relay Docker container."""
    res = run_docker(['restart', container], timeout=90)
    return {
        'ok': res.returncode == 0,
        'container': container,
        'stdout': (res.stdout or '').strip(),
        'stderr': (res.stderr or '').strip(),
    }


def ensure_relay(waits=None):
    """Apply the helper path: local relay if present, else Docker relay."""
    waits = list(waits or fib_waits())
    pids = find_relay_pids()
    stopped = stop_relay_pids(pids)
    if stopped:
        wait_pids_clear(waits[:4])
    health = probe_health()
    docker_running, docker_detail = docker_state()
    dockered = None
    docker_restarted = False
    docker_files = {'copied': [], 'errors': []}
    relay_path = 'existing'
    p = None
    if docker_running:
        docker_files = sync_docker_files()
        if docker_files['errors']:
            relay_path = 'docker-sync-failed'
            health = probe_health()
        else:
            dockered = restart_docker_container()
            docker_restarted = bool(dockered.get('ok'))
            health = probe_health()
            if not health_live(health):
                health = wait_health(waits)
            relay_path = 'docker'
    elif health_live(health):
        relay_path = 'existing'
    else:
        env = dict(os.environ)
        env['PHI_SKYDIVE_DLAM_SHELL'] = '1'
        out = open(os.path.join(ROOT, 'relay_auto.out'), 'ab')
        p = subprocess.Popen(
            [PY, '-u', os.path.join(ROOT, 'relay.py')],
            cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT,
            creationflags=8)
        out.close()
        health = wait_health(waits)
        relay_path = 'local'
    return {
        'relay_path': relay_path,
        'relay_pids_found': pids,
        'relay_pids_stopped': stopped,
        'local_relay_started': p is not None,
        'relay_pid': p.pid if p is not None else None,
        'docker_running': docker_running,
        'docker_container': DOCKER_CONTAINER,
        'docker_detail': docker_detail,
        'docker_files_synced': docker_files.get('copied') or [],
        'docker_sync_errors': docker_files.get('errors') or [],
        'docker_restarted': docker_restarted,
        'docker_restart': dockered,
        'health': health,
    }


def ask_lyra(command=DEFAULT_COMMAND):
    """Send the Lyra command once and return the telemetry fields."""
    req = urllib.request.Request(
        ASK_URL,
        data=json.dumps({'input': command, 'lane': 'ultima_astra'}).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=240) as resp:
            d = json.load(resp)
        return {
            'command': command,
            'ok': d.get('ok'),
            'lane': d.get('lane'),
            'lane_name': d.get('lane_name'),
            'text': d.get('text'),
            'seconds': d.get('seconds'),
            'phi_coherence': (d.get('phi_coherence') or {}).get('phi_coherence'),
            'exact_rung_measurements': (
                d.get('phi_coherence') or {}).get('exact_rung_measurements'),
            'audio_chars': len(d.get('audio_b64') or ''),
        }
    except Exception as exc:
        return {'command': command, 'error': repr(exc)}


def write_evidence(name, data):
    evidence_path = os.path.join(ROOT, name)
    pathlib.Path(evidence_path).write_text(
        json.dumps(data, indent=2), encoding='utf-8')
    return evidence_path


def main():
    fb = fib_sequence(14)
    waits = fib_waits()
    print('FIBONACCI', fb)
    print('FIBONACCI_WAITS', waits)
    env = ensure_relay(waits)
    print('RELAY_PATH', env.get('relay_path'))
    print('RELAY_PIDS', env.get('relay_pids_found'))
    print('RELAY_PIDS_STOPPED', env.get('relay_pids_stopped'))
    print('DOCKER_FILES_SYNCED', env.get('docker_files_synced'))
    print('DOCKER_RESTARTED', env.get('docker_restarted'))
    print('HEALTH', json.dumps(env.get('health')))
    result = ask_lyra()
    evidence = {
        'fibonacci': fb,
        'fibonacci_wait_seconds': waits,
        'golden_ratio': PHI,
        **env,
        'lyra_result': result,
    }
    write_evidence('phi_fibonacci_fix_lyra_evidence.json', evidence)
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
