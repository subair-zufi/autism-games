# Master Study Blueprint — VR Social-Skills Games at BUDS Schools

*Version 0.2 · 2027-01-01 · owner: farhanpeecee*

This is the **conduct-of-study protocol** — the single document that ties together the
pieces already written and tells you, step by step, how to actually run the study in
BUDS schools. It does not repeat the instruments; it references them:

- Outcome measures (VR-PGS, ATEC) → [`pre-post-test-protocol.md`](pre-post-test-protocol.md)
- VR acceptability/usability → [`vr-ux-protocol.md`](vr-ux-protocol.md)
- Content validity of the games → `validation/content-validity-dossier.docx`
- Data → sheets/analysis → [`analysis-guide.md`](analysis-guide.md)
- Forms → `validation/` (consent, ISAA record, VR-PGS and ATEC (translated), expert CVI,
  `vr-session-experience-record.*`, `vrnq-rating-sheet.*`)

> **BUDS context assumption (confirm before finalizing).** BUDS is treated here as the
> Kerala Kudumbashree / Local Self-Government network of special schools for children with
> intellectual and developmental disabilities (including autism). If your target is a
> specific BUDS school / district cluster, drop its name, district, class list, and
> student roster into §4 and §6 — several numbers below depend on it.

---

## 1. One-paragraph summary

We evaluate whether a suite of **360°/VR** games that train three social-communication
skills — **emotion identification, turn-taking, and joint attention** — produces measurable
gains in the everyday social behaviour parents report, in autistic children aged 7–15 attending
BUDS schools, while confirming the intervention is **acceptable and tolerable** in a headset.
Design: a **cluster-randomized, waitlist-controlled** rollout across BUDS classrooms with the
parent-reported **VR-PGS** as the primary outcome, **ATEC** as the secondary outcome, in-app
telemetry as a process measure, and a VR user-experience protocol as a parallel acceptability
study. Primary endpoint: pre→post change on the three VR-PGS skill domains.

---

## 2. Objectives, questions, hypotheses

Primary and secondary questions map 1:1 to the [analysis guide](analysis-guide.md) (Q1–Q9).

| # | Objective | Question | Endpoint |
|---|-----------|----------|----------|
| **O1 (primary)** | Efficacy in everyday behaviour | Does VR game training increase the trained behaviours parents see? | VR-PGS emotion recognition, turn-taking, joint attention (means, 0–4) |
| **O1b (secondary)** | Wider change | Does autism-related difficulty change? | **ATEC total** (lower is better); subscales Holm-corrected; VR-PGS generalisation domain |
| O2 | Acquisition | How fast do children learn in-game? | Trial-level learning slopes (`trials` sheet) |
| O3 | Dose–response | Does more VR play → more gain? Minimal effective dose? | `dose` (VR sessions) × VR-PGS change |
| O4 | Moderation | Who benefits most (IQ, age, autism level, gender)? | Aptitude-by-treatment interactions on `summary` |
| O5 | VR process / attention | What does head-scan behaviour say about how the child attends in the headset? | `trials` (VR only) + head-scan telemetry |
| **O6 (co-primary)** | User experience | Can these children use, tolerate and enjoy the headset, and does that change across sessions? | Per-session record: n-of-N completed a full session; play-again across sessions; independence trajectory |

**H1 (primary):** the three VR-PGS skill domains rise pre→post, and more than in the waitlist arm.
**H1b (secondary):** the ATEC total falls, and more than in the waitlist arm.
**H0:** no difference in change between arms.

---

## 3. Design

**Recommended primary design: cluster-randomized waitlist control (stepped rollout).**

- Unit of randomization = **classroom** (or school, if only a few children per class), not
  child — avoids contamination and fits how BUDS runs sessions.
- Clusters randomized to **Immediate** arm or **Waitlist** arm.
- Immediate: baseline (T0) → 8-week intervention → post (T1) → follow-up (T2).
- Waitlist: baseline (T0) → 8 weeks *business-as-usual* → post (T1, serves as a
  no-treatment comparison over the same window) → then receives the intervention
  (ethical: everyone eventually gets it) → its own post.
