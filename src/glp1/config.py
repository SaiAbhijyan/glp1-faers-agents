"""Fixed settings: drugs, date window, age bands, field codes."""
from __future__ import annotations

API_URL = "https://api.fda.gov/drug/event.json"
DATE_FILTER = "receivedate:[20210101 TO 20251231]"
YEARS = [2021, 2022, 2023, 2024, 2025]
PAGE_LIMIT = 999  # without an API key, limit=1000 returns HTTP 403

DRUGS: dict[str, dict] = {
    "semaglutide": {"substance": "SEMAGLUTIDE", "brands": ["OZEMPIC", "WEGOVY", "RYBELSUS"]},
    "tirzepatide": {"substance": "TIRZEPATIDE", "brands": ["MOUNJARO", "ZEPBOUND"]},
    "liraglutide": {"substance": "LIRAGLUTIDE", "brands": ["VICTOZA", "SAXENDA"]},
}
COMBO_PRODUCTS = {"INSULIN DEGLUDEC AND LIRAGLUTIDE": "liraglutide"}

AGE_BANDS: dict[str, tuple[int, int]] = {
    "<18": (0, 17),
    "18-44": (18, 44),
    "45-64": (45, 64),
    "65+": (65, 130),
}
SEX_CODES = {"1": "male", "2": "female"}
QUALIFICATION = {
    "1": "physician",
    "2": "pharmacist",
    "3": "other health professional",
    "4": "lawyer",
    "5": "consumer",
}


def drug_query(drug: str) -> str:
    """Match a drug by generic name OR active substance OR brand (product) name.

    The brief's field `openfda.generic_name` alone returns 0 reports for
    tirzepatide (the openfda block is empty for MOUNJARO/ZEPBOUND entries).
    """
    d = DRUGS[drug]
    parts = [
        f'patient.drug.openfda.generic_name:"{drug}"',
        f'patient.drug.activesubstance.activesubstancename:"{d["substance"]}"',
    ] + [f'patient.drug.medicinalproduct:"{b}"' for b in d["brands"]]
    return "(" + " OR ".join(parts) + ")"


def base_search(drug: str, *extra: str) -> str:
    return " AND ".join([drug_query(drug), DATE_FILTER, *extra])


def age_filter(band: str) -> str:
    lo, hi = AGE_BANDS[band]
    return f"patient.patientonsetageunit:801 AND patient.patientonsetage:[{lo} TO {hi}]"


def age_band(age, unit) -> str | None:
    """Return the age band for an onset age. Only unit 801 (years) is used."""
    if age in (None, "") or str(unit) != "801":
        return None
    try:
        a = float(age)
    except (TypeError, ValueError):
        return None
    if a < 0 or a > 130:
        return None
    for band, (lo, hi) in AGE_BANDS.items():
        if lo <= a < hi + 1:
            return band
    return None


def normalize_drug_entry(entry: dict) -> str | None:
    """Map one patient.drug entry to a generic name (or None if not a target drug)."""
    names: list[str] = []
    names.append((entry.get("medicinalproduct") or "").upper())
    names.append(((entry.get("activesubstance") or {}).get("activesubstancename") or "").upper())
    of = entry.get("openfda") or {}
    names += [n.upper() for n in of.get("generic_name", []) + of.get("brand_name", [])]
    blob = " | ".join(names)
    for drug, d in DRUGS.items():
        if d["substance"] in blob or any(b in blob for b in d["brands"]):
            return drug
    return None


def is_combo_entry(entry: dict) -> bool:
    of = entry.get("openfda") or {}
    blob = " ".join([str(x).upper() for x in of.get("generic_name", [])]
                    + [((entry.get("activesubstance") or {}).get("activesubstancename") or "").upper()])
    return "DEGLUDEC" in blob and "LIRAGLUTIDE" in blob
