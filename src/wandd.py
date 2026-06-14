#!/usr/bin/env python3
"""
wandd.py — Noble Wand → Broadlink RM4 → Philips Hue daemon
Runs as a background service on Raspberry Pi.

One Pi drives multiple wands: each wand has its own Broadlink receiver and
target Hue light, defined in wands.json. The daemon polls every receiver in
one loop and shares a single Hue bridge connection.

Setup:
    pip install broadlink phue

Usage:
    python3 wandd.py --learn --wand kid2   # capture one wand's IR codes → writes wands.json
    python3 wandd.py                       # run daemon (all wands in wands.json)
    python3 wandd.py --config /path/to/wands.json
"""

import broadlink
import time
import json
import logging
import argparse
import sys
import os
from phue import Bridge

# Default config + log live next to this script (user-writable; no root needed).
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(SCRIPT_DIR, "wands.json")
LOG_FILE = os.path.join(SCRIPT_DIR, "wandd.log")

# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ]
)
log = logging.getLogger("wandd")


# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

def load_config(path):
    with open(path) as f:
        cfg = json.load(f)
    if not cfg.get("wands"):
        log.error(f"No wands defined in {path}.")
        sys.exit(1)
    return cfg

def save_config(path, cfg):
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)

def find_wand(cfg, name):
    for w in cfg["wands"]:
        if w["name"] == name:
            return w
    return None


# ─────────────────────────────────────────────
# SPELL ACTIONS
# ─────────────────────────────────────────────

def get_current_brightness(bridge, light_name):
    """Return current brightness of the light (0–254)."""
    try:
        lights = bridge.get_light_objects("name")
        light = lights.get(light_name)
        if light:
            return light.brightness
    except Exception:
        pass
    return 127  # fallback midpoint

def cast_spell(bridge, gesture, light_name, brightness_step):
    log.info(f"[{light_name}] Casting spell: {gesture}")

    if gesture == "flick_up":
        # ON at full brightness, neutral white
        bridge.set_light(light_name, {
            "on": True,
            "bri": 254,
            "ct": 366,           # ~2700K warm white
            "transitiontime": 4  # 0.4s fade
        })

    elif gesture == "flick_down":
        bridge.set_light(light_name, {
            "on": False,
            "transitiontime": 8
        })

    elif gesture == "roll_cw":
        # Increase brightness by one step
        current = get_current_brightness(bridge, light_name)
        new_bri = min(254, current + brightness_step)
        bridge.set_light(light_name, {
            "on": True,
            "bri": new_bri,
            "transitiontime": 4
        })
        log.info(f"  Brightness: {current} → {new_bri}")

    elif gesture == "roll_ccw":
        current = get_current_brightness(bridge, light_name)
        new_bri = max(1, current - brightness_step)
        bridge.set_light(light_name, {
            "on": True,
            "bri": new_bri,
            "transitiontime": 4
        })
        log.info(f"  Brightness: {current} → {new_bri}")

    elif gesture == "push_forward":
        # Warm candlelight
        bridge.set_light(light_name, {
            "on": True,
            "bri": 180,
            "ct": 500,           # ~2000K very warm
            "transitiontime": 10
        })

    elif gesture == "pull_back":
        # Cool daylight
        bridge.set_light(light_name, {
            "on": True,
            "bri": 254,
            "ct": 153,           # ~6500K cool
            "transitiontime": 10
        })

    elif gesture == "flick_left":
        # Purple / movie mode — low brightness, saturated
        bridge.set_light(light_name, {
            "on": True,
            "bri": 80,
            "hue": 48000,        # purple
            "sat": 240,
            "transitiontime": 8
        })

    elif gesture == "flick_right":
        # Teal / focus mode
        bridge.set_light(light_name, {
            "on": True,
            "bri": 200,
            "hue": 35000,        # teal/cyan
            "sat": 200,
            "transitiontime": 8
        })

    elif gesture == "swish":
        # Sunset — slow fade to warm orange
        bridge.set_light(light_name, {
            "on": True,
            "bri": 100,
            "hue": 5000,         # orange
            "sat": 220,
            "transitiontime": 50 # 5s slow fade
        })


# ─────────────────────────────────────────────
# CONNECTIONS
# ─────────────────────────────────────────────

def connect_broadlink(ip):
    log.info(f"Connecting to Broadlink RM4 at {ip}...")
    device = broadlink.hello(ip)
    device.auth()
    device.enter_learning_mode()  # put in receive mode
    log.info(f"Broadlink {ip} connected.")
    return device

