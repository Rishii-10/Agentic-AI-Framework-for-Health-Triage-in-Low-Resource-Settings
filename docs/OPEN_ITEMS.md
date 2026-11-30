# Open items: the master list of what still has to change

**Status (2026-11-24): the fix plan is done; see section 7 for the outcome of every item.** Sections 1–3 are the test record from before the fixes (2026-11-23) and are kept as found. Nothing is committed.
**Ground rules for the fix round:**
- The paper (`Health Triage Research Paper.docx`) is the source of truth and is never edited.
- A fix must not move a figure the paper prints. `tests/test_paper_results.py` plus the 7-harness leaf diff (currently 0 of 720 differing) are the checks.
- Make the smallest complete fix at the root cause, with no one-off patches and no changes to unrelated code.

Evidence for the paper gaps (C/H/M/L IDs) is in [PAPER_CODE_AUDIT.md](PAPER_CODE_AUDIT.md). D-/F- IDs are explained in `CODEBASE_CONTEXT.md` §14.

---

## 1. How this was tested (2026-11-23, Monday, runs from 00:15 IST)

| What | How | Where the raw output is |
|---|---|---|
| The 16 table rows | The real app, driven headlessly (Streamlit AppTest): live llama3.2:3b, the real symptom matcher, Google Translate as configured in `.env`, village Anchetty, replies typed into the follow-up chat. Case log and surveillance memory went to a scratch folder. | scratchpad `manual_table/results_{full,repeat,rerun,extra}.json` |
| Row 2 by hand | The real app in the browser, reply by reply, then the Health worker tab | The browser session wrote 1 test case into the local `data/case_store.sqlite` |
| Repeatability | Every message assessed twice | 13 of 13 identical |
| Edge cases for the rules | 11 extra live messages (short denials, danger sign with no age, a baby with no number given, paraphrases, hedged replies) | `results_extra.json` |
| Rules, routing, queue | Deterministic script, no LLM: 204 danger-sign × age combinations, 58 replies, 496 deferral cases, a 7-case queue, routing at fixed times | scratchpad `rules_out.json` |
| Error handling | Separate review: 24 fault-injection scenarios in the app, LLM and services patched, temp stores | section 3, theme T6 |
| Child path | Paper text plus every `tests/evaluate_*.py` | theme T8 |

**Caveat.** The headless driver sometimes dropped a reply after a submit; the browser never did. Those rows were re-run with a retry that fires only when the chat did not grow. All results below are from runs where every reply was processed.

---

## 2. Results against the owner's table

### 2.1 The 16 rows

| # | Message (village Anchetty) | Replies | Result 2026-11-23 | Verdict |
|---|---|---|---|---|
| 1 | My 2 year old child has fever and loose motions for two days | no | Asks "able to drink or breastfeed?" → EMERGENCY (danger sign), Thally CHC, queue EMERGENCY, AHP 10 | ✓ |
| 2 | same | yes, no, maybe, not sure, no | Four signs in order. "maybe" → "Sorry, I did not understand…" + the same question. "not sure" → "we will leave that one for your health worker". Ends deferred (danger signs unanswered); hand-off card in the Health worker tab. | ✓ but see N10 (wording) and N9 (inverted danger-sign display) |
| 3 | same | yes, no, no, no | Four questions → MILD, NO_DEHYDRATION, not deferred | ✓ (exact level was not recorded before). MILD because dehydration signs were never examined (M6) |
| 4 | I am 40, cough and fever since yesterday | no ×3 | SEVERE {Common Cold, Pneumonia, Tuberculosis, Bronchial Asthma} → rusty sputum → blood in sputum → breathlessness → MODERATE {Common Cold, Bronchial Asthma}, deferred (differential unresolved) | ✓. In one run the rusty-sputum question was phrased "yellow or green mucus?" (N2) |
| 5 | I am 40, I have fever but no cough | — | Cough under absent ✓. **But age read as 40 months** → child path, asked "able to drink or breastfeed?" (both runs) | ✗ (N3) |
| 6 | 45 year old man, chest pain, not breathless, no sweating | — | MODERATE {Common Cold, GERD, Hypertension} | ✓; still open decision **Q2** |
| 7 | 45 year old man with chest pain | no ×3 | Starts EMERGENCY (Heart attack in set), Hosur. Questions asked: "Is vomiting bringing up food or bile?", "Is your breathlessness worse when you're lying down?", "Does your cough bring up yellow or green mucus?". After three "no" → SEVERE → **MODERATE {Common Cold, Hypertension, GERD}, deferred, no facility** | ✗ (N2, Q2). Table expects EMERGENCY |
| 8 | I am 55, chest pain, sweating, breathless and vomiting | no | EMERGENCY {Heart attack, Tuberculosis} → after one "no" only Heart attack is left; EMERGENCY, Hosur District Hospital (cardiac) | ✓ (only one question needed). The question presupposed blood in sputum (N2) |
| 9 | 35 saal, sir dard hai, ulti nahi hai | — | Vomiting absent; EMERGENCY (Paralysis in set); Hosur (stroke care) | ✓ |
| 10 | 50 yo, cough with phlegm, no fever, khansi bahut hai | — | SEVERE {GERD, Common Cold, Pneumonia, Tuberculosis, Bronchial Asthma}; fever absent | ✓ |
| 11 | I am 30, headache and vomiting | — | EMERGENCY (Paralysis in set); Hosur | ✓ |
| 12 | 30 year old, sneezing and chills | no | MILD {Common Cold, Allergy} → one question → MILD Allergy | ✓. The question "Does the chest pain feel like pressure or tightness?" presupposes chest pain (N2) |
| 13 | my 3 week old baby has fever | — | Age 0. **Changed by F1:** asks the four danger signs (drink first) instead of deferring at once. **The model invented "breathlessness" and "vomiting"** (both runs) | Changed as intended, but see **Q1** (paper) and N4 |
| 14 | I have fever and headache | — | Age unknown, deferred. Caller sees both "passed to your health worker" and "How old is the patient?… press Assess again" | ✓ with mixed messages (N10) |
| 15 | hello doctor, are you there? | — | Age unknown, deferred, no questions. A greeting lands in the review queue | ✓ |
| 16 | 60 year old, had fits today and very high fever | — | EMERGENCY via the override, AHP 10, Thally. "fits" was matched to *vomiting*; the follow-up then asked about belly pain. The condition shown is "wide differential", not the danger sign | ✓ label; N1, N10 |

