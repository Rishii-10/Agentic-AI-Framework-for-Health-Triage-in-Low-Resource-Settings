"""Build data/disease_symptoms_combined.csv: ONE row per disease (41 rows), every cell filled.

Run from triage-poc/:  python data/build_disease_symptoms_combined.py

Column groups (70 columns):
  A  Disease, Symptom_1..17, Symptom_1..17_weight                       (from the data)
  B  priority features the model uses first                             (author-assigned, SYNTHETIC)
  C  urgency and response                                               (from the data + the code)
  D  typical device-measured values                                     (author-assigned, SYNTHETIC)
  +  Description                                                        (Kaggle symptom_Description.csv)

Sources:
  disease_symptoms.csv      merged, de-duplicated symptoms per disease (first-appearance order, original spelling)
  Symptom-severity.csv      symptom weight 1-7 (Kaggle "Disease Symptom Prediction"); its duplicate
                            fluid_overload (6 and 4) uses 6 by owner decision; its stray "prognosis" row is ignored
  disease_severity.csv      urgency_level
  disease_precautions.csv   Precaution_1..4
  symptom_Description.csv   Description
  app/emergency_scorer.py   _DISEASE_ATTRS -> time_to_treatment / complication / transmissibility scores
  app/disease_classifier.py _RED_FLAG_TOKENS -> red_flag_symptom
  app/routing/router.py     _DISEASE_SERVICE + "MODERATE/MILD are not routed" -> facility_service_needed, care_setting

Fill rules (no blank cells): text "none" when absent, numbers 0 when absent, vitals use the normal value
(37.0 C, 16 breaths/min, 80 beats/min, 120 mmHg, 98 %, 100 mg/dL) when the disease does not change them.
"""
import ast
import csv
import re
from collections import OrderedDict
from pathlib import Path

DATA = Path(__file__).resolve().parent
APP = DATA.parent / "app"
OUT = DATA / "disease_symptoms_combined.csv"
N_SYMPTOM_COLS = 17

DESCRIPTION_ALIASES = {"Dimorphic hemorrhoids(piles)": "Dimorphic hemmorhoids(piles)"}
FLUID_OVERLOAD_WEIGHT = 6

# --- group C values that are a project mapping of the urgency tier (not in the source data) ---------
GO_WITHIN_HOURS = {"EMERGENCY": 0, "SEVERE": 24, "MODERATE": 72, "MILD": 168}
CARE_SETTING = {"EMERGENCY": "emergency", "SEVERE": "facility", "MODERATE": "home", "MILD": "home"}

# --- groups B and D: AUTHOR-ASSIGNED, SYNTHETIC typical values per disease ----------------------------
# Not measured, not clinically validated. Ordered levels:
#   onset_speed: sudden < over_days < gradual          fever_pattern: none / low / high_continuous / comes_and_goes / step_ladder
#   drinking_eating_effect: normal < reduced < stops   fits_risk: none < low < high
#   consciousness_effect: alert < drowsy < may_become_unconscious
#   vomiting_level: none < some < vomits_everything    dehydration_risk: none < low < high
#   mobility_effect: normal < limited < bedridden      spread_route: none / air / water_food / mosquito / blood_sexual / touch
#   most_affected_age_group: child / teen / adult / elderly / all     pregnancy_risk: none < moderate < high
#   peak_season: monsoon / summer / winter / all_year  course: one_time / recurrent / long_term
B_COLS = ["typical_days_min", "typical_days_max", "onset_speed", "fever_pattern", "drinking_eating_effect",
          "fits_risk", "consciousness_effect", "vomiting_level", "dehydration_risk", "mobility_effect",
          "spread_route", "most_affected_age_group", "pregnancy_risk", "peak_season", "course"]
D_COLS = ["typical_temperature_c", "typical_breaths_per_min", "typical_pulse_per_min",
          "typical_systolic_bp_mmhg", "typical_spo2_percent", "typical_blood_sugar_mg_dl"]
NORMAL = (37.0, 16, 80, 120, 98, 100)

