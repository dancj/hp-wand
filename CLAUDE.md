# CLAUDE.md

## What this is

Control Philips Hue lights with Noble Collection Harry Potter IR wands. Each wand emits IR
for 9 gestures → a Broadlink RM4 Mini receives IR and bridges over Wi-Fi → a Raspberry Pi
runs `wandd.py`, which maps each captured IR code to a "spell" and calls the Philips Hue API.

**Multi-wand:** one Pi drives several wands (one per kid). Each wand = its own Broadlink
receiver + target Hue light, defined in `src/wands.json`. The daemon polls all receivers in
one loop and shares a single Hue bridge connection.

Signal chain:
```
Wand (IR) → Broadlink RM4 Mini (IR→Wi-Fi) → Pi / wandd.py → Hue Bridge (LAN HTTP) → Hue light (Zigbee)
```

## Layout

- `src/wandd.py` — the daemon. Single script, two modes (learn + run). Deployed to `/home/nano-pi/wandd/wandd.py`.
- `src/wands.json` — per-wand config: `hue_bridge_ip`, `brightness_step`, and a `wands` list (name, broadlink_ip, light_name, codes). Edited by `--learn`.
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
python3 wandd.py --learn --wand kid2   # capture one wand's IR codes → writes wands.json
python3 wandd.py                       # run daemon (polls all wands' receivers every 50ms)
python3 wandd.py --config /path/to/wands.json
```

First daemon run needs the Hue bridge button pressed (phue saves token to `~/.python_hue`).

## Config (`src/wands.json`)

Top level: `hue_bridge_ip`, `brightness_step`. Each entry in `wands[]` has `name`,
`broadlink_ip`, `light_name`, and a `codes` map (gesture → IR hex, filled by `--learn`).
IPs should be static DHCP reservations on the **main** subnet (192.168.1.x — guest .2.x
blocks client-to-client). `light_name` must match the Hue app exactly.

Known IPs: Hue bridge `192.168.1.10`, Pi `192.168.1.2`, kid2 Broadlink `192.168.1.22`.

## Architecture notes

- `build_runtime_wand()` connects each wand's receiver and inverts its `codes` to a hex → gesture map; wands missing codes/ip/light_name are skipped with a warning.
- One poll loop iterates all wands, calling `check_ir_packet()` per receiver; a known code → `cast_spell(bridge, gesture, light_name, step)`.
- `cast_spell()` is the gesture→action dispatch — one `if/elif` branch per gesture, each a Hue `set_light` call.
- Hue units: `bri` 0–254, `ct` mireds (153≈6500K cool, 500≈2000K warm), `hue` 0–65535 + `sat` 0–254, `transitiontime` in 100ms units.
- Per-wand error handling: a failing receiver reconnects on its own after 5s without taking down the others. One shared Hue bridge for all wands.

## Conventions

- Add a wand: append an entry to `wands[]` in `wands.json`, then `--learn --wand <name>`.
- Add a new spell: add the gesture to `GESTURES` in `wandd.py` + each wand's `codes`, re-`--learn`, add an `elif` branch in `cast_spell()`.
- This deploys to a Raspberry Pi — keep it stdlib + the two deps, no heavy frameworks.

## Don't

- Never push without asking.
- Don't start the daemon here — it targets the Pi, not this machine.