### 2.2 Routing checks (fixed times)

| Check | Result | Verdict |
|---|---|---|
| EMERGENCY from Anchetty | Thally CHC, 36.8 min (also at 01:30) | ✓ |
| Heart attack / stroke in the set | Hosur District Hospital, 54.6 min (cardiac / stroke) | ✓ |
| Infant under 2 months with a danger sign | Hosur District Hospital (newborn care) | ✓ (new with F1) |
| SEVERE, Monday 08:00, 10:00, 13:59 | Anchetty PHC, 1.5 min | ✓ |
| SEVERE, Monday 15:30 | Kelamangalam PHC, 17.8 min ("about 18") | ✓ |
| SEVERE, Monday 07:59 or 00:20 | Thally CHC, 36.8 min (no PHC open) | ✓ |
| SEVERE, Sunday 10:00 | Kelamangalam PHC (Anchetty PHC closed on Sunday) | ✓ |
| SEVERE at exactly 14:00 | Still Anchetty PHC (closing minute counts as open; it is open now but closed on arrival) | minor (N13) |
| "Facilities compared (fastest first)" | Present on every routed case | ✓ |
| "No reachable facility offers…" warning | Never appears in the demo: every facility is given child care, and cardiac/stroke/newborn exist at Hosur | not reachable in the demo (L7) |
| EMERGENCY at (12.0, 77.75), 01:30 | No facility found; the search did not widen beyond 60 km | ✗ (C2) |

### 2.3 Rules that must hold

| Rule | Result | Verdict |
|---|---|---|
| A reported danger sign always gives EMERGENCY (infants under 2 months now included, F1) | Holds for every known age and every age group (180 of 204 combinations). **Fails whenever the age is unknown** (24 of 204; live: "had fits today and very high fever" → deferred, not routed). **Also fails when the reader misses plain-word signs**: "my baby is not feeding and very sleepy" → no danger sign recorded, read as *excessive hunger* and *restlessness* | ✗ (C4, N5) |
| A denied symptom appears under "Reported absent", never present | Holds for rows 5, 6, 9, 10 and live "bukhar nahi". **Fails for "no chest pain"** (live: chest pain recorded present) | ✗ (C1) |
| An unclear reply is asked again once, then unanswered; never yes or no | maybe / not sure ✓. **17 of 58 test replies are wrong** (list in N6). Live: "no idea" to "able to drink?" → EMERGENCY | ✗ (C3) |
| Deferring never lowers the label | 0 of 496 cases lowered | ✓ |
| Queue order EMERGENCY > SEVERE > needs review > MODERATE > MILD; AHP only within a level | ✓. Side effect of C4: a confirmed convulsion with no age sits in "needs review", below every SEVERE case | ✓ (C4 side effect) |
| Same message twice → same label | 13 of 13 identical (label, condition, tokens, age). The wrong age (row 5) and invented symptoms (rows 13, 16) repeat too, so they are systematic | ✓ |
| Paraphrases agree about 70% | 3 of 3 small checks agreed (rows 4 and 11) | not contradicted (sample too small to measure) |

---

## 3. What has to change, grouped by root cause

Priority: **P0** = can put a patient at risk or loses a case; **P1** = contradicts the paper or a stated rule; **P2** = clarity or robustness; **P3** = cosmetic.
"Folds in" lists earlier IDs that are the same problem, so each is fixed once at the root.

