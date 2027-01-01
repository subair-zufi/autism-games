# Pre/Post Outcome Measures — VR-PGS + ATEC

*Version 0.3 · 2027-01-01 · ages 7–15 · Malayalam administration · three trained skills
(emotion recognition, turn-taking, joint attention) · intervention delivered in **VR only***

Both measures are **parent/guardian reports on paper**, given before and after the intervention.

| Measure | Question it answers | Role |
|---|---|---|
| **VR-PGS** (VR Programme Generalisation Schedule), §1 | Do the trained skills show up in everyday behaviour? | **Primary outcome** |
| **ATEC** (Autism Treatment Evaluation Checklist), §2 | Has the child's wider autism-related difficulty changed? | Secondary outcome |

There is no child-administered test and no control task. What that means for the claims the
study can make is set out in §4, and it belongs in the write-up.

---

## 1. VR-PGS — primary outcome

A study-made schedule: **22 items**, each rating how often a behaviour happened in the **last two
weeks**, read aloud to the parent by the researcher using the fixed introduction on the form.

| Response | Anchor read to the parent | Score |
|---|---|---|
| Never | Not once in the last two weeks | 0 |
| Rarely | Once or twice in two weeks | 1 |
| Sometimes | About once or twice a week | 2 |
| Often | Most days | 3 |
| Almost always | Every day, or almost every day | 4 |
| No opportunity | There was no chance for this to happen | not scored |

### Domains and scoring

| Domain | Items | Score | Role |
|---|---|---|---|
| Emotion recognition | E1–E6 | mean of scored items, 0–4 | **Primary** |
| Turn-taking | T1–T6 | mean of scored items, 0–4 | **Primary** |
| Joint attention (responding J1, J2, J7; initiating J3–J6) | J1–J7 | mean of scored items, 0–4 | **Primary** |
| Generalisation and independence | G1–G3 | mean of scored items, 0–4 | Secondary |

**Higher is better. There is no total score**: the domains can move independently, and one figure
would hide that. Record the number of scored items beside each mean, so a mean resting on few
items is visible. The minimum number of scored items for a usable domain is fixed in
[SAP §8](preregistration-and-sap.md).

### Items

| ID | Behaviour |
|---|---|
| E1 | Says or shows that someone at home is happy or sad |
| E2 | Picks out who is upset when several people are together |
| E3 | Notices you are getting irritated before you say anything |
| E4 | Changes what they are doing when someone's face changes during a conversation |
| E5 | Explains why someone feels the way they do |
| E6 | Notices when someone is pleased about something |
| T1 | Waits without grabbing while others take their turn |
| T2 | Takes their turn at the right moment without being told |
| T3 | Carries on without getting upset when the order of turns changes |
| T4 | Passes things on to the next person |
| T5 | Starts a game or an exchange themselves |
| T6 | Keeps a back-and-forth going for several turns |
| J1 | Looks where you point, without being told what to look at |
| J2 | Looks where you are looking, with no pointing and no words |
| J3 | Brings you to see something, or shows you something, unprompted |
| J4 | Shows you ordinary, everyday things |
| J5 | Looks back at your face after showing you something |
| J6 | Points at something just to share it, with no wish to be given it |
| J7 | Hands the thing to the person asking for it, not to whoever is nearest |
| G1 | Shows things to, or takes turns with, people outside the immediate family |
| G2 | Shows things, or waits for a turn, in places away from home |
| G3 | Does these without anyone reminding them first |

The paper form, with the example read to the parent for each item, is the authoritative wording.

## 2. ATEC — secondary outcome

Rimland and Edelson, Autism Research Institute. **77 items** in four subscales, completed by the
parent/guardian.

| Subscale | Items | Point values | Range |
|---|---|---|---|
| I. Speech / Language / Communication | 14 | Not true 2 · Somewhat 1 · Very true 0 | 0–28 |
| II. Sociability | 20 | Not descriptive 0 · Somewhat 1 · Very 2 | 0–40 |
| III. Sensory / Cognitive Awareness | 18 | Not descriptive 2 · Somewhat 1 · Very 0 | 0–36 |
| IV. Health / Physical / Behaviour | 25 | Not a problem 0 · Minor 1 · Moderate 2 · Serious 3 | 0–75 |
| **Total** | 77 | sum of the four | 0–179 |

**Lower is better**, so an improvement is a **negative** change. The total is the designated
secondary endpoint; the four subscales are a corrected family beneath it.

