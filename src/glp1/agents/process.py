"""PROCESS agent: clean tables from counts, plus record-level cleaning on a sample. Plain code."""
from __future__ import annotations

import gzip
import json
from collections import Counter
from pathlib import Path

import pandas as pd

from ..audit import Audit
from ..config import AGE_BANDS, QUALIFICATION, SEX_CODES, age_band, is_combo_entry, normalize_drug_entry
from ..models import GatherOutput, ProcessOutput

AGENT = "process"
SAMPLE_FIELDS = ["patient.patientsex", "patient.patientonsetage", "patient.patientagegroup",
                 "patient.reaction", "receivedate", "serious", "occurcountry",
                 "primarysource.qualification", "matched_drug.drugcharacterization"]


def pct(n: float, d: float) -> float:
    return round(100.0 * n / d, 2) if d else 0.0


def clean_sex(v) -> str:
    return SEX_CODES.get(str(v), "unknown") if v not in (None, "") else "missing"


def _get(rec: dict, dotted: str):
    cur = rec
    for k in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def flatten_record(rec: dict, drug: str) -> dict:
    p = rec.get("patient") or {}
    entries = [e for e in p.get("drug") or [] if normalize_drug_entry(e) == drug]
    reactions = [r.get("reactionmeddrapt") for r in p.get("reaction") or [] if r.get("reactionmeddrapt")]
    return {
        "drug": drug,
        "safetyreportid": rec.get("safetyreportid"),
        "safetyreportversion": int(rec.get("safetyreportversion") or 0),
        "receivedate": rec.get("receivedate"),
        "matched_entries": len(entries),
        "brand_reported": "|".join(sorted({(e.get("medicinalproduct") or "").upper() for e in entries})),
        "suspect_on_matched": any(e.get("drugcharacterization") == "1" for e in entries),
        "combo_product": any(is_combo_entry(e) for e in entries),
        "sex": clean_sex(p.get("patientsex")),
        "age_years_band": age_band(p.get("patientonsetage"), p.get("patientonsetageunit")),
        "serious": rec.get("serious") == "1",
        "hospitalization": rec.get("seriousnesshospitalization") == "1",
        "death": rec.get("seriousnessdeath") == "1",
        "reactions": "|".join(reactions),
        "n_reactions": len(reactions),
    }


def missing_in_record(rec: dict, drug: str) -> dict[str, bool]:
    out = {}
    for f in SAMPLE_FIELDS:
        if f == "matched_drug.drugcharacterization":
            entries = [e for e in (rec.get("patient") or {}).get("drug") or [] if normalize_drug_entry(e) == drug]
            out[f] = not any(e.get("drugcharacterization") for e in entries)
        else:
            v = _get(rec, f)
            out[f] = v in (None, "", [], {})
    return out


def clean_sample(records: list[dict], drug: str) -> tuple[pd.DataFrame, dict, Counter]:
    missing = Counter()
    rows = []
    for r in records:
        for f, m in missing_in_record(r, drug).items():
            missing[f] += int(m)
        rows.append(flatten_record(r, drug))
    df = pd.DataFrame(rows)
    q = {"drug": drug, "fetched": len(df)}
    if df.empty:
        return df, q, missing
    incomplete = (df["matched_entries"] == 0) | (df["n_reactions"] == 0) | df["receivedate"].isna()
    q["dropped_incomplete"] = int(incomplete.sum())
    df = df[~incomplete]
    before = len(df)
    df = df.sort_values("safetyreportversion").drop_duplicates("safetyreportid", keep="last")
    q["dropped_duplicate_id"] = before - len(df)
    q["kept"] = len(df)
    q["suspect_on_matched_pct"] = pct(df["suspect_on_matched"].sum(), len(df))
    q["combo_product_reports"] = int(df["combo_product"].sum())
    q["top_brands_reported"] = dict(Counter(df["brand_reported"]).most_common(4))
    return df, q, missing