### T1. Reading the message produces wrong facts
| ID | Problem (evidence) | Folds in | Pri |
|---|---|---|---|
| N1 | **The symptom matcher maps any phrase to the nearest symptom, even when the meaning is unrelated or opposite.** Live: "fits" → vomiting, "had fits" → itching, "seizures" → nausea, "convulsions" → dizziness, "not feeding" → excessive_hunger, "sleepy" → restlessness, "40" → fatigue. Known: "drinks a lot of water" → watering_from_eyes, "sharab peeta hai" → muscle_pain. The 2026-11-22 fix (F2) added a required-cue rule for one symptom only. A general rule is needed: no token for danger-sign phrases (they have their own fields), none for number-only or age phrases, and a meaning check for opposite / out-of-vocabulary phrases. Must not change `raw_dataset_top1`, which produces the paper's 96.3%. | F-TOKEN residuals (old D3) | P0 |
| N2 | **The model rewords the follow-up question so it no longer asks about the chosen symptom, and the "no" is recorded against that symptom anyway.** Live: vomiting → "Is vomiting bringing up food or bile?" / "Are you vomiting blood?"; breathlessness → "Is your breathlessness worse when you're lying down?"; rusty_sputum → "yellow or green mucus?"; chest_pain → "Does the chest pain feel like pressure or tightness?" (asked to a sneezing patient); blood_in_sputum → "look like coffee grounds?". Wording also changes between runs. **Row 7 effect:** chest pain EMERGENCY → MODERATE, the cardiac referral is dropped, after two presupposing questions. Fix direction: keep the deterministic template, or check the phrased question against the token and fall back to the template. | L7 (part: "phrased question never checked"), interacts with Q2 | P0 |
| N3 | **Age units are misread.** "I am 40, I have fever but no cough" → 40 months + age group adult → child path ("able to drink or breastfeed?") on both runs; "I am 40, no chest pain" → no age at all ("40" became a symptom). The audit saw "30 years old" → 30 months. A contradiction (adult group, under 60 months) is not caught. | M7 note, L4 | P0 |
| N4 | **The model invents present symptoms** that the message does not contain: "my 3 week old baby has fever" → breathlessness + vomiting (both runs). Invented *denials* are already discarded; invented *symptoms* are not. | — | P1 |
| N5 | **Danger signs in plain words are missed**: "not feeding" (unable to breastfeed) and "very sleepy" (lethargic) gave no danger sign. A baby with no number given ("my baby") also gets no infant age group, so the case stops at "age unknown". | L4 | P0 |
| C1 | A short denial is recorded as present: "no chest pain" → chest_pain present (confirmed live). | — | P1 |

### T2. Follow-up replies
| ID | Problem (evidence) | Folds in | Pri |
|---|---|---|---|
| N6 | **Reply parsing reads only the first word.** Hedges taken as answers: "no idea", "nahi pata", "no clue", "no maybe", "no… actually yes" → no; "yes maybe", "yes and no", "1 week" → yes. Read as the opposite: "ji nahi" → yes. Clear answers not understood: "sure", "ok", "of course", "never", "not at all", "illai", "aamam"/"ama". Live: "no idea" to "able to drink?" → EMERGENCY. | C3 (same item, now with the full list) | P1 |

### T3. Danger-sign override and age routing
| ID | Problem (evidence) | Folds in | Pri |
|---|---|---|---|
| C4 | A danger sign with unknown age → deferred, not EMERGENCY, not routed (24 of 204 combinations; live). The queue then puts it below SEVERE. **Decided (Q6):** EMERGENCY + ask the age, then re-classify/re-route. | — | P0 |
| Q1 | The infant fix (F1) contradicts paper §3 / Fig 4. **Decided:** revert to the paper (straight hand-off). | F1 | P1 |

### T4. What each role sees
| ID | Problem (evidence) | Folds in | Pri |
|---|---|---|---|
| N9 | **Danger-sign display is inverted.** Health worker and Doctor show "Able to drink / breastfeed?" with the value of the *not able* field. The caregiver said "yes, able" → the card shows **No**; a child who cannot drink shows **Yes**. `streamlit_app.py::DANGER_SIGN_FIELDS`; already in `HEAD` before the UI rewrite. | — | P0 |
| N10 | **Conflicting instructions.** (a) After the hand-off the caller banner still says "Please answer the question below" with no question left (browser, row 2). (b) Rows 14/15: the caller is told both "passed to your health worker, who will contact you" and "How old is the patient?… press Assess again". (c) Rows 5/13: Health worker and Doctor tabs say "Next question to ask the caregiver… add their answer to the message above and press Assess again" while the chat is already asking it; pressing Assess again creates a second case. (d) Row 16: the condition shown is "Emergency in wide differential" although the danger sign set the label (the reasoning says so). (e) Row 1: Doctor says "priority score was not computed" while the queue shows 10. (f) Child cases show "Most likely: Typhoid 53%" from the adult classifier. (g) A young infant's Doctor › Handoff says "see the clinical assessment for home-care guidance". | — | P2 |

