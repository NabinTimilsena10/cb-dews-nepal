# User acceptance testing – results (template)

Copy these tables into the final report and fill them in from the observation sheets and the
Google Form export. Use participant codes only, never names. Replace every `…`.

## 1. Method summary

| Item | Value |
|---|---|
| Dates and place | … |
| Participants | … citizens, … officers (total N = …) |
| Age groups | 18–29: … · 30–44: … · 45–59: … · 60+: … |
| Language used | Nepali: … · English: … · both: … |
| Device | Test phone (Android, CB-DEWS app, lanDemo build) and laptop dashboard over local Wi-Fi |
| Data | All SIMULATED (uat_setup). Deleted afterwards with uat_reset on … |
| Session length | median … min (range … – …) |
| Instruments | 8 citizen tasks, 3 officer tasks, SUS (10 items, EN + NE), 3 open questions |

## 2. Participants

| Code | Role | Age group | Language | Own smartphone | Notes |
|---|---|---|---|---|---|
| P01 | Citizen | … | … | … | … |
| P02 | … | … | … | … | … |

## 3. Task results

**Definitions.** Alone = success with no hint. With help = success after any hint. Failed = gave
up, time limit, or wrong answer. Success rate = (alone + with help) / n. Unassisted rate = alone / n.

### 3a. Per task

| Task | n | Alone | With help | Failed | Success rate | Unassisted rate | Median time (mm:ss) | Main problem seen |
|---|---|---|---|---|---|---|---|---|
| C1 Set language and ward | … | … | … | … | …% | …% | … | … |
| C2 Find current risk | … | … | … | … | …% | …% | … | … |
| C3 Read demo alert, say what to do | … | … | … | … | …% | …% | … | … |
| C4 Find nearest evacuation centre | … | … | … | … | …% | …% | … | … |
| C5 Find disaster hotline | … | … | … | … | …% | …% | … | … |
| C6 Report hazard with photo | … | … | … | … | …% | …% | … | … |
| C7 Check report status | … | … | … | … | …% | …% | … | … |
| C8 Flood guideline offline | … | … | … | … | …% | …% | … | … |
| O1 Review and publish auto-draft | … | … | … | … | …% | …% | … | … |
| O2 Verify report with message | … | … | … | … | …% | …% | … | … |
| O3 Create manual alert | … | … | … | … | …% | …% | … | … |
| **All citizen tasks** | … | … | … | … | …% | …% | – | – |
| **All officer tasks** | … | … | … | … | …% | …% | – | – |

### 3b. Per participant (A = alone, H = with help, F = failed)

| Code | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | Tasks succeeded |
|---|---|---|---|---|---|---|---|---|---|
| P01 | … | … | … | … | … | … | … | … | … / 8 |

| Code | O1 | O2 | O3 | Tasks succeeded |
|---|---|---|---|---|
| P… | … | … | … | … / 3 |

### 3c. Extra observations

| Observation | Count | Of n |
|---|---|---|
| Noticed the SIMULATED / DEMO label on the risk (C2) without being told | … | … |
| Noticed the DEMO label on the alert (C3) | … | … |
| Push notification arrived during C3 | … | … |
| Officer checked source / ward / expiry before publishing (O1) | … / … / … | … |
| Officer copied the Nepali text instead of typing it (O3) | … | … |

## 4. System Usability Scale

Score per participant = 2.5 × (Σ(odd item − 1) + Σ(5 − even item)); range 0–100 (see
sus-questionnaire.md).

### 4a. Per participant

| Code | Role | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 | SUS score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | … | … | … | … | … | … | … | … | … | … | … | … |

### 4b. Summary

| Group | n | Mean | SD | Median | Min | Max |
|---|---|---|---|---|---|---|
| Citizens | … | … | … | … | … | … |
| Officers | … | … | … | … | … | … |
| All | … | … | … | … | … | … |

**How to read it.** A SUS score of about 68 is the average found across many published
studies (Sauro, 2011). Bangor, Kortum and Miller (2009) give adjective ratings for comparison:
mean scores of about 51 for "OK", 71 for "Good" and 86 for "Excellent". With a small sample
(N = …), give the median and range and do not claim more precision than that. Report
citizens and officers apart, because they used different parts of the system.

### 4c. Items with the most disagreement (optional)

| Item | Mean answer (1–5) | Comment |
|---|---|---|
| … | … | … |

## 5. Themes from the open questions and the observation notes

Read every answer and note. Give each idea a short code, group the codes into themes, then
count how many **participants** (not comments) mention each theme. Use quotes without names,
only from participants who ticked "Yes" to quotes on the consent form.

| Theme | What it means | Participants (of N) | Example quote (code) | Related tasks | Suggested change | Priority (high / medium / low) |
|---|---|---|---|---|---|---|
| e.g. Language | Nepali text clear / unclear in places | … | "…" (P0…) | C1, C3 | … | … |
| e.g. Finding the risk | Risk only on the website, not in the app | … | "…" | C2 | … | … |
| e.g. Trust and labels | Understanding of DEMO / SIMULATED / source labels | … | "…" | C2, C3, O1 | … | … |
| … | … | … | … | … | … | … |

Split by question:

| Question | Main themes (participants) |
|---|---|
| 11 Liked most | … |
| 12 Most difficult / confusing | … |
| 13 One change | … |

## 6. Usability problems found

| # | Problem | Where | Participants affected | Severity (1 cosmetic – 4 blocks the task) | Fix / future work |
|---|---|---|---|---|---|
| 1 | … | … | … / N | … | … |

## 7. Conclusion (short)

- Acceptance: … of 11 tasks reached a success rate of at least …% (choose and justify the target
  before the testing, for example 80%).
- SUS: citizens …, officers … (…).
- Most important changes: …
- Limits: small sample, one test phone, practice (SIMULATED) scenario in a quiet room, not a
  real emergency; a researcher-translated Nepali SUS.

## References

- Brooke, J. (1996). SUS: A "quick and dirty" usability scale. In P. W. Jordan et al. (Eds.), *Usability Evaluation in Industry* (pp. 189–194). Taylor & Francis.
- Bangor, A., Kortum, P., & Miller, J. (2009). Determining what individual SUS scores mean: Adding an adjective rating scale. *Journal of Usability Studies, 4*(3), 114–123.
- Sauro, J. (2011). *A Practical Guide to the System Usability Scale*. Measuring Usability LLC.
