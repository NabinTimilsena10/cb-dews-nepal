# Demo runbook: laptop over Wi-Fi (viva day)

This shows CB-DEWS Nepal working on real phones **without a cloud server**. The laptop
runs everything in Docker. Phones on the same Wi-Fi use the website and the app through
one address, `http://<laptop-ip>/`.

```
 Phone (browser or LAN demo app) ──Wi-Fi──▶ Laptop, port 80
                                            nginx (demo-web)
                                              ├─ /api/, /admin/ ─▶ gunicorn + Django (demo-backend, DEBUG off)
                                              ├─ /static/       ─▶ Django admin CSS/JS
                                              └─ everything else ▶ React website (web/dist-demo)
                                            PostgreSQL/PostGIS, Redis, Celery worker + beat (same as development)
 Push notifications: worker ──internet──▶ Firebase (FCM) ──internet──▶ phone
```

**Push notifications still need the internet on both the laptop and the phone.** Everything
else (website, dashboard, app screens, reports) works on the local network alone.

This is a **demonstration set-up only**: plain HTTP, on a trusted Wi-Fi or the laptop's
own hotspot. A real deployment uses HTTPS (`config/settings/prod.py`) and the standard app.

| File | What it does |
|---|---|
| `scripts/demo-start.ps1` | Finds the laptop's Wi-Fi/hotspot address, writes `.env.demo`, builds the website, starts the `demo` profile, checks `/api/health/`, prints the addresses and a QR code (also saved as `demo-out/server-qr.png`) |
| `scripts/demo-stop.ps1` | Stops nginx and gunicorn (port 80 closes). Development services keep running, no data is deleted |
| `scripts/demo-firewall.ps1` | Once, as administrator: allows inbound port 80 on **Private** networks only, from the local subnet only. `-Remove` deletes the rule |
| `docker-compose.yml` (profile `demo`) | `demo-backend` (gunicorn, `config.settings.demo`) and `demo-web` (nginx on port 80) |
| `deploy/nginx-demo.conf` | The nginx rules shown in the diagram above |
| `backend/config/settings/demo.py` | DEBUG off, hosts and origins from `.env.demo`, cookies work over HTTP, nginx trusted as the one proxy, errors logged to the console |
| LAN demo APK (flavour `lanDemo`) | The app build that may use `http://` to a local network address. Shows "LAN demo build" in Settings and "CB-DEWS LAN demo" under its icon |

Run every command from the project folder, `D:\cb-dews-nepal`, in PowerShell. If Windows
refuses to run a script, start it like this:
`powershell -ExecutionPolicy Bypass -File scripts\demo-start.ps1`

---

## 1. Once, before viva day

### 1.1 Firewall rule (as administrator)

Windows Firewall blocks other devices by default. Open **PowerShell as administrator**
(Start menu → type PowerShell → right-click → *Run as administrator*), then:

```powershell
cd D:\cb-dews-nepal
powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1
```

It adds one rule, **"CB-DEWS demo (HTTP port 80, private networks only)"**:
- inbound TCP port 80, allowed only when Windows calls the network **Private**;
- only from devices on the same local network (`RemoteAddress LocalSubnet`).

On Public networks (cafés, guest Wi-Fi) port 80 stays blocked. And nothing listens on port 80
unless the demo is running. The script then lists your networks and warns about any that
are Public.

### 1.2 Make the network Private

Windows decides per network whether it is Public (strangers around: block) or Private
(trusted: allow the rule). The rule above only works on a **Private** network. Make only
your own trusted Wi-Fi Private, never a café or campus guest network.

- **Settings app:** Settings → Network & internet → Wi-Fi → *(your network)* properties →
  **Network profile type → Private network**.
- **Or PowerShell as administrator:**
  ```powershell
  Get-NetConnectionProfile                       # shows each network and its category
  Set-NetConnectionProfile -InterfaceAlias "Wi-Fi" -NetworkCategory Private
  ```

Windows remembers this per network (by name). `demo-start.ps1` warns if the network in use is
still Public.

### 1.3 The LAN demo app on the phones

The APK is built with the demo signing key, which is kept **outside the repository**:

- `C:\Users\ACER\.cbdews\cbdews-demo.jks`: the demo key (only for installing by hand, never for Google Play)
- `C:\Users\ACER\.cbdews\demo-signing.properties`: its passwords, read by `mobile/android/app/build.gradle.kts`

