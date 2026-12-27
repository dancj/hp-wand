---
name: verify
description: Verify the wand → Hue setup end to end. Lints the repo, checks the Pi's deployed copy matches, runs `wandd.py --check` on the Pi (config, Hue bridge, lights, Broadlink receivers), checks the systemd service, and offers a live `--test` spell run. Use when asked to verify, health-check, or "make sure everything works".
---

# Verify

Everything runs on the Pi over SSH. **Never run `wandd.py` on this machine** — it targets the Pi.

Pi: `nano-pi@192.168.1.2`, install dir `/home/nano-pi/wandd`, venv python `/home/nano-pi/wandd/.venv/bin/python3`.

Run the steps in order. Keep going after a failure so the report covers everything, unless SSH itself fails (then stop and report).

## 1. Repo (local, no hardware)

```bash
python3 -m py_compile src/wandd.py
python3 -m json.tool src/wands.json > /dev/null
```

## 2. Pi reachable + deployed copy in sync

```bash
ssh -o ConnectTimeout=5 nano-pi@192.168.1.2 'cat ~/wandd/wandd.py' | diff -q - src/wandd.py
ssh nano-pi@192.168.1.2 'cat /etc/systemd/system/wandd.service' | diff -q - src/wandd.service
ssh nano-pi@192.168.1.2 'cat ~/wandd/wands.json' | diff - src/wands.json
```

- `wandd.py` / `wandd.service` differ → report as drift. Ask before copying the repo version over.
- `wands.json` differs → expected when `--learn` ran on the Pi (it writes codes there). The **Pi copy is the source of truth for codes**. Report it; offer to pull it into the repo. Never overwrite the Pi's copy.

## 3. Hardware check

```bash
ssh nano-pi@192.168.1.2 'cd ~/wandd && .venv/bin/python3 wandd.py --check'
```

Exits 0 when all pass. Every `FAIL` line names its fix. Common ones:
- Hue `link button not pressed` → press the bridge button, then re-run.
- `light '...' not on bridge` → `light_name` must match the Hue app exactly. The error lists the real names.
- Broadlink timeout → the receiver is offline or its IP changed. See `docs/RUNBOOK.md`.
- `no code for ...` → `--learn --wand <name>` on the Pi. It's interactive, so the user runs it.

## 4. Service

```bash
ssh nano-pi@192.168.1.2 'systemctl is-enabled wandd; systemctl is-active wandd; journalctl -u wandd -n 30 --no-pager'
```

Flag: not enabled, not active, a restart loop, or `Error`/`Reconnect failed` lines in the journal. Don't restart the service without asking.

## 5. Live spell test (ask first: it changes real lights)

Ask the user: "Fire all 9 spells at <light> now?" Only on yes:

```bash
ssh nano-pi@192.168.1.2 'cd ~/wandd && .venv/bin/python3 wandd.py --test --wand <name>'
```

Takes ~27s per wand. Ask the user whether each spell looked right. The script can't see the light.

The last step needs a person: point the real wand at its receiver while `journalctl -u wandd -f` runs, and check for `Casting spell:` lines.

## Report

One table: step | pass/fail | detail. Then the fixes, in order.
