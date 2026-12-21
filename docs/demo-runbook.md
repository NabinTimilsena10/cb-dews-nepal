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
| `scripts/demo-firewall.ps1` | Once, as administrator: allows inbound port 80 on **Private** networks only, from the local subnet only. `-MobileHotspot` adds a second rule for Windows Mobile Hotspot only (section 6.2). `-Remove` deletes both rules |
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

Do sections 2-4 once before the day, including both hotspot fallbacks (section 6), on the
laptop you will use. Both were tested on 20 Dec 2026 (results in section 6).

---

## 2. On the day: start

1. Laptop on the Wi-Fi (or a hotspot, section 6), Docker Desktop running.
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
   Downloading the latest weather (Open-Meteo) and updating the risk levels...
   Weather download: OK, 384 readings saved (2026-12-21 10:37)
   Risk levels now (pilot wards):
       Pokhara-9    FLOOD      LOW
       Pokhara-9    LANDSLIDE  LOW
       Pokhara-11   FLOOD      LOW
       Pokhara-11   LANDSLIDE  LOW
     Last weather download (Open-Meteo, every 15 min): 2026-12-21 10:37 (0 min ago)

   CB-DEWS Nepal demo is running
     Website (public pages): http://192.168.1.95/
     Authority dashboard:    http://192.168.1.95/dashboard
     Django admin:           http://192.168.1.95/admin/
     API health:             http://192.168.1.95/api/health/
     Mobile app server:      http://192.168.1.95   (Settings > Advanced > Scan QR code)
   ```
   followed by the QR code. The address changes with the network, so always use what the
   script prints today. Show `demo-out\server-qr.png` full-screen so phones can scan it.
   The script downloads the weather once straight away (`manage.py refresh_weather`) and runs
   the risk engine, so the demo never starts with old data or UNKNOWN levels, e.g. after the
   laptop was asleep. Without internet it says so (see the table in section 7) and the demo
   still starts.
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
4. Optional: delete both firewall rules (administrator:
   `scripts\demo-firewall.ps1 -Remove`) and set the Wi-Fi back to **Public**. Turn off Mobile
   Hotspot or the phone's hotspot.
5. On your own phone, uninstall the LAN demo app before using `flutter run` again.

## 6. Fallback: the Wi-Fi blocks phone-to-laptop traffic

Many campus, hotel and guest Wi-Fi networks use **client isolation**: every device reaches
the internet, but not other devices. Symptom: the website opens **on the laptop**, but phones
get *"Cannot reach the server"* even though the network is Private and the firewall rule exists.

Then use a hotspot, so there is no venue Wi-Fi between the phones and the laptop. Two ways,
both tested on 20 Dec 2026 with the LAN demo app on a Poco X3 Pro (Android):

| | 6.1 Laptop joins the **phone's** hotspot | 6.2 Phones join the **laptop's** Windows Mobile Hotspot |
|---|---|---|
| Internet for push | phone's mobile data (laptop gets it through the phone) | laptop's Wi-Fi/Ethernet, shared with the phones |
| Laptop address | given by the phone, e.g. `10.14.151.186` (changes) | always `192.168.137.1` |
| Firewall | normal rule (1.1) + network set to **Private** | extra rule: `demo-firewall.ps1 -MobileHotspot` |
| Other phones | join the phone's hotspot | join the laptop's hotspot |
| Tested | app, phone browser, **push** | app (all screens), website from the laptop |

Push in 6.2 was not tested yet: it should work, because the phones get internet through the
laptop, but try one push (section 4) before the day.

### 6.1 Laptop on the phone's hotspot (recommended: simplest, push tested)

1. On the phone: Settings → Connection & sharing → **Portable hotspot** → On (this uses the
   phone's mobile data; push needs it).
2. Connect the laptop's Wi-Fi to the phone's hotspot.
3. Make that network **Private** on the laptop: Settings → Network & internet → Wi-Fi →
   *(hotspot name)* properties → Network profile type → **Private**. Windows remembers this
   for that hotspot name. The normal firewall rule (1.1) then covers it; nothing else to add.
4. Run `scripts\demo-start.ps1`. It picks the Wi-Fi address the phone gave the laptop
   (tested: `10.14.151.186`; a 10.x, 172.16-31.x or 192.168.x address, all accepted by the
   LAN demo app) and prints a **new QR code**.
5. In the app: Settings → Advanced → Scan QR code → **Use this address**. The phone that
   shares the hotspot can use the app too; other phones join its hotspot first.

Tested result: the app connected, the wards and all screens loaded, the phone's Chrome opened
`http://10.14.151.186/map`, and a SIMULATED alert published from the dashboard arrived as a
push notification on the phone (FCM through the phone's mobile data).

### 6.2 Phones on the laptop's Windows Mobile Hotspot

Windows gives the hotspot adapter (*Local Area Connection\* &lt;n&gt;*, a "Wi-Fi Direct Virtual
Adapter") **no network profile**: it is not listed by `Get-NetConnectionProfile` and cannot be
made Private. Windows Firewall treats it as **Public**, so the normal rule does not apply.
Tested: without an extra rule the app said *"Cannot reach the server"* and nothing reached
nginx.

1. Once, in PowerShell **as administrator** in the project folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1 -MobileHotspot
   ```
   This adds one rule, **"CB-DEWS demo (HTTP port 80, Windows Mobile Hotspot only)"**. It
   allows inbound TCP port 80 only when all of these hold:
   - the connection arrives on a Wi-Fi Direct virtual adapter (the hotspot's adapters);
   - it is sent to the laptop's hotspot address `192.168.137.1`;
   - it comes from a device on the hotspot (`192.168.137.0/24`).

   It is allowed on every profile (the hotspot counts as Public), but a café or campus Public
   Wi-Fi uses the normal Wi-Fi adapter and other addresses, so it stays blocked there.
2. Laptop: Settings → Network & internet → **Mobile hotspot** → Share my internet connection
   from: **Wi-Fi** (or Ethernet) → **On**. The page shows the hotspot's name and password.
3. Connect the phones to that hotspot.
4. Run `scripts\demo-start.ps1`. It notices the hotspot and uses **`192.168.137.1`**. It
   warns if the hotspot rule from step 1 is missing. Scan the new QR code in the app →
   **Use this address**.

Tested result: before step 1, "Cannot reach the server"; after it, the app connected, the
wards, alerts and safety content loaded and the phone registered for push. Django accepts
both the hotspot and the Wi-Fi address at once (`.env.demo`), so phones on the venue Wi-Fi
and on the hotspot can be used together if the Wi-Fi allows it.

Without any internet (no Wi-Fi, no mobile data), everything except push works: phones see
new alerts when they open or refresh the app.

## 7. Troubleshooting

| Problem | Check |
|---|---|
| `demo-start.ps1`: *No Wi-Fi or hotspot address found* | Connect to Wi-Fi or turn the hotspot on. Or give the address: `-Ip 192.168.x.x` |
| Warning: network is Public | Section 1.2 |
| Warning: firewall rule is missing | Section 1.1 |
| Port 80 already in use | Another web server is running (e.g. IIS, Skype). Stop it, or find it with `Get-NetTCPConnection -LocalPort 80` |
| Warning: *The weather download did not work* (`Weather download: FAILED`) | No internet on the laptop, or Open-Meteo is down. Open https://open-meteo.com in a browser; when it works, run `docker compose exec backend python manage.py refresh_weather`. Until then the levels use older data and turn UNKNOWN (grey) once it is 2 hours old; beat also retries every 15 minutes |
| Warning: *worker/beat is not running* or *Last weather download … late* | Internet working? `docker compose logs worker beat`. The demo shares the one beat with development (never start a second one: every job would run twice) |
| *No healthy answer from …/api/health/* | `docker compose logs demo-backend demo-web` |
| Website works on the laptop, not on phones | Same Wi-Fi? Network Private? Firewall rule? Otherwise client isolation: section 6 |
| Phones on the laptop's Mobile Hotspot cannot connect | The hotspot rule: `demo-firewall.ps1 -MobileHotspot` (6.2). The hotspot cannot be made Private |
| Did the phone's request reach the laptop? | `docker compose logs --since 5m demo-web`: the app's requests show `Dart/...`, a phone browser `Linux; Android`. (Docker Desktop shows every phone as `172.18.0.1`, not its own address) |
| App: *only http:// to a local network address* | The LAN demo app accepts `http://` only for 192.168.x.x, 10.x.x.x and 172.16-31.x.x |
| App: *This app only uses https:// addresses* | This is the standard app, not the LAN demo build (no yellow label in Settings). Install the LAN demo APK |
| No push on the phone | Internet on both? Notifications allowed? Ward chosen and saved? The publish dialog's push count; the alert page in the dashboard lists each delivery |