Build it (takes about 8 minutes):

```powershell
cd D:\cb-dews-nepal\mobile
flutter build apk --release --flavor lanDemo
```

The APK is at `mobile\build\app\outputs\flutter-apk\app-landemo-release.apk`.
To install it:
- **by USB:** `adb install mobile\build\app\outputs\flutter-apk\app-landemo-release.apk`
  (Xiaomi/MIUI phones show an "Install via USB?" prompt: tap **Install** within a few seconds);
- **without a cable:** copy the APK to the phone (USB file transfer, Bluetooth, or a shared
  drive), open it in the Files app, and allow "Install unknown apps" for that app when asked.

The LAN demo app has the same app id as the development app. A phone with the development
(debug) app must **uninstall it first**, because the two are signed with different keys.
Afterwards, `flutter run` installs the development app again (uninstall the demo first).

### 1.4 Try the whole thing once at home

Do sections 2-4 once before the day, including the hotspot fallback (section 6). The
hotspot path could not be tested when this runbook was written.

---

## 2. On the day: start

1. Laptop on the Wi-Fi (or hotspot, section 6), Docker Desktop running.
2. Start:
   ```powershell
   cd D:\cb-dews-nepal
   powershell -ExecutionPolicy Bypass -File scripts\demo-start.ps1
   ```
   It ends with:
   ```
     API: ok (database reachable, PostGIS 3.5.2)
     Website: ok
     worker: running
     beat: running
     Last weather download (Open-Meteo, every 15 min): 2026-12-20 16:00 (4 min ago)

   CB-DEWS Nepal demo is running
     Website (public pages): http://192.168.1.95/
     Authority dashboard:    http://192.168.1.95/dashboard
     Django admin:           http://192.168.1.95/admin/
     API health:             http://192.168.1.95/api/health/
     Mobile app server:      http://192.168.1.95   (Settings > Advanced > Scan QR code)
   ```
   followed by the QR code. The address changes with the network, so always use what the
   script prints today. Show `demo-out\server-qr.png` full-screen so phones can scan it.
3. Check on the laptop: open the website address in a browser.

Options: `-Ip 192.168.1.95` uses that address instead of detecting one.
`-SkipWebBuild` reuses the website built last time.

## 3. Connect the phones

**Website:** on any phone on the same Wi-Fi, open `http://<laptop-ip>/`. The phone camera
can also scan the QR code, which holds just that address.

**LAN demo app:**
1. Open **CB-DEWS LAN demo**. On first launch the setup screen says it cannot reach the server
   (it starts with `localhost`).
2. Scroll down. The yellow **LAN demo build** label is there. Open **Advanced** (उन्नत).
3. **Scan QR code** → point the camera at the laptop's QR code. The address is filled in
   and tested at once. (Or type the address and press **Test connection**.)
4. A green box says *"Connected. Tap 'Use this address' …"*. Tap **Use this address** in it.
   The button only appears after a successful test. The screen scrolls back up and the ward
   list loads from the laptop.
5. Choose a ward (Pokhara-9 or Pokhara-11) and **Save**. Allow notifications when asked.

Changing the server logs the app out (a login belongs to one server). The setting is
under the settings icon (⚙) later too.

## 4. Demo data and a test push

All demo data must be **SIMULATED** and is labelled so in the app and on the website.

**A push to the phones (needs internet on laptop and phone):**
1. On the laptop, open `http://<laptop-ip>/dashboard` and log in with a staff account.
2. **New draft** → source **SIMULATED** → ward Pokhara-9 (the ward the phones chose) → fill in →
   create → **Approve** → **Publish**. The publish dialog shows how many phones get a push.
3. The phones show the notification. The app lists the alert with the SIMULATED badge.

**Rain → risk engine → automatic draft:**
```powershell
docker compose exec backend python manage.py simulate_rain --ward 3 --mm-per-hour 80 --hours 1
```
Ward 3 = Pokhara-9, ward 4 = Pokhara-11. 80 mm in an hour is CRITICAL. The website shows the
higher risk, and the dashboard has a SIMULATED **draft** alert that an authority must approve
before anything is sent (decision D5).