- This gives a **between-arm contrast at T1** on top of the within-child pre→post. It is the
  study's main defense against maturation and repeated rating. It does not remove parent
  expectancy ([protocol §4](pre-post-test-protocol.md)).

**Fallback if only one school / too few clusters:** single-arm pre–post–follow-up. With only
parent report and no control group, a gain could not be separated from maturation or expectancy
and **must be reported as preliminary**. Dose-response from the telemetry is then the main
supporting evidence.

Either way, the **user-experience strand (O6)** runs on every child who uses the
headset — it is single-arm by nature (descriptive, per-child).

---

## 4. Setting — BUDS schools

- Confirm: which school(s)/district, number of classrooms, students per class, staff
  (teachers/aides) available, a quiet place to interview parents,
  power and **reliable Wi-Fi** (the app needs a connection to start a game), and a safe seated space for headset use.
- Two spaces needed per site: (a) a quiet room where a parent can answer VR-PGS and ATEC
  privately, (b) an **intervention space** with a **Meta Quest** and a safe seated area. A
  tablet/laptop is useful for demonstrating the desktop build to staff and families, but it is
  not an intervention device.
- Log site constraints that affect dose (session length limits, transport/attendance
  patterns, term calendar/holidays) — these bound O3.

---

## 5. Participants

**Inclusion:** enrolled BUDS student; age 7–15; clinical/educational diagnosis of ASD
(or ASD + ID) on record; parent/guardian consent + child assent where possible; able to
sit for a short structured task with support.

**Exclusion:** uncorrected visual/auditory impairment that invalidates the stimuli;
active seizure disorder not medically cleared for screen/VR exposure (VR-specific — see
§13); acute behavioral crisis at the time of screening.

**Characterize every child at baseline** (covariates for O4, `participants` sheet):
- Age, gender, class.
- **ISAA** (Indian Scale for Assessment of Autism) severity — a **participant
  characteristic recorded once at T0, exactly like the IQ score**, never a pre/post outcome.
  Form in `validation/isaa-record-form.docx/pdf`.
- IQ / developmental level (existing school records, or a brief measure) → `iq_band`.
- Verbal level / communication mode; Malayalam as language of administration.

The pre/post measures are **VR-PGS** (primary) and **ATEC** (secondary), both parent-reported
([protocol](pre-post-test-protocol.md)).

**Sample size.** Fill in once cluster counts are known. Rule-of-thumb targets:
- Efficacy (O1): power a moderate within-child effect on each of three domains (d_z ≈ 0.5,
  α = .05/3) at 80% → ~44 completers paired; inflate for clustering (design effect 1 + (m−1)·ICC)
  and ~20% attrition. Report as a **feasibility-bounded** target, not a hard power promise, given
  a heterogeneous small population — the pre-registered per-child **Reliable Change Index**
  (n-of-N improved) is the honest headline for small N.
- Acceptability (O6): descriptive; every headset user contributes. Aim ≥ 15–20 children
  through at least 2 headset sessions to see learnability.

---

## 6. Recruitment & consent

1. Approach BUDS management / LSGD with the **data-collection request letter**
   (`validation/data-collection-request-letter.docx`) → site permission.
2. Parent/guardian information session (Malayalam) → **parental consent form**
   (`validation/parental-consent-form.docx`). Consent covers: participation,
   **video recording** of VR sessions where used, the parent interviews, in-app data logging, and data retention.
3. **Child assent** appropriate to communication level (pictorial yes/no); a child
   removing the headset or refusing a task is honored as withdrawal of assent for that
   activity (see VR stop-rule).
4. Enroll → assign a **participant code** (`participant_code`); keep the code↔identity key
   separate from all data (see §11).

---

## 7. Ethics & approvals (do before any data collection)

- [ ] **Institutional Ethics Committee** approval (a recognized IEC; if the researcher is
      university-affiliated, that IRB/IEC). Autistic minors with ID = vulnerable population,
      so expect scrutiny of assent, VR safety, and data.
- [ ] **BUDS / Kudumbashree / LSGD site permission** (letter above).
- [ ] **Consent + assent + child-video** approved as part of the ethics package.
- [ ] **Trial/study registration** where applicable (e.g. CTRI for a prospective
      interventional study in India) — register **before** enrolling the first child.
