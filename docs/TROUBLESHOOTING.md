# PitchSim — Troubleshooting Guide

## iOS App Cannot Connect to Backend

### Symptom

The health check shows "unreachable". Tcpdump shows SYN packets from the iPhone arriving at the dev machine but no SYN-ACK response.

### 1. Firewall: UFW (most common on Arch/CachyOS)

UFW is enabled by default on many distros and **blocks all incoming connections** unless explicitly allowed.

**Check if UFW is blocking:**

```bash
dmesg | grep "UFW BLOCK" | grep "DPT=8000"
```

or watch live:

```bash
journalctl -k -f | grep "UFW BLOCK"
```

**Fix:**

```bash
sudo ufw allow 8000/tcp
sudo ufw reload
```

Verify the rule took effect:

```bash
sudo ufw status verbose | grep 8000
```

### 2. Server Bound to 127.0.0.1 Only

Uvicorn defaults to `127.0.0.1`, which is not reachable from other devices.

**Check:**

```bash
ss -tlnp | grep 8000
```

If it shows `127.0.0.1:8000`, the server is localhost-only.

**Fix:**

```bash
uvicorn server.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. App Transport Security (ATS)

iOS blocks plain HTTP on physical devices unless ATS is configured to allow it.

**Check:** `Info.plist` and `Info.xtool.plist` must contain:

```xml
<key>NSAppTransportSecurity</key>
<dict>
    <key>NSAllowsArbitraryLoads</key>
    <true/>
</dict>
```

### 4. Wrong IP / Stale Plist Value

`Info.xtool.plist` hardcodes the dev machine's LAN IP. If the machine's WiFi IP changes, the app will try to connect to a dead address.

**Check the current IP:**

```bash
hostname -I
```

**Update in:** `app/ios/PitchSimScaffold/Support/Info.xtool.plist`

```xml
<key>PitchSimAPIBaseURL</key>
<string>http://<current-ip>:8000</string>
```

### 5. Server Not Running / Crashed

The reloader can sometimes leave the server in a bad state.

**Check:**

```bash
ss -tlnp | grep 8000
```

**Restart:**

```bash
uvicorn server.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 6. Network Isolation / Different Subnet

If the iPhone and dev machine are on different WiFi bands (2.4 GHz vs 5 GHz) or VLANs, they may not be able to communicate directly.

**Verify:**

```bash
ping <iphone-ip>
```

## Verification Flow

After making changes, verify end-to-end:

1. From the dev machine:
   ```bash
   curl http://127.0.0.1:8000/api/v1/health    # local
   curl http://192.168.0.211:8000/api/v1/health  # LAN IP
   ```

2. From the iPhone (in Safari):
   Navigate to `http://192.168.0.211:8000/api/v1/health` — should show JSON response.

3. In the app:
   Tap "Check Server Health" button.