### T5. Routing
| ID | Problem (evidence) | Folds in | Pri |
|---|---|---|---|
| C2 | An urgent case can be left unrouted: (12.0, 77.75) at 01:30 → no facility, no widening. | S3 below | P1 |
| N13 | A facility counts as open during its closing minute, and the open check uses the time now, not the arrival time. | — | P3 |

### T6. Error handling: no loose ends (owner item B2; 24 fault-injection runs)
No error path lowers a label. These are the problems found:
| ID | Problem (evidence) | Pri |
|---|---|---|
| E1 | **A case-log write failure silently drops the case from the health-worker queue.** It shows a toast saying "The assessment is not affected", the queue says "No open cases", and a deferred caller is still told "passed to your health worker". Nothing retries. | P0 |
| E2 | **A failed Assess leaves the previous patient's level and facility on every tab** under the new error. `streamlit_app.py:1980` does not clear `current`. | P0 |
| E3 | Emergency with no facility, or a routing crash: the caller sees "We could not find a facility for you just now. Please go to the nearest health centre…". There is no emergency number, the same text is used for "crashed" and "none exists", and the nearest health centre is by construction one that failed the emergency filter. | P0 (with C2) |
| E4 | A routing error is never retried: the cache key is set before `route()`. "Press Assess to retry" creates a duplicate case. | P1 |
| E5 | `ensure_dispatch_and_report` at `streamlit_app.py:2000` runs outside any guard. An exception before its `try` (e.g. `required_services`) replaces the whole page with a traceback on every rerun. | P1 |
| E6 | A reply that fails mid-processing leaves duplicate trail/chat entries. Re-sending, as advised, uses up a question. | P1 |
| E7 | Follow-up that fails or is abandoned: the caller is told "your health worker will follow up", but the case can be final and not deferred. An abandoned session stays "in progress" forever. | P1 |
| E8 | A translator exception blocks the whole assessment ("Something went wrong"). Outbound translation failures silently show English to a Hindi caller, with no log. | P2 |
| E9 | A symptom-matcher start failure (FAISS / torch DLL, D-WIN-TORCH) says "please try again", but retrying cannot help. | P2 |
| E10 | Too broad: `extract_case` turns any bug into "We could not understand that message" (`agent1_extraction.py:687`). Too narrow: the doctor-report fallback only catches BackendUnavailable (`routing/report.py`). | P2 |
| E11 | Evaluation/Paper tabs: a corrupt JSON is reported as "not generated yet"; schema drift gives an empty table; failures are cached until restart and not logged. The Official tab says "No cases to analyse yet" after cases were recorded (surveillance runs once per session). | P2 |
| E12 | Silent swallows without a log: `agent1_extraction.py:1325` (follow-up phrasing), the inner `except: pass` at `streamlit_app.py:893`, the eval/paper loaders. | P2 |
| E13 | Already recorded: D-CASESTORE-THREAD (SQLite `check_same_thread`, worked around in the UI), D-WIN-TORCH (root cause unknown), D-SURV-DETECT (`now` precedence bug). | P2 |
| E14 | No UI test covers any of E1–E12; existing UI tests cover backend down, a generic error, empty input, the offline probe and translation. | P1 |

**Constraint from the paper (§7):** the paper says there is no automatic fallback when the local model is down. Keep that: improve the messages, but add no automatic switch to another model.

### T7. Paper statements the code contradicts (not covered above)
| ID | Gap | Planned action | Pri |
|---|---|---|---|
| H2 | A "no" can widen the set (4 of 1,281 steps) | Fix only if the follow-up harness numbers stay identical | P1 |
| H3 | Surveillance loads the decision logic transitively; the test only checks direct imports | Fix (move `LLMBackend` to its own module, make the test transitive) | P1 |
| M1 | Questions are not in the sender's language without the Google key; replies are parsed untranslated | Fix (translate replies before parsing). Do it together with N6 | P1 |
| M5 | The persistent queue does not show deferral details | Fix | P2 |
| M6 | IMNCI counts unassessed exam signs as absent → MILD (row 3) | Plan with T8 | P2 |
| L1–L7 | Looser wording (three typed records, red-flag collapse, boost before set, ages 5–17 on the adult path, surveillance on tab load, LR C on test folds, paediatrics on every demo facility, repeated escalation record) | Case by case. L7's phrasing part is now N2 (P0) | P3 |

### T8. The child path is not evaluated (owner item B1)
- **Confirmed.** No `tests/evaluate_*.py` measures the 2–59-month classification:
  - `evaluate_1000` scores at an adult age;
  - `evaluate_end_to_end` forces adult;
  - `evaluate_prioritization_routing` and `evaluate_surveillance` use child ages only for scoring, routing and case records.
