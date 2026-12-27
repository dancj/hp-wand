# hp-wand

Wave a Harry Potter wand, change the lights.

A Noble Collection interactive wand sends a different infrared code for each of its
9 gestures. This project catches those codes and turns each one into a "spell" on a
Philips Hue light: flick up for lights on, flick down for off, roll to dim, swish for a
sunset fade. One Raspberry Pi can run several wands at once, one per kid, each with its
own receiver and its own light.

```
Wand (IR) → Broadlink RM4 Mini (IR → Wi-Fi) → Raspberry Pi / wandd.py → Hue Bridge (LAN) → Hue light (Zigbee)
```

Everything runs on your local network. Once set up, no cloud or internet is needed.

## Hardware

| Device | Role | Per |
|---|---|---|
| Noble Collection Harry Potter interactive wand | IR transmitter, 9 gestures | wand |
| Broadlink RM4 Mini | Receives the wand's IR and relays it over Wi-Fi (2.4 GHz only) | wand |
| Philips Hue light (light strip, bulb, or Smart Plug) | What each spell changes | wand |
| Philips Hue Bridge | Talks Zigbee to the lights | house |
| Raspberry Pi (any always-on model with Wi-Fi/Ethernet) | Runs the `wandd.py` daemon | house |

Place each Broadlink with line of sight to where that wand will be waved. IR is directional
and works best at 1–3 m.

## Spells

| Gesture | Spell |
|---|---|
| Flick up | On, full brightness, warm white |
| Flick down | Off |
| Roll clockwise | Brighter by `brightness_step` |
| Roll counter-clockwise | Dimmer by `brightness_step` |
| Push forward | Very warm candlelight (~2000K) |
| Pull back | Cool daylight (~6500K) |
| Flick left | Dim purple ("movie mode") |
| Flick right | Teal ("focus mode") |
| Swish | Sunset orange, slow 5s fade |

A Hue Smart Plug only does on/off: every spell except flick down turns it on.
To change a spell, edit its branch in `cast_spell()` in `src/wandd.py`.

## Layout

| Path | What |
|---|---|
| `src/wandd.py` | The daemon. Modes: run, `--learn`, `--test`, `--check` |
| `src/wands.example.json` | Config template. Copy to `src/wands.json` |
| `src/wandd.service` | systemd unit to run the daemon on boot |
| `docs/RUNBOOK.md` | Detailed hardware bring-up, especially getting the Broadlink on Wi-Fi |
| `docs/HANDOFF.md` | Original design notes and troubleshooting |
| `docs/wand-diagram.html` | Visual of the signal chain and spell map |
| `CLAUDE.local.example.md` | Template for your local network notes (for Claude Code) |

## Configure

```bash
cp src/wands.example.json src/wands.json
cp CLAUDE.local.example.md CLAUDE.local.md   # optional, for Claude Code
```

Both copies are gitignored. Keep real IPs out of the committed files.

`src/wands.json`:

```json
{
  "hue_bridge_ip": "192.168.1.10",
  "brightness_step": 51,
  "wands": [
    {
      "name": "kid1",
      "broadlink_ip": "192.168.1.21",
      "light_name": "kid1 rope light",
      "codes": { "flick_up": "", "flick_down": "", "...": "" }
    }
  ]
}
```

| Key | Meaning |
|---|---|
| `hue_bridge_ip` | LAN IP of the Hue Bridge |
| `brightness_step` | How much one roll changes brightness, out of 254 (51 ≈ 20%) |
| `wands[].name` | Any short name, used with `--wand` |
| `wands[].broadlink_ip` | LAN IP of this wand's Broadlink RM4 Mini |
| `wands[].light_name` | Light name exactly as in the Hue app, or a list of names |
| `wands[].codes` | IR code per gesture. Leave empty; `--learn` fills it in |

Notes:

- Give the Hue Bridge and every Broadlink a **static DHCP reservation** in your router.
  The daemon uses fixed IPs.
- Put everything on the **main** network, not a guest network. Guest networks usually
  block devices from talking to each other.
- `light_name` as a list (`["Rope light", "Bed plug"]`) makes every spell hit all of them.
  Put the dimmable light first: brightness steps read from the first light that has one.
- Wands missing an IP, light name, or codes are skipped with a warning, so you can add
  wands one at a time.

## Set up

Short version below. For step-by-step hardware help, see [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

1. **Get each Broadlink on Wi-Fi** with the Broadlink phone app. It needs 2.4 GHz, and
   your phone must be on 2.4 GHz while pairing. In the app, turn **Lock device** off so the
   Pi can talk to it locally. Reserve its IP in your router.

2. **Install on the Pi:**

   ```bash
   mkdir -p ~/wandd && cd ~/wandd
   # copy src/wandd.py and src/wands.json here
   python3 -m venv .venv
   .venv/bin/pip install broadlink phue
   ```

3. **Check the config:**

   ```bash
   .venv/bin/python3 wandd.py --check
   ```

   Checks the config, the Hue bridge, each light name, and each Broadlink. Exits 1 on any
   failure, and each `FAIL` line says how to fix it. The first time, **press the Hue
   bridge's link button** and run it within 30 seconds. `phue` saves a token to
   `~/.python_hue`, so you only do this once. `no code for ...` failures are expected
   until you finish step 4.

4. **Learn each wand's codes.** Point the wand at its Broadlink and follow the prompts,
   one gesture at a time:

   ```bash
   .venv/bin/python3 wandd.py --learn --wand kid1
   ```

   Codes are saved into `wands.json` on the Pi. That copy is the source of truth for
   learned codes.

5. **Try the lights without the wand:**

   ```bash
   .venv/bin/python3 wandd.py --test --wand kid1         # all 9 spells, ~27s
   .venv/bin/python3 wandd.py --test --spell swish       # one spell, every wand
   ```

6. **Run on boot:**

   ```bash
   sudo cp wandd.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now wandd
   journalctl -u wandd -f    # wave a wand; look for "Casting spell:" lines
   ```

   The unit file runs as user `nano-pi` from `/home/nano-pi/wandd`. Edit `User=`,
   `WorkingDirectory=`, and `ExecStart=` if your Pi user or path differs.

## Usage

```bash
python3 wandd.py                          # run the daemon (all wands)
python3 wandd.py --learn --wand <name>    # capture one wand's IR codes
python3 wandd.py --test [--wand <name>] [--spell <gesture>]
python3 wandd.py --check                  # health check, exit 1 on failure
python3 wandd.py --config /path/to/wands.json
```

Logs go to stdout (and the journal under systemd) and to `wandd.log` next to the script.

## Add a wand

1. Add an entry to `wands[]` in `wands.json` with its `name`, `broadlink_ip`, and `light_name`.
2. `python3 wandd.py --learn --wand <name>`
3. `sudo systemctl restart wandd`

## Troubleshooting

| Problem | Fix |
|---|---|
| Hue `link button not pressed` | Press the bridge button, re-run within 30s |
| `light '...' not on bridge` | `light_name` must match the Hue app exactly; the error lists real names |
| Broadlink timeout / not found | Check its IP, same subnet as the Pi, and **Lock device** off in the app |
| Wand does nothing | Aim at the Broadlink, line of sight; re-run `--learn` for that wand |
| Service won't start | `journalctl -u wandd -n 50` |

More in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

## Dependencies

Python 3 plus [`broadlink`](https://github.com/mjg59/python-broadlink) and
[`phue`](https://github.com/studioimaginaire/phue) (Hue API v1). No build step, no other packages.
