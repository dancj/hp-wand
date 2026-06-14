#!/usr/bin/env python3
"""
wandd.py — Noble Wand → Broadlink RM4 → Philips Hue daemon
Runs as a background service on Raspberry Pi.

Setup:
    pip install broadlink phue

Usage:
    1. Run once with --learn to capture your wand's IR codes
    2. Fill in the CODES dict below with the output
    3. Run normally (or via systemd) to control your lights
"""

import broadlink
import time
import json
import logging
import argparse
import sys
from phue import Bridge

# ─────────────────────────────────────────────
# CONFIGURATION — edit these
# ─────────────────────────────────────────────

HUE_BRIDGE_IP   = "192.168.1.100"   # your Hue bridge IP (find in Hue app → Settings → My Hue System)
BROADLINK_IP    = "192.168.1.101"   # your Broadlink RM4 Mini IP (find in router or Broadlink app)
BROADLINK_MAC   = bytes.fromhex("aabbccddeeff")  # from --learn output, no colons

LIGHT_NAME      = "Hue lightstrip plus 1"  # exact name from Hue app

# Brightness step for roll gestures (0–254 scale)
BRIGHTNESS_STEP = 51  # ~20% per roll

# ─────────────────────────────────────────────
# IR CODES — run with --learn to populate these
# ─────────────────────────────────────────────
# Each value is the hex string captured from the wand gesture.

CODES = {
    "flick_up":      "",   # Lights ON full brightness
    "flick_down":    "",   # Lights OFF
    "roll_cw":       "",   # Brightness up
    "roll_ccw":      "",   # Brightness down
    "push_forward":  "",   # Warm white 2700K
    "pull_back":     "",   # Cool white 6500K
    "flick_left":    "",   # Color: Purple / movie mode
    "flick_right":   "",   # Color: Teal / focus mode
    "swish":         "",   # Sunset scene slow fade
}

# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("/var/log/wandd.log"),
        logging.StreamHandler(sys.stdout),
    ]
)
log = logging.getLogger("wandd")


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

def cast_spell(bridge, gesture, light_name):
    log.info(f"Casting spell: {gesture}")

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
        new_bri = min(254, current + BRIGHTNESS_STEP)
        bridge.set_light(light_name, {
            "on": True,
            "bri": new_bri,
            "transitiontime": 4
        })
        log.info(f"  Brightness: {current} → {new_bri}")

    elif gesture == "roll_ccw":
        current = get_current_brightness(bridge, light_name)
        new_bri = max(1, current - BRIGHTNESS_STEP)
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
# LEARN MODE — run once to capture IR codes
# ─────────────────────────────────────────────

def learn_codes():
    print("\n── LEARN MODE ──")
    print(f"Connecting to Broadlink at {BROADLINK_IP}...")

    device = broadlink.hello(BROADLINK_IP)
    device.auth()
    print(f"Connected. MAC: {device.mac.hex()}")
    print("Add this MAC to BROADLINK_MAC in the script.\n")

    gestures = list(CODES.keys())
    learned = {}

    for gesture in gestures:
        print(f"Point wand at Broadlink and perform: {gesture.upper().replace('_', ' ')}")
        input("  Press Enter, then do the gesture within 5 seconds...")

        device.enter_learning_mode()
        time.sleep(5)
        code = device.check_ir_packet()

        if code:
            hex_code = code.hex()
            learned[gesture] = hex_code
            print(f"  ✓ Captured: {hex_code[:40]}...\n")
        else:
            print("  ✗ Nothing captured — try again\n")
            learned[gesture] = ""

    print("\n── LEARNED CODES ──")
    print("Copy this into the CODES dict in wandd.py:\n")
    for k, v in learned.items():
        print(f'    "{k}": "{v}",')

    # Also save to file
    with open("learned_codes.json", "w") as f:
        json.dump(learned, f, indent=2)
    print("\nAlso saved to learned_codes.json")


# ─────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────

def load_codes_map():
    """Build a reverse lookup: hex_code → gesture_name"""
    return {v: k for k, v in CODES.items() if v}

def connect_broadlink():
    log.info(f"Connecting to Broadlink RM4 at {BROADLINK_IP}...")
    device = broadlink.hello(BROADLINK_IP)
    device.auth()
    log.info("Broadlink connected.")
    return device

def connect_hue():
    log.info(f"Connecting to Hue bridge at {HUE_BRIDGE_IP}...")
    bridge = Bridge(HUE_BRIDGE_IP)
    bridge.connect()  # press bridge button on first run
    log.info("Hue bridge connected.")
    return bridge

def main():
    codes_map = load_codes_map()
    if not codes_map:
        log.error("No IR codes loaded. Run with --learn first.")
        sys.exit(1)

    device = connect_broadlink()
    bridge = connect_hue()

    log.info(f"Listening for wand gestures on light: '{LIGHT_NAME}'")
    log.info(f"Watching {len(codes_map)} gestures: {list(codes_map.values())}")

    device.enter_learning_mode()  # put in receive mode

    while True:
        try:
            packet = device.check_ir_packet()

            if packet:
                hex_code = packet.hex()
                gesture = codes_map.get(hex_code)

                if gesture:
                    cast_spell(bridge, gesture, LIGHT_NAME)
                else:
                    log.debug(f"Unknown IR code received: {hex_code[:40]}...")

            time.sleep(0.05)  # 50ms poll — snappy but not CPU-hungry

        except KeyboardInterrupt:
            log.info("Stopped by user.")
            break

        except Exception as e:
            log.warning(f"Error: {e} — reconnecting in 5s...")
            time.sleep(5)
            try:
                device = connect_broadlink()
                bridge = connect_hue()
                device.enter_learning_mode()
            except Exception as e2:
                log.error(f"Reconnect failed: {e2}")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Noble Wand → Hue daemon")
    parser.add_argument("--learn", action="store_true", help="Learn IR codes from wand")
    args = parser.parse_args()

    if args.learn:
        learn_codes()
    else:
        main()