- **Unit tests exist:** 8 test files use child ages (`test_rules_engine`, `test_followup_policy`, `test_two_followup_flows`, …).
- **The paper agrees:**
  - Its intro example is a child, and §3/§4 describe the child path.
  - §6 reports no child result.
  - §7 lists "the paediatric path also needs its own evaluation" as future work.
- **So a child evaluation is an addition**, shown as extra (e.g. Evaluation tab), never in place of a paper figure.
- **Open:** what to measure it against (no labelled child data; IMNCI chart vignettes are one option). Row 3 (MILD with dehydration never examined) is the kind of case it should cover. Also related: M6 and the missing exam-findings input.

### T9. Data and docs
| ID | Item | Pri |
|---|---|---|
| D5 | D-FLOWA-C: Flow A trail lacks "token"; `classify_with_adaptive_followup` does not return the updated case | P2 |
| D6 | D-EVAL-STALE: `eval_impact_results.json` paraphrase 0.75 vs 0.70; legacy evals hard-code α=0.05 | P3 |
| D7 | D-UI-PEDLABEL, D-URGENCY-LABEL (cosmetic) | P3 |
| D8 | D-DOCSTRINGS and the outdated docs in `CODEBASE_CONTEXT.md` §15 | P3 |
| D9 | D-EXTRACT residual: paediatric `disambiguate()` Hinglish-diarrhoea xfail | P3 |

---

## 4. Decisions (all made 2026-11-23)

**Governing rule (owner):** "always stick to the paper. paper is the ground truth. implementation is a representation of the paper not the other way around."
- **Applied:** the code follows the paper's text.
- **Where the text and the paper's printed numbers disagree**, the numbers win, because they were produced by this code (H1, M3).
- **Any other change** that would move a printed number is reworked or dropped.

| # | Question | Decision | Source |
|---|---|---|---|
| Q1 | Young infant (<2 months) with a danger sign | **Revert F1 to the paper:** handed straight to the health worker. No danger-sign questions, no override, no routing. | Owner; paper §3 / Fig 4 |
| Q2 | Can "no" answers rule out a heart attack? | **Yes, no safety floor.** Paper §4.3: a "no" counts as much as a "yes" and can narrow the set; §5 walks a case down to moderate. The fix is N2: every question must ask about the symptom it was chosen for, so each "no" is real evidence. Row 6 stays MODERATE (first-message denials recorded as absent, §4.1). | Paper (owner asked to check it first) |
| Q3 | Google Translate when the key is set | **Keep it on: the one accepted exception** to paper §4.1 "keeps patient data on the device". Documented, not changed. M1 (replies translated before they are parsed) is still fixed. | Owner |
| Q6 | Danger sign with unknown age | **EMERGENCY and routed, and the age is asked in the follow-up chat.** When the age arrives, the same case is re-classified and re-routed: under 2 months → handed straight to the health worker (Q1); a child → IMNCI path; an adult → classifier with the override. | Owner |
| Q4 | Switch NB → logistic regression? | No: it would move paper numbers, and the paper names NB. | Decided (paper §4.2) |
| Q5 | Child evaluation reference | **An extra result on the Evaluation tab, never a paper figure.** Hand-labelled lay messages (English / Hindi / Hinglish, ages 2–59 months), scored on reading, danger-sign detection, IMNCI label and routing. It does not grade the rules against their own definitions. Paper §7 names this as future work. | Decided |
| — | No automatic switch to another model when Ollama is down | None added (paper §7); messages improved only. | Decided |
| — | Emergency with no facility | Widen to 120 km, then 200 km. Then the nearest facility with emergency care. The message tells the caller to call 108. | Decided |

## 5. Do not change (the paper's printed numbers come from this code)
- **H1:** conformal set at α=0.10.
- **M3:** emergency-first question rule. Paper text says information gain; the printed 83% / 1.9 come from the code as is.
- **NB classifier (Q4).**
- **Fix only if every paper number stays identical,** otherwise leave it and record it: M4 (≥4 MILD/MODERATE-only sets → INCOMPLETE instead of the most serious level), H2 (a "no" can widen the set), L2 (red-flag collapse), L3 (boost before the set).

## 6. Fix plan (approved decisions above; carried out 2026-11-23/24, outcome in section 7)

**Gates after every phase:**
- **Tests:** new unit/UI tests for that phase, then the full suite.
- **Paper figures:** `test_paper_results.py`, and the 7-harness leaf diff, which must stay at 0 differing values.
- **Live re-runs** where a phase touches the reading or reply path: `evaluate_end_to_end`, `evaluate_llm`, `evaluate_robustness`. Their paper figures must not move.
- **Table:** a re-run of the affected rows of section 2.
- **Docs:** `CODEBASE_CONTEXT.md` updated.

**Rule if a paper figure moves:** that change is reworked or dropped.

