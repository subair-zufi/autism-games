# Pre-Registration & Statistical Analysis Plan (SAP)

*Version 0.2 · 2027-01-01 · owner: farhanpeecee · status: DRAFT — lock before enrolling the first child*

This document freezes the confirmatory decisions **before** any outcome data are seen. It
pairs with the [study blueprint](study-blueprint-buds.md), the
[outcome measure protocol](pre-post-test-protocol.md), the [VR-UX protocol](vr-ux-protocol.md),
and the [analysis guide](analysis-guide.md). Anything not named "confirmatory" here is
**exploratory** and will be labeled as such in the report.

> **Lock procedure.** Once §§1–9 are agreed, register the timestamped version (OSF / AsPredicted
> for the analysis plan; **CTRI** for the interventional trial itself) and record the registration
> ID and date in §11. After lock, changes are only via a dated, justified amendment in §12.

---

## 1. Study identification

- **Title:** VR social-skills games for autistic children — a cluster-randomized,
  waitlist-controlled trial in BUDS schools.
- **Design:** cluster-randomized (classroom-level) waitlist-controlled trial with the
  parent-reported **VR-PGS** as the primary outcome and the parent-reported **ATEC** as the
  secondary outcome, plus an embedded VR acceptability study.
- **Order of measures, fixed in advance:** the three VR-PGS skill domains are **primary** and ask
  whether the trained behaviours appear in everyday life; ATEC is **secondary** and asks whether
  wider autism-related difficulty changed. An ATEC gain without a VR-PGS gain is not reported as
  success ([protocol](pre-post-test-protocol.md)).
- **Intervention condition:** the **VR (360°) build only** — six games, two per trained
  skill. The desktop builds in the app are for demonstration and familiarization and are
  **not** an intervention condition; desktop play is excluded from all efficacy and dose
  analyses (`xr_presenting = 1` filter).
- **Population:** autistic children (± ID) aged 7–15 enrolled in BUDS schools.
- **Registrations:** CTRI (trial) + OSF (this SAP) — IDs in §11.
- **Fallback design:** if too few clusters are available, single-arm pre–post–follow-up;
  the between-arm contrast (H1b) is dropped and only the within-child tests stand, which cannot
  separate an effect from maturation or parent expectancy. **This choice is made before randomization and recorded in §11.**

---

## 2. Hypotheses (confirmatory)

Stated directionally; each maps to a test in §6.

- **H1a (within-child, primary):** In the Immediate arm, each VR-PGS skill domain (emotion
  recognition, turn-taking, joint attention) rises from T0 to T1.
- **H1b (between-arm, primary — full design only):** At T1, the Immediate arm shows a greater
  rise on each skill domain than the Waitlist arm over the same calendar window.
- **H2 (individual-level, primary):** A meaningful proportion of children show **reliable
  improvement** (RCI) on at least one primary domain.
- **H3 (secondary):** The **ATEC total** falls (improves) from T0 to T1 in the Immediate arm, and
  more than in the Waitlist arm. The VR-PGS generalisation domain rises likewise.
- **H4 (dose–response, secondary):** Greater VR dose (sessions/minutes) predicts larger
  VR-PGS gain (and, exploratorily, larger ATEC gain).
- **H5 (retention, secondary):** T1 gains are maintained at T2 (no reliable T1→T2 decline),
  on the primary domains and on the ATEC total.
- **H6 (acceptability, co-primary, descriptive):** A majority of headset users tolerate a
  full VR session (no stop-rule trigger) — reported as n-of-N, not tested.

**Null for the primary family:** no within-arm rise on a skill domain (H1a = 0) and no
difference in change between arms (H1b = 0).

---

## 3. Design, arms, blinding

- **Randomization unit:** classroom (cluster). Sequence concealed (offline RNG / sealed
  envelopes), **stratified by school and class age profile (7–10 / 11–15)**. Allocation by a
  person not involved in assessment.
- **Arms:** Immediate (T0 → 8-wk intervention → T1 → T2) vs Waitlist (T0 → 8 wk
  business-as-usual → T1 → crossover intervention). Waitlist crossover data are analyzed
  **descriptively only** (within-arm pre–post replication), never pooled into H1b.
- **Blinding:** parents cannot be blind to whether their child is in the programme. The person
  reading VR-PGS aloud is not a session facilitator and, where feasible, does not know the arm.
  Earlier forms are never shown to the respondent.
- **Informant continuity:** the same parent/guardian reports on a child at T0, T1 and T2. A
  change is recorded as a protocol deviation and that child is flagged for the sensitivity
  analysis in §8.

---

## 4. Participants & analysis populations