- [ ] **Data protection** plan (DPDP-aware): storage, access, retention, destruction.
- [ ] **VR safety addendum**: seizure/photosensitivity screening, hygiene between users,
      cybersickness stop-rule (from the VR-UX protocol) filed with the IEC.

---

## 8. Intervention

**Content — the intervention is the VR (360°) build only.** Six games, two per trained skill:
- Emotion: **Emotion Room 360**, **Emotion Cinema 360**.
- Turn-taking: **Playroom 360**, **Football 360**.
- Joint attention: **Museum 360**, **Park 360**.

**Desktop builds are demonstration only.** The flat versions (Emotion Recognition, Emotion
Clips, Block Buddies, Roll-Back Buddy, Museum Look, Look What I Found!) stay in the app to
show the games to staff, families, the ethics committee and the expert CVI panel without a
headset, and to let a child see what a game is before donning one. They are **not** an
intervention condition and **not** a fallback dose: desktop play contributes nothing to O1 or
O3. Use the Home **play-mode toggle** set to 🥽 VR HMD for every intervention session.

**Delivery.** Meta Quest, seated, one child at a time, facilitator present throughout. Mode is
logged on every trial (`xr_presenting`); **all efficacy and dose analyses filter to
`xr_presenting = 1`**, so any stray desktop play is excluded at analysis rather than
contaminating the dose.

**Children who cannot tolerate the headset.** VR tolerance is not an inclusion criterion —
screening for it would bias the sample toward the children most likely to benefit. A child who
cannot wear the headset stays enrolled, contributes T0/T1/T2 and acceptability data, and is
analyzed under ITT with a dose of zero; that is a finding about reach, not a dropout. Record
the reason via the VR stop-rule log.

**Dose (the intervention "prescription").** Define and hold constant:
- Target **~3 sessions/week for 8 weeks** (~20–24 sessions), ~15–20 min each, adjusted per
  child tolerance. Record actual dose — it *is* O3, not just adherence bookkeeping
  (`dose` sheet: `n_sessions`, `total_minutes`, `span_days`, `median_gap_days`).
- Difficulty is freely selectable (levels are not locked, per commit `79d142d`); the app's
  own progression drives within-game leveling. Facilitator supports but does not do
  hand-over-hand answering (log `ADULT-HELP`).

**Facilitator role.** BUDS teacher/aide + trained study facilitator run sessions; they do
**not** read VR-PGS to parents of children they facilitate (§10).

---

## 9. Measures

| Layer | Instrument | Doc | Timing |
|-------|-----------|-----|--------|
| **Primary outcome** | **VR-PGS** (22 items, 4 domains, parent report read aloud) | [pre-post-test-protocol.md](pre-post-test-protocol.md) §1 | T0, optional midpoint, T1, T2 |
| **Secondary outcome** | **ATEC** (77 items, parent report) | [pre-post-test-protocol.md](pre-post-test-protocol.md) §2 | T0, T1, T2 |
| **Baseline characterization** | ISAA severity, IQ/dev level, demographics — recorded once, as participant characteristics | `validation/isaa-record-form.*` | T0 |
| **Process / mechanism** | In-app telemetry (trials, latency, head-yaw, dose) | [analysis-guide.md](analysis-guide.md) | continuous |
| **User experience (co-primary O6)** | Per-session experience record — eleven fixed items (child ×3, trainer ×5, free text ×3), collected on the trainer console | [vr-ux-protocol.md](vr-ux-protocol.md) | every VR session |
| **VR software quality** | VRNQ, rated by the expert panel and facilitators — not by the children | [vr-ux-protocol.md](vr-ux-protocol.md) · `validation/vrnq-rating-sheet.*` | once per game |
| **Content validity** | Expert CVI panel on the games | `validation/content-validity-dossier.docx` + `expert-cvi-rating-form.docx` | pre-study |

VR-PGS is the primary efficacy measure; ATEC sits beyond it as the wider measure; telemetry is the
process measure that links in-game learning (O2) to the outcome (O1) and dose (O3).

---

## 10. Blinding, randomization, counterbalancing

