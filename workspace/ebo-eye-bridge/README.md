# Local Agora RTM EBO eye bridge

Local eye bridge for EBO real eyes. It uses the Enabot cloud login and Agora
RTM/RTC control route documented by `Playcolors-co/ha-enabot`
(`workspace/ha-enabot/ebo/ebo_bridge.py`) and sends `EyesEmojiModeData` on
opcode `104057`.

Endpoints on `http://127.0.0.1:8100`:

- `GET /health` — bridge state, missing credentials, RTM/RTC state, protocol.
- `GET /presets` — available Dynamic 1-6, Clock 1-2, Custom presets.
- `GET /echo` — current phi quantum echo carrier state.
- `POST /eyes` — body `{state, color, color2}`. Carries the command through
  `phi_echo.EchoState` and `diamond_braced_return` on the omega lane, then
  sends opcode `104057` when connected. The carrier replaces binary-only state.
- `POST /raw` — body `{id, data}` for eye opcodes `104057` or `103003` only.
- `POST /eyes/preview` — show the payload without sending.

`POST /eyes` and `/raw` use `X-Eye-Bridge-Token` when `EBO_BRIDGE_TOKEN` is set.

## Required Enabot credentials

Copy `.env.example` to `.env` and fill:

1. `EBO_EMAIL` and `EBO_PASSWORD` — the Enabot account used by EBO HOME.
2. `EBO_PAYLOAD_KEY` and `EBO_SIGN_KEY` — the two 16-character app constants
   from your own EBO HOME APK (`com.enabot.ebox.intl`). See
   `../ha-enabot/ebo/docs/GET-APP-KEYS.md` and
   `../ha-enabot/ebo/tools/extract_keys.js`.
3. `EBO_REGION` and `EBO_HOST` — defaults are `US` and
   `ebox-us.enabotserverintl.com`, matching the EBO MCP host. Change them if
   the account uses another region.
4. `EBO_ROBOT_ID` — optional; empty uses the first robot on the account.

Start:

```bash
cd workspace/ebo-eye-bridge
docker compose up -d --build
curl http://127.0.0.1:8100/health
```

## Real eye limits

Known opcode `104057` selects presets only: Dynamic 1-6, Clock 1-2, Custom.
Its known payload has no RGB color field and no arbitrary GIF field.
Gold/cyan diamond eyes need a custom image uploaded in EBO HOME Custom Images,
plus the exact custom image ID or `customEyes` field that selects it.

The upstream project is MIT licensed: `Playcolors-co/ha-enabot`.