- **Inclusion/exclusion:** per [blueprint §5](study-blueprint-buds.md).
- **Intention-to-treat (ITT), primary population:** every randomized child with a T0 and at
  least one post observation on the endpoint, analyzed by assigned arm regardless of dose.
- **Completer population (sensitivity):** children with a T1 form and dose ≥ the
  pre-set minimum (§5). H1 and H2 re-run here; agreement with ITT is reported.
- **Per-child dose** is a covariate/moderator (H4), **not** an inclusion gate for ITT.
- **VR-exposure population (acceptability, H6):** every child who dons the headset for ≥1
  session. Since the intervention *is* the VR build, this is the intervention population;
  a child who never tolerates the headset contributes T0 data and acceptability data but no
  dose, and is analyzed under ITT by assigned arm.

---

## 5. Sampling plan & stopping rules

- **Target N:** set once cluster count is known (blueprint §5). Planning target: detect a
  moderate within-child effect (d_z ≈ 0.5) at 80% power with three primary domains, taking the
  strictest Holm step (two-sided α = .05/3) → about **44 paired completers**; **inflated** by the
  cluster design effect `1 + (m − 1)·ICC` (assume ICC ≈ .05, m = mean cluster size) and ~20%
  attrition. **This is a feasibility-bounded target**, not a guarantee; H2 (RCI, n-of-N) is the
  honest small-N headline and does not depend on power.
- **Enrollment stop:** when the target is reached **or** the term calendar closes the window
  (whichever first). No interim efficacy analysis → no alpha spend for stopping.
- **Minimum dose for the completer set:** ≥ **2 sessions and ≥ N scored trials per trained
  VR game** (mirrors the analysis-guide stability screen), counting **VR sessions only**
  (`xr_presenting = 1`). Fixed here, before data: **≥ 6 total VR intervention sessions** =
  "adequate dose". Record the exact N-trials threshold used.
- **Safety stop (VR):** the VR-UX stop rule governs individual sessions; no study-level
  safety stop unless an unexpected serious adverse event pattern emerges (→ IEC).

---

## 6. Confirmatory endpoints & tests

VR-PGS and ATEC are rating scales, analysed on raw scores and raw change. The chance correction
in the analysis guide applies to in-app telemetry only.

| # | Endpoint | Metric | Role | Test |
|---|----------|--------|------|------|
| **P1** | VR-PGS emotion recognition | mean 0–4, higher better | **Primary** | signed-rank T0→T1; between-arm at T1 |
| **P2** | VR-PGS turn-taking | mean 0–4, higher better | **Primary** | as P1 |
| **P3** | VR-PGS joint attention | mean 0–4, higher better | **Primary** | as P1 |
| S1 | ATEC total | 0–179, **lower better** | Secondary | as P1 |
| S2 | VR-PGS generalisation and independence | mean 0–4 | Secondary | as P1 |
| S3–S6 | ATEC Speech/Language · Sociability · Sensory/Cognitive · Health/Behaviour | subscale sums, lower better | Secondary | signed-rank, Holm-corrected within the four |

VR-PGS has **no total score**, and none is computed for the analysis.

**H1a:** one Wilcoxon signed-rank per primary domain (Immediate arm), effect size = matched-pairs
rank-biserial *r* (and d_z where parametric).

**H1b:** cluster-adjusted comparison of T0→T1 change between arms, per primary domain. Primary
model: **linear mixed model** (T1 with T0 as covariate), fixed effect = arm, **random intercept =
classroom**, stratification factors as fixed covariates. Report arm effect + 95% CI. If the mixed
model will not converge, use one mean change per cluster → Mann–Whitney between arms.

**H2:** **Reliable Change Index** per primary domain, `RCI = (post − pre) / SE_diff`, with
`SE_diff = √2 · SD_pilot · √(1 − r_tt)` from the pilot test–retest. RCI > 1.96 = reliable
improvement. Headline = "**n of N** children improved reliably on at least one primary domain".
The pilot test–retest data is a **go-live prerequisite**; without it H2 cannot be computed.

**H3:** the same tests on S1 and S2.

**H4 (dose–response, secondary):** regress each primary-domain change (and, exploratorily, ATEC
change) on VR dose (`n_sessions`, `total_minutes`, `median_gap_days`, `xr_presenting = 1` only)
with a classroom random intercept; report slope + CI.

**H5 (retention, secondary):** Wilcoxon T1→T2 per primary domain and on the ATEC total;
"maintained" = no reliable decline.

**H6 (acceptability, co-primary, descriptive):** per [VR-UX §Analysis](vr-ux-protocol.md) —
per construct, per child, per game; **no composite UX score**. Safety headline = n-of-N tolerated
a full session.

---

## 7. Multiplicity, inference criteria, effect sizes

- **Primary family = P1–P3.** Holm–Bonferroni across the three domains, applied separately to
  H1a and to H1b (they answer different questions). α = .05 two-sided.
