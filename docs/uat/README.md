# User acceptance testing (UAT) kit

Everything needed to run the user tests of the CB-DEWS prototype with adult participants
(18+): 8 citizen tasks on the test phone and website, and 3 officer tasks on the dashboard.
All data in a session is SIMULATED and is deleted afterwards.

| File | What it is | Print? |
|---|---|---|
| [consent-form.html](consent-form.html) | Participant information sheet (participant keeps it) and consent form (researcher keeps it), Nepali + English | one set per participant |
| [facilitator-script.html](facilitator-script.html) | Preparation checklist, what to say, the 11 tasks with success criteria and time limits, officer task card, after-session steps | one copy |
| [observation-sheet.html](observation-sheet.html) | Page 1: citizen sheet. Page 2: officer sheet. Result A / H / F, time, hints, notes | one page per participant |
| [sus-questionnaire.md](sus-questionnaire.md) | SUS (10 standard items, English + Nepali) and 3 open questions, ready for Google Forms, with scoring | – |
| [results-template.md](results-template.md) | Tables for the final report: task success, SUS scores, themes, problems | – |
| [pdf/](pdf/) | PDF versions of the three printable HTML files | print these |
| print.css | Shared A4 print style for the HTML files | – |

To print from HTML instead: open the file in Edge or Chrome, press Ctrl+P, choose A4 and
turn off "Headers and footers".

## Commands

```powershell
docker compose exec backend python manage.py uat_setup                   # before EVERY session
docker compose exec backend python manage.py uat_setup --new-passwords   # if you lost the passwords
docker compose exec backend python manage.py uat_reset                   # shows what would be deleted
docker compose exec backend python manage.py uat_reset --confirm         # after the last session
```

**uat_setup** (code: `backend/apps/alerts/uat.py`) prepares this scenario in Pokhara-9:

- an APPROVED SIMULATED HIGH flood alert, which the facilitator publishes during citizen task C3;
- SIMULATED rain for the last hour. The real risk engine then makes its own SIMULATED automatic
  draft (a landslide alert, because the open flood alert prevents a second flood draft) for
  officer task O1. The public website shows Pokhara-9 at HIGH (SIMULATED) for task C2, but only
  for 1–2 hours: the command prints until when;
- one SIMULATED citizen report with a generated photo, SUBMITTED, for officer task O2;
- the evacuation centre "[DEMO] UAT practice shelter (not real)" for task C4;
- the accounts "UAT Officer (TEST)" (9800000090, AUTHORITY), "UAT Demo Reporter (TEST)" and
  "UAT Participant P01 (TEST)" … P12 (9800000101 …), all marked as test accounts with made-up
  numbers. A participant's practice report is therefore always SIMULATED. Passwords are
  printed only when they are new.

Run it again before each session: it cancels what the previous session used (published alerts,
the officer's own drafts) and makes a fresh prepared alert, automatic draft and demo report.

**uat_reset** deletes the UAT accounts and everything they made (alerts, deliveries, reports
with their photo files, audit entries), the SIMULATED automatic drafts, risk assessments and
rain of Pokhara-9 since the officer account was created, and the demo centre. Then it runs the
risk engine, so Pokhara-9 shows its real (modelled) risk again. The test phone keeps its push
registration. If a UAT account approved a real alert or reviewed a real report, it deletes
nothing and names it. Both commands run only with DEBUG on (the `backend` container).

**Note:** every phone subscribed to Pokhara-9 gets the SIMULATED pushes when alerts are
published in a session. Their titles say "UAT DEMO - NOT REAL" or "[SIMULATED]".

## Before the first session, check

- [ ] A Nepali speaker has proof-read the Nepali text (consent form, script, SUS translation).
- [ ] The contact line on the information sheet is filled in.
- [ ] The University or the supervisor does not need a formal ethics approval first; if one is
      needed, the approval number is added to the information sheet.
- [ ] The data-keeping promise on the information sheet (paper forms destroyed after the
      assessment) is one you will keep.
- [ ] A dry run with a friend, to check the timing (target 30–40 minutes).