Before printing: check these point values against the Autism Research Institute's scoring key,
and check the Section IV legend on the study's copy, which lists the options as `N, MO, MI, S`.
The usual order is Not a problem, Minor, Moderate, Serious.

## 3. Administration

| Timepoint | When | VR-PGS | ATEC |
|---|---|---|---|
| **T0** baseline | before the first session | yes | yes |
| Midpoint (optional) | after session 12 | yes | no |
| **T1** post | 3–7 days after the last session | yes | yes |
| **T2** follow-up | 4–8 weeks after T1 | yes | yes |

1. **Same respondent at every timepoint.** The VR-PGS form records it; a change is a protocol
   deviation and the child is flagged for the sensitivity analysis.
2. **Earlier forms are never shown again** to the respondent.
3. **The observation window** for VR-PGS is the last two weeks, written on the form as dates.
   At T1 it must fall after the sessions have had their effect: date the window, do not assume it.
4. **The person reading VR-PGS aloud** is not a session facilitator and, where feasible, does not
   know the child's arm. The introduction is read word for word.
5. **A second informant**, for at least 30% of children, completes VR-PGS independently at the
   same timepoint (inter-rater ICC).
6. **Malayalam.** Forward and back translate both forms, reconcile, pre-test with 3–5 parents,
   then freeze. Confirm permission to use and translate ATEC.

## 4. What these measures can and cannot show

- **Parents know whether their child is in the VR programme.** Both measures rest on their
  report, so a rating can rise because improvement is expected.
- **The waitlist arm** separates the intervention from maturation, school teaching and the effect
  of rating the same child twice. It **does not remove expectancy**, because waitlist parents
  know their child has not started yet.
- **No measure is blinded or taken from the child directly**, and there is no control task to
  show that gains are specific to the trained skills.
- **In-app telemetry is the only objective record**, and it measures performance in the games,
  which is confounded with learning the games. It cannot stand in for an outcome.

So the claim a positive result supports is that *parents reported* more of these behaviours after
the programme than parents of waiting children did.

## 5. Pilot checklist

1. **Content validity** of VR-PGS: expert CVI panel rating each item's relevance and clarity.
2. **Translation** of both forms reconciled, pre-tested and frozen.
3. **Test–retest:** 8–12 children rated twice, 2 weeks apart with no intervention, for the SD and
   reliability the Reliable Change Index needs.
4. **Internal consistency:** Cronbach's α per VR-PGS domain and per ATEC subscale.
5. **Floor and ceiling:** inspect T0 distributions, and count "no opportunity" per item. An item
   most families mark that way is revised before the study, not after.
6. **Inter-rater:** ICC(2,1) per VR-PGS domain, target ≥ .70.

## 6. Recording the scores

Enter scores on the admin dashboard through the assessment CSV import, one row per child ×
timepoint × instrument (`pre` = T0, `post` = T1, `followup` = T2):

| `instrument` | `max_score` |
|---|---|
| `VRPGS_EMOTION` · `VRPGS_TURNTAKING` · `VRPGS_JOINTATTENTION` · `VRPGS_GENERALISATION` | 4 |
| `ATEC_TOTAL` | 179 |
| `ATEC_SPEECH` · `ATEC_SOCIABILITY` · `ATEC_SENSORY` · `ATEC_HEALTH` | 28 · 40 · 36 · 75 |

The blank template currently pre-lists `VRPGS_TOTAL`, which this protocol does not use: replace
that row with the four domain names. The import accepts any name. A second informant is a
separate row with its own `rater_id` and `is_double_coded` set. The midpoint has no timepoint
value in the import, so keep midpoint scores outside it. Item responses are not stored by the
app: enter them in a separate sheet laid out like `vrpgs` and `atec` in
`sample-data/dummy_research_data.xlsx`, which α needs.

## What changed, and why

- **Version 0.3 (2027-01-01):** VR-PGS and ATEC replace the near-transfer battery (EIT, TOP,
  JAP), the ASSP and the control tasks (number comparison, sound localisation). These are the
  measures actually being given. VR-PGS is primary.
- The intervention is the VR build only; desktop play is excluded from all efficacy and dose
  analyses.
- ISAA is recorded once at T0 as a participant characteristic, never as an outcome.
- Earlier versions, and dated documents under `docs/superpowers/`, are superseded by this one.