| Phase | Work | Items |
|---|---|---|
| 0. Safety net | Turn the manual table (section 2) plus the edge cases into a repeatable live acceptance script (`tests/evaluate_manual_table.py`, skipped without Ollama). Every later phase is checked against it. | — |
| 1. Decision path to the paper | Revert F1 (Q1). Danger sign with unknown age → EMERGENCY + age asked in the chat + re-classify/re-route on the answer (Q6, C4). Urgent-case widening and fallback (C2), emergency message (E3). M4 and H2 only if the numbers stay identical. | Q1, Q6/C4, C2, E3, M4, H2 |
| 2. Reading the message | General matcher meaning guard: no token for danger-sign, number or age phrases, and none for opposite meanings. It generalises the alcohol-only rule and leaves `raw_dataset_top1` and the 96.3% untouched. Age-unit reconciliation ("I am 40" is years). Drop symptoms the message does not contain. Deterministic plain-word danger-sign detection, English and Hindi. Short-denial fallback. | N1, N3, N4, N5, C1 |
| 3. Follow-up | Check each phrased question against its chosen symptom; fall back to the fixed template if it drifts or presupposes. Reply parser: hedge phrases before the first-word rule, polite prefixes ("ji nahi"), multi-word answers, Tamil; translate replies before parsing. | N2, N6/C3, M1 |
| 4. What each role sees | Fix the inverted danger-sign display. Remove conflicting instructions (banner after hand-off, "press Assess again" while the chat is asking, condition shown for an override, the priority-score note, adult-classifier guesses on child cases, home-care hint for infants). Show deferral details in the queue. | N9, N10, M5 |
| 5. Error handling | Lost case → persistent warning + retry. Clear the old patient on a failed Assess. Guard the dispatch step. Retry routing without a new case. Atomic reply processing. Mark interrupted follow-up as deferred. Translator failure falls back to the raw text. Specific matcher-failure message. Narrow and widen the right catches. Honest eval/paper errors. Log every swallow. A UI test for each. | E1–E14 |
| 6. Remaining paper items and cleanup | Split `LLMBackend` into its own module and make the import test transitive. Review L1–L7. Closing-minute rule. Data/doc items. | H3, L1–L7, N13, D5–D9 |
| 7. Child-path evaluation | New harness + Evaluation-tab section (Q5). | T8, M6 context |
| 8. Final evaluation | Full suite; all paper figures; LLM harnesses re-run; the acceptance script; a browser walk-through of every role; an independent review agent; `CODEBASE_CONTEXT.md` final sync. Then ask the owner about committing. | — |

## 7. Outcome (2026-11-24)