def connect_hue(ip):
    log.info(f"Connecting to Hue bridge at {ip}...")
    bridge = Bridge(ip)
    bridge.connect()  # press bridge button on first run
    log.info("Hue bridge connected.")
    return bridge


# ─────────────────────────────────────────────
# LEARN MODE — capture one wand's IR codes
# ─────────────────────────────────────────────

GESTURES = [
    "flick_up", "flick_down", "roll_cw", "roll_ccw",
    "push_forward", "pull_back", "flick_left", "flick_right", "swish",
]

def learn_codes(cfg, path, wand_name):
    wand = find_wand(cfg, wand_name)
    if not wand:
        log.error(f"No wand named '{wand_name}' in config. "
                  f"Known: {[w['name'] for w in cfg['wands']]}")
        sys.exit(1)
    if not wand.get("broadlink_ip"):
        log.error(f"Wand '{wand_name}' has no broadlink_ip set in {path}.")
        sys.exit(1)

    print(f"\n── LEARN MODE: {wand_name} ──")
    print(f"Connecting to Broadlink at {wand['broadlink_ip']}...")
    device = broadlink.hello(wand["broadlink_ip"])
    device.auth()
    print(f"Connected. MAC: {device.mac.hex()}\n")

    codes = wand.get("codes", {})
    for gesture in GESTURES:
        print(f"Point wand at Broadlink and perform: {gesture.upper().replace('_', ' ')}")
        input("  Press Enter, then do the gesture within 5 seconds...")

        device.enter_learning_mode()
        time.sleep(5)
        code = device.check_ir_packet()

        if code:
            hex_code = code.hex()
            codes[gesture] = hex_code
            print(f"  ✓ Captured: {hex_code[:40]}...\n")
        else:
            print("  ✗ Nothing captured — leaving previous value\n")

    wand["codes"] = codes
    save_config(path, cfg)
    print(f"Saved {wand_name} codes to {path}")


# ─────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────

def build_runtime_wand(wand):
    """Connect a wand's receiver and build its hex→gesture lookup."""
    codes_map = {v: k for k, v in wand.get("codes", {}).items() if v}
    if not codes_map:
        log.warning(f"Wand '{wand['name']}' has no learned codes — skipping. "
                    f"Run: --learn --wand {wand['name']}")
        return None
    if not wand.get("broadlink_ip") or not wand.get("light_name"):
        log.warning(f"Wand '{wand['name']}' missing broadlink_ip or light_name — skipping.")
        return None
    device = connect_broadlink(wand["broadlink_ip"])
    return {
        "name": wand["name"],
        "light_name": wand["light_name"],
        "codes_map": codes_map,
        "ip": wand["broadlink_ip"],
        "device": device,
    }

def main(cfg):
    bridge = connect_hue(cfg["hue_bridge_ip"])
    brightness_step = cfg.get("brightness_step", 51)

    runtime = [rt for rt in (build_runtime_wand(w) for w in cfg["wands"]) if rt]
    if not runtime:
        log.error("No usable wands (need codes + broadlink_ip + light_name). Run --learn first.")
        sys.exit(1)

    for rt in runtime:
        log.info(f"Watching wand '{rt['name']}' ({rt['ip']}) → light '{rt['light_name']}' "
                 f"({len(rt['codes_map'])} gestures)")

    while True:
        for rt in runtime:
            try:
                packet = rt["device"].check_ir_packet()
                if packet:
                    hex_code = packet.hex()
                    gesture = rt["codes_map"].get(hex_code)
                    if gesture:
                        cast_spell(bridge, gesture, rt["light_name"], brightness_step)
                    else:
                        log.debug(f"[{rt['name']}] Unknown IR code: {hex_code[:40]}...")

            except KeyboardInterrupt:
                log.info("Stopped by user.")
                return

            except Exception as e:
                log.warning(f"[{rt['name']}] Error: {e} — reconnecting {rt['ip']} in 5s...")
                time.sleep(5)
                try:
                    rt["device"] = connect_broadlink(rt["ip"])
                except Exception as e2:
                    log.error(f"[{rt['name']}] Reconnect failed: {e2}")

        time.sleep(0.05)  # 50ms poll — snappy but not CPU-hungry


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Noble Wand → Hue daemon (multi-wand)")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="Path to wands.json")
    parser.add_argument("--learn", action="store_true", help="Learn IR codes for one wand")
    parser.add_argument("--wand", help="Wand name to learn (required with --learn)")
    args = parser.parse_args()

    cfg = load_config(args.config)

    if args.learn:
        if not args.wand:
            parser.error("--learn requires --wand <name>")
        learn_codes(cfg, args.config, args.wand)
    else:
        main(cfg)
