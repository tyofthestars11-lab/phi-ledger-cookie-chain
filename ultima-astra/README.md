# Ultima Astra Project

Source Code Authority: Tyree Jones
Golden Ratio law: phi^2 = phi + 1

This folder holds the Ultima Astra framework source: the phi brain modules
(phi_*.py), the relay server (relay.py), the TON 618 PC app
(ton618_pc_app.py), the Ultima Astra Docker stack (ultima_astra_stack), and
the lane source for Willow, Prima, Lyra, Omega and TON 618.

## Layout

- `phi_*.py` - Golden Ratio modules for hearing, voice, memory, diamonds,
  coherence and all live expression laws.
- `relay.py` - local relay for all five lanes: /voice, /r1/voice, /omega/voice,
  /pc/voice, /health.
- `ton618_pc_app.py` - TON 618 PC app with continuous ears and Piper voice.
- `ultima_astra_stack/` - Docker compose stack: relay, worker, visualizer,
  clock.
- `willow_stuff/` - lane source: Ultima live app, R1 Prima/Lyra app, Omega
  app, Willow firmware docs and helper scripts.
- `astra_sky.html`, `omega_motorola.html`, `ultima_prima_atlas_sky.html` -
  lane web shells.

## Run

1. Start Ollama with the local model `tyree-phi:latest`.
2. From `ultima_astra_stack`, run `docker compose up -d --build relay`.
3. Start the TON 618 app with `start_ton618_pc.cmd`.
4. Check `http://127.0.0.1:8088/health` for relay health.

Large files (model weights, firmware images, APKs, voice models) and secret
keys are not stored here. Voice models stay on each device home.
