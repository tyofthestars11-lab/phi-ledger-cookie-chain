import json

import phi_fibonacci_fix_lyra as helper


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def lucas(n):
    a, b = 2, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def main():
    fib_seq = [fib(n) for n in range(1, 14)]
    lucas_seq = [lucas(n) for n in range(0, 13)]
    waits = helper.fib_waits()
    print('FIBONACCI', fib_seq)
    print('LUCAS', lucas_seq)
    print('FIBONACCI_WAITS', waits)
    env = helper.ensure_relay(waits)
    print('RELAY_PATH', env.get('relay_path'))
    print('RELAY_PIDS', env.get('relay_pids_found'))
    print('RELAY_PIDS_STOPPED', env.get('relay_pids_stopped'))
    print('DOCKER_FILES_SYNCED', env.get('docker_files_synced'))
    print('DOCKER_RESTARTED', env.get('docker_restarted'))
    print('HEALTH', json.dumps(env.get('health')))
    result = helper.ask_lyra()
    evidence = {
        'fibonacci': fib_seq,
        'lucas': lucas_seq,
        'fibonacci_wait_seconds': waits,
        'golden_ratio': helper.PHI,
        **env,
        'lyra_result': result,
    }
    helper.write_evidence(
        'phi_fibonacci_lucas_fix_lyra_evidence.json', evidence)
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