- **Parents cannot be blind** to their child's participation. The person reading VR-PGS is not a
  session facilitator and, where feasible, is blind to arm; earlier forms are never shown.
- The **same parent/guardian** reports at every timepoint. A **second informant** rates ≥30% of
  children on VR-PGS for agreement (ICC ≥ .70 per domain).
- For the user-experience record there is no video coding: a second trainer independently rates
  Part B on ~1 session in 4, and the agreement between the two raters is reported.
- **Cluster randomization:** classrooms to Immediate/Waitlist by a concealed sequence
  (e.g. sealed envelopes / offline RNG), stratified by school and class age profile.
- **VR game-order** counterbalanced A/B per the VR-UX protocol.

---

## 11. Data management

- **Source of truth = the app's exports** (Admin dashboard / API), see
  [analysis-guide.md §1](analysis-guide.md). VR-PGS and ATEC scores are entered through the
  assessment import (`assessments` sheet); item responses are kept in a separate coded sheet.
- **Telemetry prerequisites to verify BEFORE go-live** (from the VR review, M1–M5):
  `xrPresenting` flag, head-yaw sampling 5–10 Hz, TTS-`onend` latency, mis-tap/hint fields.
  Pilot must confirm these are actually logged — `xrPresenting` now gates which data count as
  intervention at all, so a logging failure costs the dose denominator, not just O5.
- **Coding key separation:** the `participant_code ↔ child identity` map lives in a single
  access-controlled file, never in any data sheet or video filename.
- **Outcome forms:** collected by the data manager, filed by `participant_code` only; a completed
  T0 form is never visible when T1 is answered.
- **Video** (only if sessions are recorded): stored encrypted, access limited, destroyed per the
  retention plan approved by the IEC.
- **Backups:** one encrypted off-device copy. Steps recorded during a brief Wi-Fi drop are sent
  when it returns, but a game cannot be started without a connection.
- Use `sample-data/dummy_research_data.xlsx` to build and test the entire analysis pipeline
  **before** real data exists (real export shapes for the telemetry, fake values).

---

## 12. Analysis plan (pre-registered)

Pre-register O1's endpoints and RCI thresholds **before** unblinding. Then, per
[analysis-guide.md §4](analysis-guide.md):

- **O1:** Wilcoxon per VR-PGS skill domain pre→post + between-arm (Immediate vs Waitlist) at T1;
  **RCI per child** ("n of N improved").
- **O1b:** the same tests on the ATEC total (lower is better), with subscales Holm-corrected.
- **O2:** mixed-effects logistic growth on `trials`.
- **O3:** regress gain on dose; test minimal effective dose / diminishing returns.
- **O4:** aptitude-by-treatment interactions (IQ, age, autism level, gender) — small N ⇒
  report effect sizes over *p*.
- **O5:** head-scan telemetry on VR trials as a process/attention measure (no flat
  comparison condition exists — the intervention is VR only).
- **O6** (analysis guide Q9): per-item, per-child — **no single UX score**; safety headline =
  n-of-N completed a full session; plot each item against `visit_index` per child; lead
  the engagement story with play-again rather than the fun rating, which sits near its
  ceiling; flag any rating-vs-behaviour discrepancy explicitly.
- **Missingness:** pre-declare ITT vs completer; a child with no T1 form is a dropout.

---

## 13. Risk, safety, adverse events

- **Cybersickness** is a safety gate, not a metric: the child is asked how they feel at the
  end of every session, and the **stop rule** ([VR-UX protocol](vr-ux-protocol.md)) overrides
  all data collection. No validated sickness score is collected — the item is a
  pre-specified trigger, and sickness is reported as sessions stopped, not as a score. A
  stopped session is a *finding*, not missing data.
- **Photosensitivity/seizure:** screen out un-cleared seizure disorders; brief flashing
  check; medical clearance on file.
- **Sensory distress / face-proximity aversion** (Emotion Room/Cinema 360): coded, and
  child removal = honored withdrawal of assent.
- **Hygiene:** wipe headset/facial interface between children; disposable liners if
  available.
- **Distress escalation:** predefined calming/exit routine; BUDS staff present; safe-exit
  affordance rehearsed each session.
- **Adverse-event log** + reporting path to the IEC.