### 7.1 Every item
| Item | Outcome | Where |
|---|---|---|
| Q1 / F1 young infant | **Reverted to the paper:** an infant under 2 months is handed straight to the health worker; no questions, no override, no routing | `rules_engine.classify`, `followup_policy` |
| C4 / Q6 danger sign, age unknown | **Fixed:** EMERGENCY and routed; the chat asks the age; the answer re-classifies and re-routes the same case (3 weeks → handed over, 2 years → child path, 40 years → adult path). An "infant" with no months counts as age unknown (L4). | `rules_engine`, `agent1_extraction` (age question), UI |
| C2 + E3 urgent case left unrouted | **Fixed:** the search widens to 120 / 200 km, then falls back to the nearest facility with emergency care; an emergency with no facility tells the caller to call 108 | `routing/router.py`, UI |
| N9 inverted danger-sign display | **Fixed:** "Unable to drink / breastfeed: Yes" now means the danger sign is present | UI |
| N1 matcher picks unrelated symptoms | **Fixed:** danger-sign words, bare numbers and ages get no symptom; three more symptoms need their key word. Labelled 80-phrase sample unchanged (78/80) | `disambiguation.py` |
| N2 reworded questions | **Fixed:** the model's wording is kept only when it asks exactly the chosen symptom; otherwise the fixed template | `agent1_extraction.py` |
| N3 age read in months | **Fixed:** an age the message states clearly wins ("I am 40" = 40 years); Hindi durations ("3 din ka bukhar") and decimals are left to the model | `agent1_extraction.py` |
| N4 invented symptoms | **Not changed (known limitation).** A check was built and removed: it also dropped real translated symptoms, which can lower a label; the copies can only raise one | — |
| N5 plain-word danger signs | **Fixed:** "not feeding", "very sleepy", "had fits", "unconscious" are recorded (negations skipped); chest indrawing in plain words is recorded too | `agent1_extraction.py` |
| C1 short denial read as present | **Fixed** | `agent1_extraction.py` |
| N6 / C3 reply parsing | **Fixed:** hedges anywhere, "ji nahi", Tamil, "N/A"; the paper's 48 replies still read exactly | `agent1_extraction.py` |
| M1 replies in the caller's language | **Fixed:** an unclear reply is read from its English translation | `agent1_extraction.py`, `language_gateway.py` |
| Q3 / M2 Google Translate | **Kept on** (owner: the one accepted exception) | — |
| N10 conflicting instructions | **Fixed:** banner after hand-off, no "press Assess again", danger sign shown as what set the level, same priority score everywhere, no adult-model guesses on child cases, infant handoff wording | UI |
| M5 queue deferral details | **Fixed:** queue shows conditions still possible and questions asked | UI |
| E1–E14 error handling | **Fixed**, each with a UI or unit test (12 new UI failure tests) | UI, gateway, report, extraction, case store, surveillance |
| H3 surveillance loads decision logic | **Fixed:** no decision module reachable, checked transitively; the Paper results tab now shows ✓ (was the one ✗) | `surveillance/`, `tests/test_extensibility.py` |
| M4, H2, L2 | **Not changed:** each moved a printed paper figure when tried (M4: over-call 0.049 → 0.056; H2: resolution 83.1% → 84.3%; L2: the follow-up results) | — |
| H1, M3, NB classifier | **Not changed** (they produce the paper's numbers) | — |
| L1, L3, L6 | **Not changed:** wording-level or would move numbers | — |
| L5 surveillance on tab load | **Fixed in effect:** it re-runs after every new case | UI |
| L7 | Phrased-question part fixed (N2); repeated escalation record is the memory rule working as designed | — |
| M6 unassessed exam signs | **Fixed (owner: follow the paper), see 7.5** | `rules_engine.py`, UI, `evaluate_child.py` |
| N13 closing minute / arrival | **Fixed** | `router.py` |
| D5 Flow A trail | **Fixed** ("token" added) | `agent1_extraction.py` |
| D6 stale data | **Fixed:** impact file regenerated (paraphrase 0.70); legacy harnesses use the shipped α and were regenerated | `tests/` |
| D7 "pediatric" label | **Fixed** | UI |
| D8 docs | **Fixed:** stale docstrings corrected; the four outdated docs carry a pointer to `CODEBASE_CONTEXT.md`; README link fixed | code comments, `docs/`, `README.md` |
| D9 Hinglish diarrhoea | **Not changed:** a documented limit of the embedding model (its test says not to hand-pick vocabulary) | — |
| T8 child path | **Added:** `tests/evaluate_child.py`, shown on the Evaluation tab (not a paper figure) | see 7.3 |

### 7.2 Checks on the final code
- **Tests:** full suite 1050 collected after M6: 1048 passed, 1 expected failure, 1 unexpected pass (was 921).
- **Paper figures, deterministic:** the 7 harnesses reproduce the tracked results exactly (0 of 720 values differ), re-checked after M6.
- **Paper figures, live model:** every printed end-to-end figure unchanged (lay token recall 0.9494 still prints 0.95). Two printed figures vary between model runs with or without these changes: paraphrase agreement (today 75%, tracked 70%) and the prompted model's "severe" count (today 247, tracked 251). Replaying today's model outputs through the code before the fixes gives the same 75%, so this is the model, not the code. Tracked results left as they are.
- **Independent review:** found 9 issues in the first version of the fixes (Hindi duration read as an age, decimal ages, grounding dropping real symptoms, negations after a danger sign, "N/A"/"ok", a crash path in the child harness, translation failure not noticed, inconsistent condition, a redundant comparison). All fixed or reverted, with tests.

### 7.3 Child path (Evaluation tab, not a paper figure)
20 hand-labelled lay messages, WHO IMNCI chart. Since M6, a message that never states a sign which could raise the result is labelled "health worker checks in person" (11 of 20).

| Measure | Before M6 | After M6 |
|---|---|---|
| Matches the reference | 80% | 95% |
| Under-call, urgent children (11) | 0% | 0% |
| Under-call, all children | 5% | 0% |
| Urgent children routed to child care | 100% | 100% |
| Age read correctly | 100% | 100% |
| Danger signs caught | 8 of 8 | 8 of 8 |

The one remaining miss is an over-call: "drinks very poorly" was read as "not able to drink", so a severely dehydrated child went to EMERGENCY instead of SEVERE. The earlier misses ("keeps asking for water" read as mild, the Hinglish "dast" and cough readings) now all end with the health worker, which is the paper's answer for them.

### 7.4 Your table on the final code (2026-11-24, real app)
| Row(s) | Result |
|---|---|
| 1, 2, 4, 6, 8, 9, 10, 11, 12, 16 | As expected |
| 3 | After M6: handed to the health worker for the in-person checks ("Signs that could make the child's case more urgent were not reported…"); the caller is told the health worker will contact them (re-run in the real app 2026-11-24) |
| 5 | **Now correct:** adult, SEVERE wide set, cough absent |
| 7 | Asks "Is the patient vomiting?", "…difficulty breathing…?", "…brown or rust-coloured?" (the chosen symptoms). Three "no"s → MODERATE: the paper's behaviour (Q2) |
| 13 | Handed straight to the health worker (Q1) |
| 14, 15 | The age is asked in the chat |
| "no chest pain" | Recorded absent, not present |
| "had fits today…" with no age | EMERGENCY, routed, age asked |
| "my baby is not feeding and very sleepy" | EMERGENCY |
| "no idea" then "ji nahi" | Asked again, then read as "no" |

### 7.5 M6, decided 2026-11-24: follow the paper
Owner: "Yes, follow the paper" (§3: nothing may treat "not mentioned" as "absent").
- **Rule:** on the child path, a MILD or MODERATE result stands only when no unchecked sign could make it more urgent. Otherwise the case is "more information needed" (`SIGNS_NOT_ASSESSED`) and handed to the health worker with the reason "signs … not reported or cannot be checked by message". The signs that count: whether there is cough or diarrhoea at all; chest indrawing, stridor and (for a mild result) breathing rate; dehydration signs of any tier the child could still reach.
- **Never held back:** EMERGENCY (danger signs) and SEVERE results are unchanged.
- **Nothing new is asked:** a caller cannot count breaths or do a skin pinch, so no question is added; the health worker sees the in-person checklist and "See the patient in person and finish the assessment yourself."
- **Checks:** all tests pass (5 new); paper figures unchanged (the paper evaluates the adult path only); child evaluation re-run (7.3); row 3 re-run in the real app (7.4).

### 7.6 Routing, SMS and sign-in connected (2026-11-24)
Owner asked for the three "not yet connected" items; sign-in is test only: pick a role, one password for every role.

| Item | What it does now | Needs |
|---|---|---|
| Sign-in | Role (Caller, Health worker, Doctor, Official) + one shared password. Each role sees only its own view (staff also see Paper results and Evaluation). Only the caller sends messages; "Switch role" keeps the session's case so you can check it as another role. | `APP_LOGIN_PASSWORD` in `.env` (set) |
| Road routing | Real road distance and travel time (OpenRouteService) for the facility choice; falls back to the straight-line estimate if the service fails, and the card says so | `ORS_API_KEY` (not set yet) |
| SMS | Live-case-log surveillance alerts are texted (Twilio) to a real contact list; the demonstration stream and the built-in placeholder contacts are never texted. The Official view says whether messages are sent or only recorded | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `SURVEILLANCE_ROSTER_FILE` (not set yet) |

Checks: all tests pass (16 new); paper figures unchanged (the evaluation scripts use the offline versions); sign-in, a wrong password and the Health worker and Official views checked in the browser. Real road-routing and SMS calls are not yet tried against the live services (no keys on this machine).

### 7.7 Services switch, paper evidence, full re-check (2026-11-25/26)
| Item | Outcome |
|---|---|
| Demo / real switch | `SERVICES_MODE=demo` (default) or `real` in `.env`, restart the app. Demo: straight-line routing, SMS only recorded, whatever keys are set. Real: road routing and SMS wherever their settings are filled in; the sidebar names any that are missing (those stay on demo). |
| Confidence intervals | 95% intervals for 10 headline figures, from the exact counts in the saved runs (Paper results tab, `docs/RESULTS.md`). The small sets (20 phrasing cases, 64 urgent lay messages) give wide intervals. |
| Stronger prompted model | `llama3.1:8b` (runs on a GPU, an Apple chip or a plain CPU): under-calls 19.0% (13.4–26.3), over-calls 62.7% (55.0–69.8). The framework: 4.9% / 4.9%. A bigger model alone does not close the gap. |
| Messages people wrote | 212 public free-text messages (Apache-2.0), single pass, no follow-up: under-call 10.9% (4.7–23.0, 5 of 46), over-call 45.2%, true disease among the possible conditions 68%. Not caregiver messages. |
| Real caregiver messages | **Still open**: none exist here; they need collecting from caregivers, with consent. |
| Docs | `docs/RESULTS.md` and `docs/PAPER_EVIDENCE.md` now quote the current saved figures, plus a "Beyond the paper" section. |
| Full re-check | 1070 tests pass (1 expected failure, 1 unexpected pass, as before). All 18 existing evaluations re-run and compared value by value with the saved results: the 15 that do not use the model match exactly; the 3 that do differ in 13 values, and no printed figure moved except the two known run-to-run ones (phrasing agreement 70% / 75%, the prompted model's "severe" count 251 / 247). Saved results kept. |

## F. Already fixed (2026-11-22, not committed yet)
| # | Item | Locked by |
|---|---|---|
| F1 | An infant under 2 months with a danger sign → EMERGENCY + routed (emergency + newborn); unknown signs asked; all clear → deferred. **To be reverted (Q1, phase 1).** | `tests/test_reported_defects.py` |
| F2 | "not able to drink" etc. no longer → alcohol history (required-cue guard). Generalised by N1. | same |
| F3 | Doctor report HTML-escaped; caller/model text Markdown-escaped | same (AppTest) |
| F4 | Malformed Ollama/Groq replies → typed errors + fallbacks; malformed Google Translate → passthrough | same |