class ProcessAgent:
    def __init__(self, cache_dir: Path, out_dir: Path, audit: Audit):
        self.cache_dir, self.out_dir, self.audit = cache_dir, out_dir, audit

    def _load(self, sha: str) -> list[dict]:
        path = self.cache_dir / f"{sha}.json.gz"
        if not path.exists():
            return []
        rec = json.loads(gzip.decompress(path.read_bytes()))
        return rec["body"].get("results", []) if rec["status"] == 200 else []

    def run(self, g: GatherOutput) -> ProcessOutput:
        c = g.counts
        t: dict[str, list[dict]] = {k: [] for k in
             ["totals", "by_quarter", "by_sex", "by_age", "reactions", "reactions_by_sex", "reporter"]}
        missing_rows: list[dict] = []
        for drug, d in c.items():
            n = d["total"]
            s1, h1, d1 = d["serious"].get("1", 0), d["hosp"].get("1", 0), d["death"].get("1", 0)
            t["totals"].append({"drug": drug, "reports": n, "serious": s1, "serious_pct": pct(s1, n),
                                "hospitalization": h1, "hospitalization_pct": pct(h1, n),
                                "death": d1, "death_pct": pct(d1, n)})
            qc: Counter = Counter()
            for day, k in d["daily"].items():
                qc[f"{day[:4]}Q{(int(day[4:6]) - 1) // 3 + 1}"] += k
            t["by_quarter"] += [{"drug": drug, "quarter": q, "reports": k} for q, k in sorted(qc.items())]
            for code, label in SEX_CODES.items():
                sb = d["by_sex"][code]
                rep = sum(sb["serious"].values())
                t["by_sex"].append({"drug": drug, "sex": label, "reports": rep,
                                    "serious": sb["serious"].get("1", 0),
                                    "serious_pct": pct(sb["serious"].get("1", 0), rep)})
                for rx, k in sb["reactions"].items():
                    t["reactions_by_sex"].append({"drug": drug, "sex": label, "reaction": rx, "reports": k,
                                                  "pct_of_sex_reports": pct(k, rep)})
            for band in AGE_BANDS:
                sb = d["by_age"][band]["serious"]
                rep = sum(sb.values())
                t["by_age"].append({"drug": drug, "age_band": band, "reports": rep, "serious": sb.get("1", 0),
                                    "serious_pct": pct(sb.get("1", 0), rep)})
            for i, (rx, k) in enumerate(d["reactions"].items(), 1):
                t["reactions"].append({"drug": drug, "rank": i, "reaction": rx, "reports": k,
                                       "pct_of_reports": pct(k, n)})
            for code, k in d["qualification"].items():
                t["reporter"].append({"drug": drug, "reporter": QUALIFICATION.get(code, code),
                                      "reports": k, "pct": pct(k, n)})
            for f, m in d["missing_api"].items():
                missing_rows.append({"source": "API, all matched reports", "drug": drug, "field": f,
                                     "missing": m, "of": n, "pct": pct(m, n)})

        quality, frames = [], []
        for drug, shas in g.sample_files.items():
            recs = [r for sha in shas for r in self._load(sha)]
            df, q, miss = clean_sample(recs, drug)
            quality.append(q)
            frames.append(df)
            for f in miss:
                missing_rows.append({"source": "record sample", "drug": drug, "field": f,
                                     "missing": miss[f], "of": len(recs), "pct": pct(miss[f], len(recs))})
            self.audit.log("process_sample", agent=AGENT, **{k: v for k, v in q.items()
                                                                         if k != "top_brands_reported"})
        t["missing_fields"] = missing_rows
        t["sample_quality"] = [{**q, "top_brands_reported": json.dumps(q.get("top_brands_reported", {}))}
                               for q in quality]

        tdir = self.out_dir / "tables"
        tdir.mkdir(parents=True, exist_ok=True)
        for name, rows in t.items():
            df = pd.DataFrame(rows)
            df.to_csv(tdir / f"{name}.csv", index=False)
            df.to_parquet(tdir / f"{name}.parquet", index=False)
        sample = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        sample.to_parquet(tdir / "sample_reports.parquet", index=False)
        self.audit.log("tables_written", agent=AGENT, dir=str(tdir), tables=list(t) + ["sample_reports"])
        return ProcessOutput(tables_dir=str(tdir), tables=t, missing_fields=missing_rows, sample_quality=quality)
