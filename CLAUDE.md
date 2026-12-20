# CB-DEWS Nepal — Project Brief for Claude Code

Community-Based Disaster Early Warning System for Nepal.
Final-year BSc IT project (Pokhara University), student: Nabin Timilsena, supervisor: Deepak Bastola.
The approved Investigation Report (IR) is the source of truth for scope.

## What this system is
A prototype platform for a pilot of 2 wards in Pokhara Metropolitan City that:
- collects weather / hydrological data on a schedule,
- assesses flood and rainfall-triggered landslide risk with transparent thresholds (LOW / MODERATE / HIGH / CRITICAL),
- shows risk, alerts, reports and evacuation centres on maps,
- sends alerts by mobile push (FCM) and SMS (Sparrow SMS),
- lets citizens report hazards with GPS location and photos.

It COMPLEMENTS DHM, BIPAD and official authorities. It never replaces them, never predicts earthquakes,
and never presents unverified data as official.

## Locked decisions (do not change without asking the student first)
- D1 Scope: flood + rainfall-triggered landslide, 2 pilot wards. Earthquakes = USGS feed shown as information only, never as warnings.
- D2 Stack: Django 5.2 LTS + Django REST Framework + GeoDjango; PostgreSQL + PostGIS; Celery + Celery Beat + Redis;
  React (Vite + TypeScript) + Leaflet/OpenStreetMap; Flutter (Android first); FCM; Sparrow SMS; Docker Compose.
- D3 One React app with three areas: public pages (no login), citizen account, authority/admin dashboard.
- D4 Every alert has source_type: OFFICIAL / ADMIN / AUTO_THRESHOLD / COMMUNITY / SIMULATED, always visible in the UI.
- D5 Threshold-generated alerts are created as DRAFT; an authority must approve before dispatch.
- D6 SOS = personal safety only (dial emergency number; SMS own location to own contacts from the phone). Not sent to authorities.
- D7 Nepali + English (ne/en) content from the start.
- D8 Privacy: store users' subscribed wards, never continuous GPS tracking. The phone may read GPS once, on the
  phone only, for sorting evacuation centres by distance and for the SOS "share my location by SMS". Only hazard
  reports send a location to our server; a location is never stored on the server except in a report.
- D9 Build a thin end-to-end slice first (admin creates alert -> push -> phone shows it), then deepen each layer.

## Roles
CITIZEN, COORDINATOR (ward level), AUTHORITY (municipal disaster staff), ADMIN.

## Repository layout
```
cb-dews-nepal/
├── backend/            Django project
│   ├── config/         settings (base/dev/prod), urls, celery.py
│   └── apps/           accounts, geo, monitoring, risk, alerts, reports, content, audit
├── web/                React (Vite + TypeScript)
├── mobile/             Flutter app
├── docs/               diagrams, API notes, report assets
├── docker-compose.yml  db (postgis), redis, backend, worker, beat
├── .env.example        template only; real .env is never committed
└── CLAUDE.md
```

## Core data model (v1)
User(role, phone, preferred_language) · Ward(boundary MultiPolygon 4326) · UserWardSubscription · Device(fcm_token)
DataSource(kind OFFICIAL/MODELLED/COMMUNITY/SIMULATED) · MonitoringPoint(Point) · Reading(unique point+source+observed_at)
Threshold(ward, hazard, metric RAIN_1H/RAIN_24H/RAIN_72H/RIVER_LEVEL) · RiskAssessment(triggered_by JSON)
Alert(source_type, status DRAFT/APPROVED/PUBLISHED/CANCELLED, expires_at required, supersedes self-FK) <-> Ward (M2M)
  "Active" = PUBLISHED and expires_at in the future (no EXPIRED status). Status changes only via alerts/services.py.
AuditLog(actor, action, target_type, target_id, details) written via audit.models.log_action()
AlertDelivery(channel PUSH/SMS, status, provider_ref) · HazardReport(Point, ward auto-set via ST_Contains (null =
outside the pilot wards), status SUBMITTED/UNDER_REVIEW/VERIFIED/REJECTED/DUPLICATE, duplicate_of, is_simulated,
alert = the DRAFT made from it) — status changes only via reports/services.py · ReportPhoto (cleaned JPEG, no
EXIF, private) · EvacuationCentre · EmergencyContact
SafetyGuideline(hazard, phase, language)

## How to work with the student
- The student must be able to explain every file in the viva. Work in SMALL steps.
- Before writing code, say briefly what you will create and why. After, explain what each new file does in plain language.
- Stop after each step and tell the student exactly how to run and verify it. Do not continue to the next step until it works.
- Suggest a git commit message after each working step.
- Never invent real disaster data. Demo/test data must be labelled SIMULATED.
- Never commit secrets. Use environment variables via .env (listed in .env.example).
- Prefer the simplest correct solution; no unnecessary dependencies.
- Write tests (pytest) for business logic such as the risk engine and alert dispatch.
- If a request conflicts with the locked decisions above, point it out and ask before proceeding.
## Running commands
- You may run these yourself without asking me to: docker compose up/build/restart/logs/ps,
  docker compose exec backend python manage.py makemigrations / migrate / shell,
  docker compose exec backend pytest, and read-only git commands (status, diff, log).
- Always run the tests after a change and fix failures before reporting back.
- NEVER run "docker compose down -v" or delete volumes without asking me first (it deletes the database).
- Interactive commands that need my password (e.g. createsuperuser): give me the command instead of running it.
- After I confirm a step works, you may commit with a clear message and push.

## Verification
- After each step, run the automated tests (docker compose exec backend pytest) AND a live
  end-to-end check yourself against the running containers, then report the results:
  docker compose exec backend python manage.py e2e_check [--with-risk]
- Live checks use the dedicated test staff account (role AUTHORITY), with phone and password
  from the .env variables E2E_STAFF_PHONE and E2E_STAFF_PASSWORD. Never use my personal account.
  Create the test account if it is missing (e2e_check does this).
- Test data must always be SIMULATED. Clean it up afterwards (cancel test alerts, clear simulated
  rain) unless I ask to keep it (e2e_check does this; --keep leaves it).
- Only ask me to check things you cannot check yourself (my phone, passwords, how something looks,
  approving commits), and tell me exactly what to look for.
- You may run adb reverse, flutter test, flutter analyze and flutter run on my phone
  (device 9d09eea8) yourself.