PROFILE = {
    # disease: (days_min, days_max, onset, fever, drinking, fits, consciousness, vomiting, dehydration, mobility,
    #           spread, age_group, pregnancy, season, course), (temp, breaths, pulse, sbp, spo2, sugar)
    "(vertigo) Paroymsal  Positional Vertigo": ((1, 14, "sudden", "none", "normal", "none", "alert", "some", "low", "limited", "none", "elderly", "none", "all_year", "recurrent"), (37.0, 16, 84, 120, 98, 100)),
    "AIDS": ((180, 3650, "gradual", "comes_and_goes", "reduced", "low", "alert", "none", "low", "limited", "blood_sexual", "adult", "high", "all_year", "long_term"), (38.3, 18, 96, 110, 97, 95)),
    "Acne": ((30, 365, "gradual", "none", "normal", "none", "alert", "none", "none", "normal", "none", "teen", "none", "all_year", "recurrent"), NORMAL),
    "Alcoholic hepatitis": ((7, 60, "over_days", "low", "reduced", "low", "drowsy", "some", "low", "limited", "none", "adult", "moderate", "all_year", "long_term"), (37.8, 18, 100, 110, 97, 90)),
    "Allergy": ((1, 7, "sudden", "none", "normal", "none", "alert", "none", "none", "normal", "none", "all", "none", "summer", "recurrent"), (37.0, 16, 82, 120, 98, 100)),
    "Arthritis": ((60, 3650, "gradual", "none", "normal", "none", "alert", "none", "none", "limited", "none", "elderly", "none", "winter", "long_term"), NORMAL),
    "Bronchial Asthma": ((1, 7, "sudden", "low", "normal", "none", "alert", "none", "none", "limited", "none", "all", "moderate", "winter", "recurrent"), (37.5, 28, 110, 120, 92, 100)),
    "Cervical spondylosis": ((30, 3650, "gradual", "none", "normal", "none", "alert", "none", "none", "limited", "none", "elderly", "none", "all_year", "long_term"), NORMAL),
    "Chicken pox": ((5, 14, "over_days", "low", "normal", "low", "alert", "none", "low", "limited", "air", "child", "high", "summer", "one_time"), (38.3, 20, 96, 115, 98, 100)),
    "Chronic cholestasis": ((30, 365, "gradual", "none", "reduced", "none", "alert", "some", "low", "limited", "none", "adult", "high", "all_year", "long_term"), (37.0, 16, 82, 118, 98, 95)),
    "Common Cold": ((3, 10, "over_days", "low", "normal", "none", "alert", "none", "none", "normal", "air", "all", "none", "winter", "recurrent"), (37.8, 18, 88, 118, 98, 100)),
    "Dengue": ((2, 10, "sudden", "high_continuous", "reduced", "low", "alert", "some", "high", "bedridden", "mosquito", "all", "high", "monsoon", "one_time"), (39.5, 22, 100, 100, 97, 100)),
    "Diabetes": ((365, 3650, "gradual", "none", "normal", "low", "alert", "none", "low", "normal", "none", "adult", "high", "all_year", "long_term"), (37.0, 16, 84, 130, 98, 250)),
    "Dimorphic hemmorhoids(piles)": ((7, 180, "gradual", "none", "normal", "none", "alert", "none", "none", "limited", "none", "adult", "moderate", "all_year", "recurrent"), NORMAL),
    "Drug Reaction": ((1, 14, "sudden", "low", "normal", "low", "alert", "some", "low", "limited", "none", "all", "moderate", "all_year", "one_time"), (37.8, 18, 96, 115, 97, 100)),
    "Fungal infection": ((7, 60, "gradual", "none", "normal", "none", "alert", "none", "none", "normal", "touch", "all", "none", "monsoon", "recurrent"), NORMAL),
    "GERD": ((7, 365, "gradual", "none", "normal", "none", "alert", "some", "none", "normal", "none", "adult", "moderate", "all_year", "recurrent"), NORMAL),
    "Gastroenteritis": ((1, 7, "sudden", "low", "reduced", "low", "drowsy", "vomits_everything", "high", "limited", "water_food", "child", "moderate", "monsoon", "one_time"), (38.0, 22, 110, 100, 98, 90)),
    "Heart attack": ((0, 1, "sudden", "none", "normal", "none", "may_become_unconscious", "some", "low", "bedridden", "none", "elderly", "moderate", "winter", "one_time"), (37.0, 24, 110, 100, 94, 140)),
    "Hepatitis B": ((30, 180, "gradual", "low", "reduced", "low", "alert", "some", "low", "limited", "blood_sexual", "adult", "high", "all_year", "long_term"), (37.8, 18, 88, 115, 98, 95)),
    "Hepatitis C": ((30, 3650, "gradual", "none", "reduced", "none", "alert", "some", "low", "limited", "blood_sexual", "adult", "moderate", "all_year", "long_term"), (37.2, 16, 84, 118, 98, 95)),
    "Hepatitis D": ((30, 180, "gradual", "low", "reduced", "low", "alert", "some", "low", "limited", "blood_sexual", "adult", "high", "all_year", "long_term"), (37.8, 18, 90, 115, 98, 95)),
    "Hepatitis E": ((14, 60, "over_days", "low", "reduced", "low", "may_become_unconscious", "some", "low", "bedridden", "water_food", "adult", "high", "monsoon", "one_time"), (38.0, 20, 100, 105, 97, 80)),
    "Hypertension": ((365, 3650, "gradual", "none", "normal", "low", "alert", "none", "none", "normal", "none", "elderly", "high", "all_year", "long_term"), (37.0, 16, 88, 165, 98, 105)),
    "Hyperthyroidism": ((90, 3650, "gradual", "none", "normal", "none", "alert", "none", "low", "normal", "none", "adult", "moderate", "all_year", "long_term"), (37.4, 18, 115, 135, 98, 100)),
    "Hypoglycemia": ((0, 1, "sudden", "none", "normal", "high", "may_become_unconscious", "some", "low", "limited", "none", "all", "moderate", "all_year", "recurrent"), (36.8, 18, 110, 115, 98, 50)),
    "Hypothyroidism": ((180, 3650, "gradual", "none", "normal", "none", "alert", "none", "none", "normal", "none", "adult", "moderate", "all_year", "long_term"), (36.5, 14, 60, 120, 98, 95)),
    "Impetigo": ((7, 21, "over_days", "low", "normal", "none", "alert", "none", "none", "normal", "touch", "child", "none", "summer", "one_time"), (37.8, 18, 90, 110, 98, 100)),
    "Jaundice": ((14, 60, "over_days", "low", "reduced", "low", "alert", "some", "low", "limited", "water_food", "all", "high", "monsoon", "one_time"), (38.0, 18, 90, 115, 98, 90)),
    "Malaria": ((3, 14, "sudden", "comes_and_goes", "reduced", "high", "drowsy", "some", "low", "bedridden", "mosquito", "all", "high", "monsoon", "one_time"), (39.5, 22, 110, 110, 97, 90)),
    "Migraine": ((0, 3, "sudden", "none", "normal", "none", "alert", "some", "none", "limited", "none", "adult", "moderate", "all_year", "recurrent"), NORMAL),
    "Osteoarthristis": ((365, 3650, "gradual", "none", "normal", "none", "alert", "none", "none", "limited", "none", "elderly", "none", "winter", "long_term"), NORMAL),
    "Paralysis (brain hemorrhage)": ((0, 1, "sudden", "none", "stops", "low", "may_become_unconscious", "some", "low", "bedridden", "none", "elderly", "moderate", "winter", "one_time"), (37.2, 20, 90, 180, 96, 130)),
    "Peptic ulcer diseae": ((14, 365, "gradual", "none", "reduced", "none", "alert", "some", "low", "normal", "none", "adult", "none", "all_year", "recurrent"), NORMAL),
    "Pneumonia": ((3, 21, "over_days", "high_continuous", "reduced", "low", "alert", "none", "low", "bedridden", "air", "child", "moderate", "winter", "one_time"), (39.0, 30, 110, 110, 92, 100)),
    "Psoriasis": ((180, 3650, "gradual", "none", "normal", "none", "alert", "none", "none", "normal", "none", "adult", "none", "winter", "long_term"), NORMAL),
    "Tuberculosis": ((21, 180, "gradual", "low", "reduced", "low", "alert", "some", "low", "limited", "air", "adult", "high", "all_year", "long_term"), (37.8, 22, 96, 110, 95, 95)),
    "Typhoid": ((7, 28, "over_days", "step_ladder", "reduced", "low", "drowsy", "some", "low", "bedridden", "water_food", "all", "moderate", "monsoon", "one_time"), (39.5, 20, 90, 110, 98, 95)),
    "Urinary tract infection": ((2, 10, "over_days", "low", "normal", "none", "alert", "none", "low", "normal", "none", "adult", "high", "summer", "recurrent"), (37.8, 18, 90, 118, 98, 100)),
    "Varicose veins": ((365, 3650, "gradual", "none", "normal", "none", "alert", "none", "none", "limited", "none", "adult", "moderate", "all_year", "long_term"), NORMAL),
    "hepatitis A": ((14, 60, "over_days", "low", "reduced", "low", "alert", "some", "low", "limited", "water_food", "child", "moderate", "monsoon", "one_time"), (38.0, 18, 90, 115, 98, 95)),
}


