# 🪄 Wand → Hue Lighting Control — Claude Code Handoff

## Project Overview

Control Philips Hue lights using a **Noble Collection Harry Potter IR wand** via gesture/spell mapping. The wand sends IR signals to a **Broadlink RM4 Mini**, which is received by a **Raspberry Pi** running a Python daemon that calls the **Philips Hue API**.

---

## Hardware

| Device | Role | Status |
|---|---|---|
| Noble Collection Harry Potter Wand | IR transmitter, 9 gestures | Purchased |
| Broadlink RM4 Mini | IR receiver, Wi-Fi bridge | Plugged in, being set up on Wi-Fi via Broadlink app |
| Raspberry Pi (always-on) | Runs Python daemon | Already online |
| Philips Hue Light Strip | Target light | Plugged in |
| Philips Hue Bridge | Zigbee coordinator | In basement, already on network |

---

## Signal Chain

```
Wand (IR)
  → Broadlink RM4 Mini (IR receiver, sends over Wi-Fi)
    → Raspberry Pi / wandd.py (Python daemon, polls Broadlink)
      → Hue Bridge API (LAN HTTP call)
        → Hue Light Strip (Zigbee)
```

The Hue bridge is in the **basement**; the wand, Broadlink, Pi, and light strip are on the **3rd floor**. The Pi talks to the bridge over the home LAN — no issue with distance.

---

## Software

### Files

- **`src/wandd.py`** — main daemon (see below)
- **`src/wands.json`** — config: Hue bridge IP + one entry per wand (copy from `wands.example.json`)
- **`src/wandd.service`** — systemd unit file to run daemon on boot

### Dependencies

```bash
pip install broadlink phue
```

### Key Script: `wandd.py`

Deployed to `/home/nano-pi/wandd/wandd.py`, with `wands.json` next to it.

**Modes:**

```bash
python3 wandd.py --learn --wand kid1   # one-time per wand: capture IR codes into wands.json
python3 wandd.py                       # normal: run daemon (all wands)
python3 wandd.py --test --wand kid1    # fire every spell at the light, no wand needed
python3 wandd.py --check               # verify config, bridge, lights, receivers
```

**Config** lives in `wands.json`, not the script. See the README for every key.

---

## Spell Mapping (9 gestures)

| Gesture | Action |
|---|---|
| Flick Up | Lights ON, full brightness |
| Flick Down | Lights OFF |
| Roll Clockwise | Brightness +20% |
| Roll Counter-Clockwise | Brightness −20% |
| Push Forward | Warm white (2700K) |
| Pull Back | Cool white (6500K) |
| Flick Left | Purple / movie mode |
| Flick Right | Teal / focus mode |
| Swish | Sunset scene, slow fade |

Hue uses:
- `bri`: 0–254 brightness
- `ct`: color temperature in mireds (153 = 6500K cool, 500 = 2000K warm)
- `hue` + `sat`: for colors (0–65535 hue wheel, 0–254 saturation)
- `transitiontime`: in units of 100ms (e.g. 10 = 1 second)

---

## Setup Sequence

### Step 1 — Broadlink on Wi-Fi *(in progress)*
- Use Broadlink iOS/Android app to connect RM4 Mini to home Wi-Fi
- Note the IP it receives
- In router admin, assign Broadlink a **static DHCP reservation** (tie MAC → fixed IP)
- Do the same for the Hue bridge IP

### Step 2 — Learn IR codes
```bash
cp wands.example.json wands.json   # then set hue_bridge_ip, broadlink_ip, light_name
python3 wandd.py --learn --wand kid1
```
- Prompts for each gesture one at a time
- Codes are saved straight into `wands.json`

### Step 3 — First Hue auth
- **Press the button on the Hue bridge**, then immediately:
```bash
python3 wandd.py --check
```
- `phue` saves a token to `~/.python_hue` — only needed once

### Step 4 — Install as systemd service
```bash
sudo cp wandd.service /etc/systemd/system/
sudo systemctl enable wandd
sudo systemctl start wandd
```

### Step 5 — Verify
```bash
sudo systemctl status wandd
journalctl -u wandd -f    # live log output
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Broadlink not found | Check IP in app, confirm Pi and Broadlink on same subnet |
| Hue bridge not found | Check `hue_bridge_ip` in `wands.json`, confirm reachable: `ping 192.168.1.xxx` |
| IR code not recognized | Re-run `--learn`, wand needs line-of-sight to Broadlink |
| Service crashes on boot | Network not ready — `After=network-online.target` handles this, check journalctl |
| Wrong light name | `light_name` must match Hue app → Lights exactly; `--check` lists real names |

---

## Next Steps / Nice to Haves

- [x] Add support for multiple rooms / light groups (multi-wand `wands.json`, list `light_name`)
- [ ] Add a `rooms.json` config so spell mappings are editable without touching the script
- [ ] Explore Lutron Caséta integration via same Pi daemon (Caséta uses local Telnet API)
- [x] Add a `--test` flag to fire each spell without needing the wand (for debugging)
- [ ] Consider Home Assistant later if more devices are added — Broadlink and Hue both have HA integrations

---

## References

- [broadlink Python library](https://github.com/mjg59/python-broadlink)
- [phue Python library](https://github.com/studioimaginaire/phue)
- [Hue API v1 docs](https://developers.meethue.com/develop/hue-api/)
- [Broadlink RM4 Mini on Amazon](https://a.co/d/0eq8tDpg)
- Noble Collection wand supports 9 gestures: roll CW/CCW, flick up/down/left/right, push, pull, swish
