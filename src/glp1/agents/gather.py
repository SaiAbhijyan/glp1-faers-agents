"""GATHER agent: all openFDA calls for the tables and the record sample. Plain code."""
from __future__ import annotations

import hashlib

from ..api import OfflineMiss, OpenFDA
from ..config import AGE_BANDS, DRUGS, PAGE_LIMIT, SEX_CODES, YEARS, age_filter, base_search, drug_query
from ..models import GatherOutput

AGENT = "gather"
RXN = "patient.reaction.reactionmeddrapt.exact"


class GatherAgent:
    def __init__(self, api: OpenFDA, sample_limit: int = PAGE_LIMIT):
        self.api = api
        self.sample_limit = min(sample_limit, PAGE_LIMIT)

    def run(self) -> GatherOutput:
        api, c = self.api, {}
        for drug in DRUGS:
            s = base_search(drug)
            d = c[drug] = {}
            d["total"] = api.total(s, "total reports", AGENT)
            d["serious"] = api.count(s, "serious", "serious flag", AGENT)
            d["hosp"] = api.count(s, "seriousnesshospitalization", "hospitalization flag", AGENT)
            d["death"] = api.count(s, "seriousnessdeath", "death flag", AGENT)
            d["sex"] = api.count(s, "patient.patientsex", "sex", AGENT)
            d["daily"] = api.count(s, "receivedate", "reports per day", AGENT)
            d["reactions"] = api.count(s, RXN, "top reactions", AGENT, limit=25)
            d["qualification"] = api.count(s, "primarysource.qualification", "reporter type", AGENT)
            d["by_sex"] = {}
            for code in SEX_CODES:
                ss = base_search(drug, f"patient.patientsex:{code}")
                d["by_sex"][code] = {
                    "serious": api.count(ss, "serious", f"serious by sex {code}", AGENT),
                    "reactions": api.count(ss, RXN, f"top reactions sex {code}", AGENT, limit=10),
                }
            d["by_age"] = {}
            for band in AGE_BANDS:
                sa = base_search(drug, age_filter(band))
                d["by_age"][band] = {"serious": api.count(sa, "serious", f"serious by age {band}", AGENT)}
            d["missing_api"] = {
                f: api.total(base_search(drug, f"NOT _exists_:{f}"), f"missing {f}", AGENT)
                for f in ["patient.patientsex", "patient.patientonsetage", "patient.patientagegroup"]
            }
        samples: dict[str, list[str]] = {}
        for drug in DRUGS:
            samples[drug] = []
            for y in YEARS:
                params = {"search": f"{drug_query(drug)} AND receivedate:[{y}0101 TO {y}1231]",
                          "limit": self.sample_limit}
                try:
                    api.get(params, f"record sample {drug} {y}", AGENT)
                except OfflineMiss:  # small committed cache has counts only
                    api.audit.log("sample_skipped", agent=AGENT, drug=drug, year=y, reason="not in offline cache")
                    continue
                samples[drug].append(hashlib.sha256(api.url_for(params).encode()).hexdigest())
        return GatherOutput(counts=c, sample_files=samples, data_date=api.data_date,
                            api_live=api.audit.counts["api_live"], api_cache=api.audit.counts["api_cache"])