**A citizen report:** in the app, log in or register, then **Report a hazard**. The app has
no "test" switch, so a report sent from the app is **not** marked SIMULATED. Write "DEMO,
not real" at the start of the description. In the dashboard under **Reports**, show
*Start review*, then **Reject** it with the note "Demo report, not a real hazard".
**Never verify a demo report.** Verified reports appear on the public map for 48 hours. If it
happens by mistake: open the report → **Withdraw verification** (note required). It becomes
Rejected and leaves the public map at once; the audit log keeps both steps. To show a verified report and a draft alert made from it, use a SIMULATED
one instead: `docker compose exec backend python manage.py simulate_report` (made by the test
citizen in the hidden test ward; see `e2e_check --with-reports`).

**Automatic check of the whole server (no phone needed):**
```powershell
docker compose exec backend python manage.py e2e_check --base-url http://<laptop-ip>
```
It runs through nginx and gunicorn on the hidden TEST wards and cleans up after itself.

## 5. Reset afterwards

1. Dashboard → **Alerts**: cancel every SIMULATED alert you published.
2. Remove simulated rain and test reports:
   ```powershell
   docker compose exec backend python manage.py simulate_rain --clear
   docker compose exec backend python manage.py simulate_report --clear
   ```
   Reports sent from the app by a person are kept, with their audit history. Reject any
   that are still open (note: "Demo report, not a real hazard").
3. Stop the demo (port 80 closes):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\demo-stop.ps1
   ```
4. Optional: delete the firewall rule (administrator:
   `scripts\demo-firewall.ps1 -Remove`) and set the Wi-Fi back to **Public**.
5. On your own phone, uninstall the LAN demo app before using `flutter run` again.

## 6. Fallback: the Wi-Fi blocks phone-to-laptop traffic

Many campus, hotel and guest Wi-Fi networks use **client isolation**: every device reaches
the internet, but not other devices. Symptom: the website opens **on the laptop**, but phones
get *"Cannot reach the server"* even though the network is Private and the firewall rule exists.

Use the laptop's own hotspot, so the phones connect to the laptop directly:

1. Settings → Network & internet → **Mobile hotspot** → share the laptop's Wi-Fi (or Ethernet)
   connection → turn it **On**. Note the hotspot's name and password.
2. Connect the phones to that hotspot.
3. Make the hotspot network Private if Windows lists it as Public (administrator):
   ```powershell
   Get-NetConnectionProfile          # the hotspot is usually "Local Area Connection* <n>"
   Set-NetConnectionProfile -InterfaceAlias "Local Area Connection* <n>" -NetworkCategory Private
   ```
4. Run `scripts\demo-start.ps1` again. It notices the hotspot and uses **192.168.137.1**
   (Windows' fixed hotspot address). Scan the new QR code in the app.

Push notifications still need the internet. With the hotspot sharing the laptop's internet
connection, the phones get it through the laptop. Without any internet, everything except
push works: phones see new alerts when they open or refresh the app.

## 7. Troubleshooting

| Problem | Check |
|---|---|
| `demo-start.ps1`: *No Wi-Fi or hotspot address found* | Connect to Wi-Fi or turn the hotspot on. Or give the address: `-Ip 192.168.x.x` |
| Warning: network is Public | Section 1.2 |
| Warning: firewall rule is missing | Section 1.1 |
| Port 80 already in use | Another web server is running (e.g. IIS, Skype). Stop it, or find it with `Get-NetTCPConnection -LocalPort 80` |
| Warning: *worker/beat is not running* or *Last weather download … late* | Internet working? `docker compose logs worker beat`. The demo shares the one beat with development (never start a second one: every job would run twice) |
| *No healthy answer from …/api/health/* | `docker compose logs demo-backend demo-web` |
| Website works on the laptop, not on phones | Same Wi-Fi? Network Private? Firewall rule? Otherwise client isolation: section 6 |
| App: *only http:// to a local network address* | The LAN demo app accepts `http://` only for 192.168.x.x, 10.x.x.x and 172.16-31.x.x |
| App: *This app only uses https:// addresses* | This is the standard app, not the LAN demo build (no yellow label in Settings). Install the LAN demo APK |
| No push on the phone | Internet on both? Notifications allowed? Ward chosen and saved? The publish dialog's push count; the alert page in the dashboard lists each delivery |
