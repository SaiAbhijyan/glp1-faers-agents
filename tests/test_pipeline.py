"""Offline unit tests (no network)."""
from glp1 import guardrail
from glp1.agents.process import clean_sample, clean_sex
from glp1.agents.validate import ValidateAgent, apply_value_rule, status_for
from glp1.config import age_band, drug_query, normalize_drug_entry
from glp1.models import Finding


def test_brand_and_substance_normalize_to_generic():
    assert normalize_drug_entry({"medicinalproduct": "MOUNJARO", "openfda": {}}) == "tirzepatide"
    assert normalize_drug_entry({"medicinalproduct": "Wegovy 2.4mg"}) == "semaglutide"
    assert normalize_drug_entry({"medicinalproduct": "X", "activesubstance": {"activesubstancename": "LIRAGLUTIDE"}}) == "liraglutide"
    assert normalize_drug_entry({"medicinalproduct": "OZEMPIC", "openfda": {"generic_name": ["ORAL SEMAGLUTIDE"]}}) == "semaglutide"
    assert normalize_drug_entry({"medicinalproduct": "METFORMIN"}) is None


def test_drug_query_covers_brands_and_substance():
    q = drug_query("tirzepatide")
    assert 'activesubstancename:"TIRZEPATIDE"' in q and '"MOUNJARO"' in q and '"ZEPBOUND"' in q


def test_age_banding():
    assert age_band("17", "801") == "<18"
    assert age_band("17.5", "801") == "<18"
    assert age_band("18", "801") == "18-44"
    assert age_band("64", "801") == "45-64"
    assert age_band("65", "801") == "65+"
    assert age_band("30", "802") is None  # months are not years
    assert age_band(None, "801") is None
    assert age_band("200", "801") is None


def test_sex_cleaning():
    assert clean_sex("1") == "male" and clean_sex("2") == "female"
    assert clean_sex("0") == "unknown" and clean_sex(None) == "missing"


def _rec(i, v, drug="MOUNJARO", char="1", reactions=("NAUSEA",)):
    return {"safetyreportid": str(i), "safetyreportversion": str(v), "receivedate": "20230101",
            "patient": {"patientsex": "2", "patientonsetage": "70", "patientonsetageunit": "801",
                        "drug": [{"medicinalproduct": drug, "drugcharacterization": char}],
                        "reaction": [{"reactionmeddrapt": r} for r in reactions]}}


def test_clean_sample_dedupes_and_drops_incomplete():
    recs = [_rec(1, 1), _rec(1, 2), _rec(2, 1, reactions=()), _rec(3, 1, drug="METFORMIN")]
    recs[0]["duplicate"] = "1"  # earlier versions exist; NOT a reason to drop on its own
    df, q, missing = clean_sample(recs, "tirzepatide")
    assert q["fetched"] == 4 and q["dropped_incomplete"] == 2 and q["dropped_duplicate_id"] == 1
    assert q["kept"] == 1 and df.iloc[0]["safetyreportversion"] == 2
    assert df.iloc[0]["age_years_band"] == "65+"
    assert missing["patient.reaction"] == 1


def test_guardrail_flags_bad_text_and_passes_good_text():
    assert guardrail.check("Tirzepatide causes nausea.")
    assert guardrail.check("Doctors should switch patients to liraglutide.")
    assert guardrail.check("Women should avoid semaglutide.")
    assert guardrail.check("Avoid tirzepatide in elderly patients.")
    assert not guardrail.check("Serious share differs; worth a review by reporter type.")


def test_status_logic():
    assert status_for([0.0, 0.019], []) == "CONFIRMED"
    assert status_for([0.0, 0.05], []) == "ADJUSTED"
    assert status_for([0.0], [{"category": "causation"}]) == "REJECTED"
    assert apply_value_rule("range", {"a": 10.0, "b": 52.5}) == 42.5
    assert apply_value_rule("diff:a:b", {"a": 30.0, "b": 20.0}) == 10.0


def test_planted_bad_finding_is_rejected():
    bad = Finding(id="BAD", title="planted", claim="Semaglutide causes 2x more hospitalizations.",
                  value=2.0, unit="x", parts={}, evidence={"checks": {}, "value_rule": "range"},
                  summary="Women should avoid it.", next_step="Prescribe liraglutide instead.")
    out = ValidateAgent(api=None).check_finding(bad)
    assert out.status == "REJECTED"
    cats = {h["category"] for h in out.validation["guardrail_hits"]}
    assert {"causation", "treatment_recommendation", "demographic_steering"} <= cats