def _key(s: str) -> str:
    """Spelling-insensitive symptom key: the severity file writes 'dischromic_patches' / 'foul_smell_ofurine'
    where disease_symptoms.csv has 'dischromic _patches' / 'foul_smell_of urine'."""
    return re.sub(r"[\s_]+", "", s.strip().lower())


def _read(name: str) -> list[list[str]]:
    with open(DATA / name, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def _literal_from_source(path: Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(t, ast.Name) and t.id == name for t in targets):
            value = node.value
            if isinstance(value, ast.Call):  # frozenset({...})
                value = value.args[0]
            return ast.literal_eval(value)
    raise KeyError(f"{name} not found in {path}")


def build() -> list[OrderedDict]:
    symptoms: dict[str, list[str]] = {}
    for row in _read("disease_symptoms.csv")[1:]:
        if not row or not row[0].strip():
            continue
        lst = symptoms.setdefault(row[0].strip(), [])
        for cell in row[1:]:
            tok = cell.strip()
            if tok and tok not in lst:
                lst.append(tok)

    weights: dict[str, int] = {}
    for row in _read("Symptom-severity.csv")[1:]:
        if row and row[0].strip() and row[0].strip() != "prognosis":
            weights[_key(row[0])] = int(row[1])
    weights[_key("fluid_overload")] = FLUID_OVERLOAD_WEIGHT

    severity = {r[0].strip(): r[1].strip().upper() for r in _read("disease_severity.csv")[1:] if r}
    precautions = {r[0].strip(): [c.strip() for c in r[1:5]] for r in _read("disease_precautions.csv")[1:] if r}
    descriptions = {DESCRIPTION_ALIASES.get(r[0].strip(), r[0].strip()): r[1].strip()
                    for r in _read("symptom_Description.csv")[1:] if r}

    attrs = _literal_from_source(APP / "emergency_scorer.py", "_DISEASE_ATTRS")
    red_flags = _literal_from_source(APP / "disease_classifier.py", "_RED_FLAG_TOKENS")
    disease_service = _literal_from_source(APP / "routing" / "router.py", "_DISEASE_SERVICE")

    for name, src in (("severity", severity), ("precautions", precautions), ("descriptions", descriptions),
                      ("_DISEASE_ATTRS", attrs), ("PROFILE", PROFILE)):
        missing = sorted(set(symptoms) - set(src))
        assert not missing, f"{name} has no entry for {missing}"
    unweighted = sorted({t for lst in symptoms.values() for t in lst if _key(t) not in weights})
    assert not unweighted, f"no weight for {unweighted}"
    assert max(len(v) for v in symptoms.values()) == N_SYMPTOM_COLS

    rows = []
    for disease in sorted(symptoms, key=str.lower):
        toks = symptoms[disease]
        tier = severity[disease]
        r = OrderedDict(Disease=disease)
        for i in range(N_SYMPTOM_COLS):
            r[f"Symptom_{i + 1}"] = toks[i] if i < len(toks) else "none"
        for i in range(N_SYMPTOM_COLS):
            r[f"Symptom_{i + 1}_weight"] = weights[_key(toks[i])] if i < len(toks) else 0
        b, d = PROFILE[disease]
        r["symptom_count"] = len(toks)
        r.update(zip(B_COLS, b))
        time_tx, complication, transmissibility = attrs[disease]
        flags = [t for t in toks if t in red_flags]
        services = (["emergency"] + ([disease_service[disease]] if disease in disease_service else [])
                    if tier == "EMERGENCY" else ["general"] if tier == "SEVERE" else ["none"])
        r["urgency_level"] = tier
        r["time_to_treatment_score"] = time_tx
        r["complication_score"] = complication
        r["transmissibility_score"] = transmissibility
        r["red_flag_symptom"] = ";".join(flags) if flags else "none"
        r["facility_service_needed"] = ";".join(services)
        r["go_to_facility_within_hours"] = GO_WITHIN_HOURS[tier]
        r["care_setting"] = CARE_SETTING[tier]
        pre = [p for p in precautions[disease] if p]
        for i in range(4):
            r[f"Precaution_{i + 1}"] = pre[i] if i < len(pre) else "none"
        r.update(zip(D_COLS, d))
        r["Description"] = descriptions[disease]
        rows.append(r)
    return rows


def main() -> None:
    rows = build()
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    blanks = sum(1 for r in rows for v in r.values() if str(v).strip() == "")
    print(f"wrote {OUT.name}: {len(rows)} rows x {len(rows[0])} columns, {blanks} blank cells")


if __name__ == "__main__":
    main()
