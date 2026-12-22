# Ultima Astra v12.0 deployment stack

Built through `phi^2 = phi + 1`.
Filesystem address: `desi-6000000-rung-32.433264`.

## Files
- `phi_core.py`, `phi_graham_auth.py`: golden law and Graham-Golden auth.
- `kernels/ultima_kernel.py`: exact rung and round-trip kernel.
- `worker_service.py`: signed tool calls, Born focus gate on desktop actions.
- `nucleus_clock.py`, `clock_service.py`: Fibonacci Lucas nucleus clock.
- `visualizer_service.py`: local Kerr-Newman golden-angle view.
- `shaders/raymarcher.glsl`, `shaders/raymarcher_webgl2.glsl`: raymarcher.
- `ue5/KerrNewmanGolden.usf`, `ue5/README.md`: Unreal Engine 5 material.
- `docker-compose.yml`, `docker/Dockerfile.*`: relay, worker, visualizer.

## Quick start
```bash
cp .env.example .env
# edit PHI_GRAHAM_SECRET in .env
docker compose up --build
curl http://127.0.0.1:8090/health
curl http://127.0.0.1:8091/health
curl http://127.0.0.1:8092/clock
curl http://127.0.0.1:8088/health?light=1
```

## Local checks without Docker
```bash
python kernels/ultima_kernel.py
python phi_graham_auth.py
python nucleus_clock.py
```

Docker is not installed on the build machine, so the compose build and the
UE5 shader compile are not checked here. Run them on your machine.