- **Secondary:** S1 is the designated secondary endpoint; S3–S6 are Holm-corrected within the
  four. Reported with CIs and effect sizes, labelled secondary. **No secondary result is ever
  promoted to a primary claim.**
- **H4, H5 and H6:** reported with CIs and effect sizes, labelled secondary or descriptive.
- **Estimation over dichotomies:** every test reports an effect size with 95% CI. Given small
  heterogeneous N, **effect sizes and CIs are the primary evidence; p-values are secondary**.

---

## 8. Missing data, outliers, transformations

- **"No opportunity" and unanswered VR-PGS items** are left out of the domain mean. A domain
  needs at least **half its items scored** (3 of 6, 4 of 7, 2 of 3); below that it is missing.
- **ATEC items:** with ≤10% of a subscale's items missing, prorate the subscale (mean of answered
  items × item count) and record it; above 10%, that subscale and the total are missing.
- **Informant change:** retained in the analysis and re-run with those children excluded;
  report both.
- **A child may have one measure and not the other.** Each test uses the complete pairs it has;
  report n per test.
- **Primary handling:** ITT with observed data; **no imputation** for paired tests. Sensitivity:
  (a) completer analysis, (b) for H1b, a mixed model under MAR using all available T0/T1.
- **Telemetry missingness (analysis-guide §3):** a blank skill column means the child never
  played that skill in VR; it is not zero.
- **Attrition analysis:** compare completers and dropouts on age, ISAA severity, IQ, gender and
  arm; report differential attrition by arm.
- **Outliers:** no removal of participant data on outcome grounds. Unstable telemetry estimates
  are screened out of dose/learning analyses per analysis-guide §3.
- **Latency:** use `latency_from_prompt_end_ms` where present, never raw `latency_ms`, for any
  RT/process claim.
- **Transformations:** primary tests are rank-based. For mixed models, inspect residuals;
  log-transform latency if skewed (pre-declared).

---

## 9. Reliability & data-integrity checks (before unblinding)

- **Content validity (VR-PGS):** expert CVI on each item before the study; items revised or
  dropped **before** the lock, not after.
- **Inter-rater agreement:** a second informant rates ≥30% of children on VR-PGS at the same
  timepoint; target **ICC(2,1) ≥ .70** per domain. Below target, report it and treat that domain's
  result as provisional.
- **Internal consistency:** Cronbach's α per VR-PGS domain and ATEC subscale on T0 item data,
  computed **before unblinding**. A scale that does not hold together is reported as such.
- **Translation integrity:** both forms are forward–back translated, pre-tested and **frozen**
  before T0.
- VR-UX codes target **κ ≥ .75** between raters.
- **Chance recoverability:** `chance` is verified on in-app trials.
- **Telemetry prerequisites (M1–M5):** head-yaw 5–10 Hz, TTS-`onend` latency, mis-tap/hint
  fields, and the `xrPresenting` flag verified as logged **before** go-live. `xrPresenting` is
  now an **inclusion filter** (research data = VR only), not a contrast variable, so a failure
  to log it invalidates the dose denominator rather than costing one analysis.

---

## 10. Software & reproducibility

- Analysis in **R** (or SPSS as declared): mixed models `lme4`/`glmmTMB`, rank tests `stats`,
  effect sizes `effectsize`/`rcompanion`, RCI computed from pilot SD/reliability.
- Pipeline built and validated on `sample-data/dummy_research_data.xlsx` (real export shape,
  fake values) **before** real data. Analysis scripts version-controlled; a locked script
  tagged at pre-registration produces every confirmatory number.
- Reporting follows **CONSORT** (extension for cluster + pilot/feasibility as applicable);
  a participant flow diagram (enrolled → randomized → analyzed) is produced.

---

## 11. Registration record (fill at lock)

- Design chosen at lock (full cluster-RCT / single-arm fallback): ______
- Final target N and cluster count: ______
- VR-PGS content-validity indices (item and scale level): ______
- Malayalam translation provenance for both forms: ______
- ATEC permission for research use and translation: ______
- Pilot test–retest SD & reliability **per primary domain** (feeds RCI): ______
- Pilot test–retest SD & reliability on the ATEC total: ______
- CTRI registration ID / date: ______
- OSF (SAP) registration ID / date: ______
- Locked-script git tag: ______

---

## 12. Amendment log

| Date | Section | Change | Justification | Made before/after unblinding |
|------|---------|--------|---------------|------------------------------|
| 2027-01-01 | 1–11 | Outcomes changed to VR-PGS (primary) and ATEC (secondary); battery, ASSP and control tasks removed; sample-size target revised | The measures actually being given | Before lock; no data collected |
