# Hardware Setup Runbook

End-to-end bring-up for the wand → Hue system. Work top to bottom. The **Broadlink Wi-Fi
join** (Stage 2) is the usual sticking point — its own troubleshooting section is below.

```
Wand (IR) → Broadlink RM4 Mini (IR→Wi-Fi) → Pi / wandd.py → Hue Bridge (LAN) → Hue light
```

---

## Stage 0 — Prerequisites

- [ ] Home Wi-Fi has a **2.4 GHz** band reachable (RM4 Mini is 2.4 GHz only — see Stage 2).
- [ ] Phone with the **Broadlink** app installed (iOS App Store / Google Play). *Not* "e-Control" / "IHC" — those are the old apps and won't pair an RM4.
- [ ] Router admin login (for DHCP reservations in Stage 5).
- [ ] Raspberry Pi online, reachable over SSH, on the **same subnet** as where the Broadlink will land.
- [ ] Hue Bridge powered, on the LAN, light strip already paired to it in the Hue app.

---

## Stage 1 — Power up the Broadlink

1. Plug RM4 Mini into USB power (use a real 5V/1A+ adapter, not a flaky laptop port).
2. Watch the LED:
   - **Solid / slow blink** → not yet configured, ready to enter pairing.
   - **Rapid blink** → already in pairing (AP) mode.
3. Place it with **line of sight** to where the wand will be waved (IR is directional).

---

## Stage 2 — Join Broadlink to Wi-Fi  ⚠️ the hard part

The RM4 Mini **only joins 2.4 GHz networks** and the **phone must also be on 2.4 GHz**
during pairing. Most "it won't connect" cases are a band problem, not a broken device.

### 2a. Prep the network
- If your router publishes **one SSID for both 2.4 + 5 GHz** (band steering / "Smart
  Connect"), the phone often sits on 5 GHz and pairing fails silently. Do one of:
  - Temporarily **disable 5 GHz** in router admin during pairing, **or**
  - Create a temporary **2.4 GHz-only SSID**, **or**
  - Stand far from the router so the phone drops to 2.4 GHz.
- Confirm **phone is on the 2.4 GHz SSID** before continuing.
- Wi-Fi password: avoid `&`, `%`, spaces and other odd chars if pairing keeps failing —
  some firmware mis-handles them. A temporary simple password rules this out.
- Security: WPA2 / WPA2-WPA3 mixed is fine; **pure WPA3-only** can fail — set the band to
  WPA2 or mixed during pairing.

### 2b. Pair in the app
1. Open **Broadlink** app → create / sign in to an account (cloud account is required by
   the app even though we control it locally later).
2. **Add device** → choose RM4 Mini (or "RM mini" / scan).
3. Enter the **2.4 GHz** SSID + password when prompted.
4. If the app can't find it: **manually enter AP mode** — hold the device's reset/power
   button **~5 seconds** until the LED **blinks rapidly**, then retry. A second long-press
   cycles blink-fast ↔ blink-slow if you overshoot.
5. Let it finish. The LED goes **solid** when joined.

### 2c. Capture the network details
- In the app, open the device → note its **IP address**.
- Note its **MAC** (also printed on the device / shown in router client list).

> If Stage 2 still fails after the above, jump to **Broadlink troubleshooting** at the
> bottom before moving on.

---

## Stage 3 — Static IPs (DHCP reservations)

The daemon hard-codes IPs, so they must not change.

1. Router admin → DHCP / LAN → **reservations**.
2. Reserve a fixed IP for the **Broadlink MAC**.
3. Reserve a fixed IP for the **Hue Bridge MAC**.
4. Reboot both devices so they pick up the reserved leases, then re-confirm IPs.

From the Pi, sanity-check both are reachable:
```bash
ping -c3 <BROADLINK_IP>
ping -c3 <HUE_BRIDGE_IP>
```

---

## Stage 4 — Verify the Pi can see the Broadlink locally

`wandd.py` talks to the Broadlink **directly on the LAN** (no cloud). Confirm before learning codes:

```bash
pip install broadlink phue
python3 -c "import broadlink; print(broadlink.discover(timeout=5))"
```
- Expect the RM4 Mini to appear with its IP/MAC.
- **Nothing found?** Pi and Broadlink are likely on different subnets/VLANs, or the device
  is **cloud-locked**. To unlock: Broadlink app → device → settings → toggle **"Lock device"
  OFF** (newer firmware locks the device to the cloud and blocks local `auth()`).

---

## Stage 5 — Configure and learn the wand's IR codes

Copy `src/wandd.py` and `src/wands.example.json` to `~/wandd` on the Pi, then:

```bash
cd ~/wandd && cp wands.example.json wands.json
```
- Set `hue_bridge_ip`, and for each wand its `broadlink_ip` and `light_name` (exact name
  from Hue app → Lights). See the README for every key.
- Then learn one wand at a time:
```bash
python3 wandd.py --learn --wand kid1
```
- Perform each of the 9 gestures on cue, wand pointed at its Broadlink, within the 5s window.
- Codes are written straight into `wands.json`. That Pi copy is the source of truth.

---

## Stage 6 — First Hue auth + check

1. **Press the link button on the Hue bridge**, then within 30s:
```bash
python3 wandd.py --check
```
2. `phue` writes a token to `~/.python_hue` — one time only.
3. `--check` exits 0 when the bridge, every light name, every Broadlink and all codes are OK.
   Each `FAIL` line says what to fix.
4. Optional: `python3 wandd.py --test --wand kid1` fires all 9 spells at the light, no wand needed.

---

## Stage 7 — Install as a service

```bash
sudo cp src/wandd.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable wandd
sudo systemctl start wandd
sudo systemctl status wandd      # should be active (running)
journalctl -u wandd -f           # live log — wave the wand, watch spells fire
```

---

## Broadlink Wi-Fi troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| App never finds device during pairing | Phone on 5 GHz / band steering | Force phone to 2.4 GHz SSID; disable 5 GHz temporarily |
| Pairing spins then fails | RM4 not in AP mode | Long-press reset ~5s until **rapid** blink, retry |
| Pairing fails only with your password | Special chars / WPA3-only | Temp simple WPA2 password, re-pair, then restore |
| Joins but app shows offline | Weak 2.4 GHz signal at install spot | Move closer to router or add 2.4 GHz extender |
| `broadlink.discover()` finds nothing | Different subnet/VLAN, or cloud-locked | Same-subnet check; toggle **Lock device OFF** in app |
| `device.auth()` raises / times out | Firmware cloud lock | Unlock in app as above; ensure correct IP |
| IP changes after reboot | No DHCP reservation | Add reservation (Stage 3) |

### Hardware facts to remember
- RM4 Mini: **2.4 GHz only**, IR only (no RF). LED solid = connected, rapid blink = AP mode.
- IR is **line-of-sight + directional** — aim the wand at the device, ~1–3 m.
- The app account is needed to *onboard*; once on Wi-Fi (+ unlocked), `wandd.py` runs fully **local**, no internet.