---

## 14. Phases & timeline (master Gantt)

| Phase | Weeks | Activities | Gate to next phase |
|-------|-------|-----------|--------------------|
| **0. Approvals & content validity** | 1–6 | IEC submission; BUDS/LSGD permission; trial registration; run **expert CVI panel** on the games; finalize translations (forward–back) | Ethics + site approved; CVI acceptable |
| **1. Setup & telemetry check** | 5–7 | Headsets provisioned; verify telemetry M1–M5 logging (incl. `xrPresenting`); VR-PGS and ATEC translations prepared; build analysis pipeline on dummy data; train facilitators on the Part B anchors until two raters agree | Telemetry confirmed; trainers calibrated; outcome forms frozen |
| **2. Pilot** | 7–10 | Translation validation, test–retest for the RCI, second-informant ICC, "no opportunity" counts per item; VR stop-rule & comprehension pilot (4–6 children); two trainers rate 5 pilot sessions independently | Pilot checklists (both protocols) passed |
| **3. Baseline (T0)** | 10–12 | Consent/assent; demographics + ISAA + IQ; **VR-PGS and ATEC** from the named parent/guardian; randomize clusters | All enrolled children baselined |
| **4. Intervention** | 12–20 | ~8 weeks of **VR** play; continuous telemetry + the per-session record after every session; adherence/dose tracking | Dose window complete |
| **5. Post (T1)** | 20–21 | **VR-PGS and ATEC** from the same respondent 3–7 days after the last session; waitlist arm posted then crossed over | Post data collected |
| **6. Follow-up (T2)** | 24–29 | VR-PGS and ATEC (same respondent), 4–8 weeks post; retention | — |
| **7. Analysis & write-up** | 29–36 | Unblind after lock; run pre-registered plan; report | Manuscript / thesis |

(Overlaps are intentional; Phase 0 CVI can run while approvals are pending.)

---

## 15. Team & roles

| Role | Responsibility |
|------|----------------|
| PI / researcher | Protocol, ethics, registration, analysis, reporting |
| Outcome interviewer | Reads VR-PGS to parents and collects ATEC; no intervention contact |
| Intervention facilitator(s) + BUDS staff | Run game sessions, support without answering, VR safety |
| Second informant (≥30% of children) | Independent VR-PGS rating for inter-rater ICC |
| Second trainer (~1 session in 4) | Independent Part B rating on the user-experience record |
| Expert panel (pre-study) | CVI ratings on the games |
| Bilingual clinician | Forward–back translation of all scripts |
| Data manager | Exports, key separation, backups, pipeline |

---

## 16. Document / deliverable checklist

Already written (in repo):
- [x] Pre/post outcome protocol (VR-PGS + ATEC) · VR-UX protocol · analysis guide
- [x] Content-validity dossier + expert CVI rating form
- [x] Consent, ISAA record, data-request & expert-request letters, per-session
      experience record, VRNQ rating sheet

To produce before go-live:
- [ ] IEC application package + trial registration entry
- [ ] This master blueprint finalized with BUDS specifics (§4, §5 sample size)
- [ ] Statistical Analysis Plan / **pre-registration** (lock O1 endpoints + RCI)
- [ ] Facilitator SOP + outcome-interviewer briefing + Part B anchor training for trainers
- [ ] Expert CVI for the VR-PGS items
- [ ] Data management & retention plan (DPDP-aware)
- [ ] Adverse-event log template + VR safety/seizure screen
- [ ] Finalized Malayalam scripts (forward–back verified)

---

## 17. Open decisions to confirm

1. **Design:** cluster-randomized waitlist (recommended) vs single-arm — depends on how
   many BUDS classrooms/schools you can recruit. How many clusters are realistically available?
2. **Which BUDS site(s)/district**, and the achievable per-child dose given attendance and
   term calendar.
3. **VR reach:** the intervention is VR-only, so headset availability now bounds the whole
   study, not a sub-study. How many Quests are available at the site, and what per-child
   session throughput does that allow across the 8-week window?
4. **ATEC access:** confirm permission for research use **and for translation**.
5. **Registration body:** CTRI (or applicable) — confirm and register before enrollment.
