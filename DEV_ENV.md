# PitchSim — Development Environment

## OS / Distro

- **Distro:** CachyOS (Arch Linux derivative)
- **Kernel:** 7.0.8-1-cachyos
- **Arch:** x86_64

## Tool Versions

| Tool | Version |
|------|---------|
| Swift | 6.1 (swift-6.1-RELEASE), target `x86_64-unknown-linux-gnu` |
| xtool | commit `028ab87` (dirty) — built from source |
| Python | 3.14.4 |
| pip | 26.1.1 |
| uvicorn | 0.49.0 |

## Network

| Detail | Value |
|--------|-------|
| Hostname | `OlliesCachy` |
| IP (wlan0) | `192.168.0.211/24` |
| Gateway | `192.168.0.1` |
| Interface | `wlan0` (WiFi) |

## Backend

- Launched via: `uvicorn server.app.main:app --reload` (or `docker compose up --build`)
- Local URL: `http://127.0.0.1:8000`
- LAN URL: `http://192.168.0.211:8000`
- API docs: `http://127.0.0.1:8000/docs`

## iOS Device

- **Dev workflow:** `xtool setup` → `xtool devices` → `xtool dev`
- **API base URL resolution:**
  1. `Info.plist` key `PitchSimAPIBaseURL` (set via `Info.xtool.plist` override)
  2. Fallback: `http://127.0.0.1:8000`
- **Current override:** `http://192.168.0.211:8000` (in `Info.xtool.plist`)
- **ATS:** `NSAllowsArbitraryLoads` = `true` (set in both `Info.plist` and `Info.xtool.plist`)

> Update `Info.xtool.plist` → `PitchSimAPIBaseURL` when the dev machine's WiFi IP changes.
