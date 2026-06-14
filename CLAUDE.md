# CLAUDE.md

## What this is

Control Philips Hue lights with a Noble Collection Harry Potter IR wand. The wand emits IR
for 9 gestures → a Broadlink RM4 Mini receives IR and bridges over Wi-Fi → a Raspberry Pi
runs `wandd.py`, which maps each captured IR code to a "spell" and calls the Philips Hue API.

Signal chain:
```
Wand (IR) → Broadlink RM4 Mini (IR→Wi-Fi) → Pi / wandd.py → Hue Bridge (LAN HTTP) → Hue light (Zigbee)
```

## Layout

- `src/wandd.py` — the daemon. Single script, two modes (learn + run). Deployed to `/home/pi/wandd/wandd.py`.
- `src/wandd.service` — systemd unit. Runs daemon as user `pi`, restarts on failure, waits for network.
- `docs/HANDOFF.md` — full hardware list, setup sequence, spell mapping table, troubleshooting.
- `docs/RUNBOOK.md` — step-by-step hardware bring-up; heavy on Broadlink Wi-Fi onboarding.
- `docs/wand-diagram.html` — standalone visual of the signal chain / spell map.

No build system, no tests, no package manifest. Pure script project.

## Dependencies

```bash
pip install broadlink phue
```
- `broadlink` — talk to RM4 Mini (learn + receive IR).
- `phue` — Philips Hue v1 API client.

## Running

```bash
python3 wandd.py --learn   # one-time: capture IR codes per gesture → prints CODES dict + writes learned_codes.json
python3 wandd.py           # run daemon (polls Broadlink every 50ms, casts spell on known code)
```

First daemon run needs the Hue bridge button pressed (phue saves token to `~/.python_hue`).

## Config (edit top of wandd.py)

`HUE_BRIDGE_IP`, `BROADLINK_IP`, `BROADLINK_MAC`, `LIGHT_NAME`, `BRIGHTNESS_STEP`, and the
`CODES` dict (gesture → IR hex, populated from `--learn`). IPs should be static DHCP
reservations. `LIGHT_NAME` must match the Hue app exactly.

## Architecture notes

- `CODES` maps gesture → IR hex; `load_codes_map()` inverts it to hex → gesture for lookup in the poll loop.
- `cast_spell()` is the gesture→action dispatch — one `if/elif` branch per gesture, each a Hue `set_light` call.
- Hue units: `bri` 0–254, `ct` mireds (153≈6500K cool, 500≈2000K warm), `hue` 0–65535 + `sat` 0–254, `transitiontime` in 100ms units.
- Main loop catches all exceptions and reconnects both Broadlink and Hue after 5s — resilient to network blips.

## Conventions

- Add a new spell: add the gesture key to `CODES`, re-run `--learn`, add an `elif` branch in `cast_spell()`.
- This deploys to a Raspberry Pi — keep it stdlib + the two deps, no heavy frameworks.

## Don't

- Never push without asking.
- Don't start the daemon here — it targets the Pi, not this machine.
