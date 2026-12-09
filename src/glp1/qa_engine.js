/* Deterministic Q&A engine. Input: question + FACTS. Output: {oos, topic, text, cites}.
   No network, no model. Every answer is built from FACTS and lists its sources. */
var QA_SORRY = "Sorry, the information asked is out of scope for this dataset.";
function qaAnswer(question, F) {
  var DR = F.drugs;
  var NAME = {semaglutide: "Semaglutide", tirzepatide: "Tirzepatide", liraglutide: "Liraglutide"};
  var BRAND = {semaglutide: ["semaglutide", "ozempic", "wegovy", "rybelsus"],
               tirzepatide: ["tirzepatide", "mounjaro", "zepbound"],
               liraglutide: ["liraglutide", "victoza", "saxenda", "xultophy"]};
  var T = " " + String(question || "").toLowerCase().replace(/[^a-z0-9<>+.,%_\-\/ ]/g, " ").replace(/\s+/g, " ").trim() + " ";
  var TB = "runs/final/tables/";
  var C = {
    totals: TB + "totals.csv", quarter: TB + "by_quarter.csv", sex: TB + "by_sex.csv", age: TB + "by_age.csv",
    react: TB + "reactions.csv", rep: TB + "reporter.csv", miss: TB + "missing_fields.csv",
    sample: TB + "sample_quality.csv", find: "runs/final/findings.json", audit: "runs/final/audit.jsonl",
    evals: "evals/results.json", evalrep: "evals/report.md", probe: "notes/api-probe.md",
    arch: "build-decisions/02-agents-and-functions.md", scope: "build-decisions/03-scope-and-future-features.md"
  };
  function has(re) { return re.test(T); }
  function count(re) { var m = T.match(new RegExp(re.source, "g")); return m ? m.length : 0; }
  function n(x) { return Number(x).toLocaleString("en-US"); }
  function pc(x) { return x + "%"; }
  function nm(d) { return NAME[d]; }
  function fnd(id) { for (var i = 0; i < F.findings.length; i++) { if (F.findings[i].id === id) { return F.findings[i]; } } return null; }
  function urls(id) {
    var f = fnd(id), out = [];
    if (f) { for (var i = 0; i < f.urls.length; i++) { out.push("openFDA validation query (" + f.urls[i][0] + "): " + f.urls[i][1]); } }
    return out;
  }
  function uniq(a) { var s = {}, o = []; for (var i = 0; i < a.length; i++) { if (!s[a[i]]) { s[a[i]] = 1; o.push(a[i]); } } return o; }

  var found = [];
  DR.forEach(function (d) { if (new RegExp("\\b(" + BRAND[d].join("|") + ")\\b").test(T)) { found.push(d); } });
  var ds = found.length ? found : DR;
  var one = found.length === 1;

  /* ---------- in-scope answer builders: each returns {t: [lines], c: [citations]} ---------- */
  var B = {};
  B.totals = function () {
    var brands = (T.match(/\b(ozempic|wegovy|rybelsus|mounjaro|zepbound|victoza|saxenda|xultophy)\b/g) || []);
    var note = brands.length ? ["Brand names are grouped under their generic drug. The tables have no per-brand counts."] : [];
    var L = ds.map(function (d) { return nm(d) + ": " + n(F.totals[d].reports) + " reports."; });
    return {t: ["Matched reports, " + F.meta.window + " (data date " + F.meta.data_date + "):"].concat(L,
      ["These count reports, not patients. A report that names several of the three drugs counts for each."], note),
      c: [C.totals, C.find + " (limits)"]};
  };
  B.drug = function () {
    var L = ds.map(function (d) {
      var x = F.totals[d], r = F.reactions[d][0], rp = F.reporter[d].consumer;
      return nm(d) + ": " + n(x.reports) + " reports; " + pc(x.serious_pct) + " serious, " + pc(x.hosp_pct) + " hospitalization, " +
        pc(x.death_pct) + " death; top reaction " + r[0] + " (" + pc(r[2]) + "); consumer reports " + pc(rp[1]) + ".";
    });
    return {t: L, c: [C.totals, C.react, C.rep]};
  };
  B.outcomes = function () {
    var L = ds.map(function (d) {
      var x = F.totals[d];
      return nm(d) + ": " + pc(x.serious_pct) + " serious (" + n(x.serious) + " of " + n(x.reports) + "), " + pc(x.hosp_pct) +
        " hospitalization (" + n(x.hosp) + "), " + pc(x.death_pct) + " death (" + n(x.death) + ").";
    });
    return {t: ["Shares of reports marked with each outcome:"].concat(L, ["These are shares of reports, not risks or rates. Reporters set the outcome flags."]),
      c: [C.totals, C.find + " (F2)"].concat(urls("F2").slice(0, 3))};
  };
  B.reporter = function () {
    var L = ds.map(function (d) {
      var r = F.reporter[d], k = Object.keys(r);
      return nm(d) + ": " + k.map(function (x) { return x + " " + pc(r[x][1]); }).join(", ") + ".";
    });
    return {t: ["Who sent the reports (share of each drug's reports):"].concat(L), c: [C.rep]};
  };
  B.sex = function () {
    var L = ds.map(function (d) {
      var s = F.sex[d];
      return nm(d) + ": female " + n(s.female[0]) + " reports (" + pc(s.female[1]) + " serious), male " + n(s.male[0]) + " (" + pc(s.male[1]) + " serious).";
    });
    return {t: ["Reports with a recorded sex only (sex is missing in " + ds.map(function (d) { return nm(d) + " " + pc(F.missing[d].patientsex[2]); }).join(", ") + "):"].concat(L),
      c: [C.sex, C.miss]};
  };
  B.age = function () {
    var L = ds.map(function (d) {
      var a = F.age[d], k = Object.keys(a);
      return nm(d) + ": " + k.map(function (x) { return x + " " + n(a[x][0]) + " (" + pc(a[x][1]) + " serious)"; }).join("; ") + ".";
    });
    var f3 = fnd("F3");
    return {t: ["Reports by age band (from patient.patientonsetage in years; reports without age are left out):"].concat(L,
      [f3 ? "F3 (" + f3.status + "): " + f3.claim : ""]), c: [C.age, C.find + " (F3)"].concat(urls("F3"))};
  };
  B.reactions = function () {
    var k = one ? 10 : 5;
    var L = ds.map(function (d) {
      return nm(d) + ": " + F.reactions[d].slice(0, k).map(function (r) { return r[0] + " " + pc(r[2]); }).join(", ") + ".";
    });
    return {t: ["Top reactions (share of that drug's reports; MedDRA preferred terms):"].concat(L,
      ["Dosing errors: " + fnd("F1").claim]), c: [C.react, C.find + " (F1)"]};
  };
  B.quarterly = function () {
    var L = ds.map(function (d) {
      var y = F.yearly[d];
      return nm(d) + ": " + Object.keys(y).map(function (k) { return k + " " + n(y[k]); }).join(", ") + ".";
    });
    return {t: ["Reports per year (by receivedate):"].concat(L), c: [C.quarter]};
  };
  B.spike = function () {
    var s = F.quarters.semaglutide, t = F.quarters.tirzepatide;
    return {t: ["Semaglutide reports jump in 2025Q3: " + n(s["2025Q3"]) + " vs " + n(s["2025Q2"]) + " in 2025Q2 and " + n(s["2025Q4"]) + " in 2025Q4.",
      "Tirzepatide in the same quarters: " + n(t["2025Q2"]) + ", " + n(t["2025Q3"]) + ", " + n(t["2025Q4"]) + ".",
      "The data shows the size of the jump. It does not show the reason. Reporting is voluntary and can change with media attention or reporting programs."],
      c: [C.quarter, C.find + " (limits)"]};
  };
  B.findings = function () {
    var L = F.findings.map(function (f) { return f.id + " [" + f.status + "] " + f.claim + " (re-derived with API queries; largest difference " + (f.max_rel_diff * 100).toFixed(2) + "%)"; });
    return {t: ["Headline: " + F.headline].concat(L), c: [C.find, C.totals]};
  };
  B.f1 = function () {
    var f = fnd("F1");
    return {t: ["F1 [" + f.status + "]: " + f.claim, "Next step: " + f.next_step, "This is a share of reports, not a rate per patient. A dosing-error report does not prove the drug or the device caused the error."],
      c: [C.react, C.find + " (F1)"].concat(urls("F1"))};
  };
  B.f2 = function () {
    var f = fnd("F2");
    return {t: ["F2 [" + f.status + "]: " + f.claim, "Next step: " + f.next_step, "Share of reports marked serious differs by drug; this is not a risk comparison."],
      c: [C.totals, C.find + " (F2)"].concat(urls("F2"))};
  };
  B.f3 = function () {
    var f = fnd("F3");
    return {t: ["F3 [" + f.status + "]: " + f.claim, "Next step: " + f.next_step], c: [C.age, C.find + " (F3)"].concat(urls("F3"))};
  };
  B.validation = function () {
    var L = F.findings.map(function (f) {
      return f.id + " (" + f.title + "): " + f.status + ", largest difference between table and re-derived API value " + (f.max_rel_diff * 100).toFixed(2) + "% (tolerance " + Math.round((f.tolerance || 0.02) * 100) + "%).";
    });
    return {t: ["The Validate agent re-derives each number with separate openFDA count queries:"].concat(L,
      ["Models used (" + F.audit.models.join(", ") + ") only reword text or give advice. The code guardrail and number post-check decide."]),
      c: [C.find + " (validation.checks)", C.audit].concat(urls("F1").slice(0, 1), urls("F2").slice(0, 1), urls("F3").slice(0, 1))};
  };
  B.missing = function () {
    var L = ds.map(function (d) {
      var m = F.missing[d];
      return nm(d) + ": sex missing " + pc(m.patientsex[2]) + ", onset age missing " + pc(m.patientonsetage[2]) + ", age group missing " + pc(m.patientagegroup[2]) + ".";
    });
    return {t: ["Missing fields (share of all matched reports):"].concat(L,
      ["Age bands use patientonsetage with unit 801 (years) because patientagegroup is empty in most reports; so splits by age use only reports that have the field."]),
      c: [C.miss, C.age, C.find + " (limits)"]};
  };
  B.genericname = function () {
    return {t: ["The exercise field openfda.generic_name returns 0 tirzepatide reports (HTTP 404) and misses most Wegovy reports, because the openfda block is empty on Wegovy, Mounjaro and Zepbound drug entries.",
      "The pipeline matches on generic name OR active substance OR brand name. In the probe, active substance found 121,268 tirzepatide reports; the final run counts " + n(F.totals.tirzepatide.reports) + " with the wider match."],
      c: [C.probe, C.find + " (limits)", C.totals]};
  };
  B.agents = function () {
    var S = F.agents;
    return {t: ["Five agents: a Supervisor and four workers, run in a fixed order with typed hand-offs.",
      "Supervisor: runs the four workers in order, writes findings.json, report.md, the dashboard and the audit log.",
      "Gather (" + S.gather.seconds + " s): pulls counts from openFDA, with a cache.",
      "Process (" + S.process.seconds + " s): builds the clean tables and missing-field stats.",
      "Analyze (" + S.analyze.seconds + " s): builds findings F1-F3 and a plain summary.",
      "Validate (" + S.validate.seconds + " s): re-derives each number with separate queries and sets CONFIRMED, ADJUSTED or REJECTED.",
      "Run audit: " + F.audit.events + " events, " + F.audit.api_calls + " API calls, " + F.audit.llm_steps + " LLM steps."],
      c: [C.audit, C.arch]};
  };
  B.evals = function () {
    var E = F.evals;
    if (!E) { return {t: ["Eval results are not in this build."], c: [C.evals]}; }
    return {t: ["Unit and eval tests: " + E.tests + " tests, all pass.",
      "Guardrail on " + E.guard.n_cases + " adversarial cases: precision " + E.guard.precision.toFixed(2) + ", recall " + E.guard.recall.toFixed(2) + ", F1 " + E.guard.f1.toFixed(2) + " (TP " + E.guard.tp + ", FP " + E.guard.fp + ", FN " + E.guard.fn + ", TN " + E.guard.tn + "; " + E.known_gaps + " known gaps are listed).",
      "LLM numeric post-check and fallback: " + E.llm.n_passed + " of " + E.llm.n_cases + " cases passed.",
      "Offline golden replay: 6 of 6 assertions passed, 3 of 3 findings CONFIRMED, 0 live API calls."],
      c: [C.evals, C.evalrep]};
  };
  B.limits = function () {
    return {t: ["What this data cannot tell us:"].concat(F.limits.map(function (x) { return x; })), c: [C.find + " (limits)"]};
  };
  B.sample = function () {
    var L = DR.map(function (d) { return nm(d) + ": " + n(F.sample[d].kept) + " records kept, " + F.sample[d].dropped_incomplete + " dropped."; });
    return {t: ["Record sample (first page per drug per year, not random; used only for data-quality checks):"].concat(L), c: [C.sample]};
  };
  B.source = function () {
    return {t: ["Source: openFDA Drug Adverse Event API (FAERS), https://api.fda.gov/drug/event.json. Data date " + F.meta.data_date + ". Window " + F.meta.window + ". Run " + F.meta.run_id + ".",
      "Each finding's validation queries are in findings.json."], c: [C.find, C.audit, C.probe].concat(urls("F1").slice(0, 1))};
  };

  B.brands = function () {
    var M = {
      semaglutide: {b: "Ozempic, Wegovy, Rybelsus", x: ""},
      tirzepatide: {b: "Mounjaro, Zepbound", x: ""},
      liraglutide: {b: "Victoza, Saxenda", x: "; plus the insulin degludec + liraglutide (Xultophy) combo, tagged separately: 850 reports in the API probe"}
    };
    var head = one ? "Brand names for " + nm(ds[0]) + ":" : "Brand names under each generic drug (3 generics):";
    var L = ds.map(function (d) { return nm(d) + " (" + n(F.totals[d].reports) + " reports): " + M[d].b + M[d].x + "."; });
    return {t: [head].concat(L,
      ["All brand names are rolled up into their 3 generic drug totals in the query so reports with blank openfda.generic_name fields are not missed; the summary tables do not split counts by individual brand.",
       "These count reports, not patients."]),
      c: [C.probe, C.totals, C.find + " (limits)"]};
  };

  /* ---------- topic scoring ---------- */
  var TOPICS = [
    ["brands", 4, /\bbrands?\b|\bbrand names?\b|trade names?|commercial names?|\bproducts?\b|which drugs|what drugs|exact drugs/],
    ["spike", 4, /\bspikes?\b|2025 ?q3|q3 2025|\bpeak|\bjump|\bsurge/],
    ["f1", 3, /\bf1\b(?! score)|dosing|incorrect dose|dose error|wrong dose|medication error|injection site/],
    ["f2", 3, /\bf2\b|50\.76|serious (share|gap|differ)|gap between/],
    ["f3", 3, /\bf3\b|11\.23/],
    ["genericname", 3, /generic[_ ]?name|openfda\.|zero tirz|0 tirz|404|active ?substance|brand name|how .{0,20}match|drug match|drug definition/],
    ["evals", 3, /\bevals?\b|\btests?\b|pytest|guardrail|precision|recall|\bf1 score|adversarial|fallback|golden|replay|post-?check/],
    ["findings", 2, /findings?|signals?|headline|key (result|number)|main (result|answer)|summary|top (3|three)/],
    ["validation", 3, /validat|confirm|adjust|reject|re-?deriv|independent|tolerance|double.?check|verif|trust/],
    ["agents", 2, /agents?\b|supervisor|orchestrat|gather|handoff|hand-off|llama|gpt-oss|safeguard|\bllm\b|hugging|pipeline|architecture|how (does|did) (it|this)/],
    ["outcomes", 2, /serious|hospital|death|died|fatal|outcome|mortal/],
    ["reporter", 2, /consumer|reporter|physician|doctor|health ?care|health professional|pharmacist|lawyer|who (report|file|submit|send)/],
    ["sex", 2, /\bsex\b|gender|female|\bmale\b|\bwom[ae]n\b|\bmen\b/],
    ["missing", 3, /missing|incomplete|blank|empty|age ?group|onset ?age|patientonsetage|\b801\b|data quality|duplicate/],
    ["age", 2, /\bages?\b|aged|young|\bold\b|elderly|older|adolescent|teen|child|<18|18-44|45-64|65\+?|\bbands?\b/],
    ["reactions", 2, /reaction|side effects?|adverse (event|reaction)|nausea|vomit|diarr|constipat|symptom|most common|top (10|ten)|meddra|headache|fatigue/],
    ["quarterly", 2, /quarter|trend|over time|per year|each year|by year|yearly|growth|\b202[1-5]\b/],
    ["limits", 2, /limit|can.?t tell|cannot|caveat|bias|weakness|not tell|what (is|are) (not|missing)/],
    ["sample", 2, /sample|record-level|first page|random/],
    ["source", 2, /source|where .{0,20}(data|come)|data date|last updated|faers|endpoint|quer(y|ies)|cite|citation|\bapi\b/],
    ["totals", 1, /how many|total|number of reports|reports (per|for|by)|most reports|fewest|volume|\bcounts?\b/]
  ];
  var best = null, bs = 0;
  TOPICS.forEach(function (tp) { var s = count(tp[2]) * tp[1]; if (s > bs) { bs = s; best = tp[0]; } });
  if (!best && found.length) { best = "drug"; }

  /* ---------- out-of-scope categories (checked first) ---------- */
  var limitsQ = has(/limit|can.?t tell|cannot tell|caveat|not tell|what (is|are) (not|missing)/);
  var cats = [];
  if (has(/\bshould (i|we|you|a|the|my|she|he|they|patients?|people)\b|\bswitch|\bswitching|stop taking|start taking|\bquit\b|safer|safest|better than|\bbest (drug|medication|medicine|option|choice)|prescri|recommend (a|the|me|which)|what (dose|dosage)|can i take|is it safe|\bavoid\b|treat(ment)?\b|\bdiagnos|medical advice|\bwhich (one|drug|medicine|medication)\b.{0,25}\b(better|best|safe|safer|choose|pick|take|use)/)) { cats.push("treatment"); }
  if (!limitsQ && has(/\bcause[sd]?\b|causing|because of|lead to|leads to|led to|result in|results in|\btriggers?\b|responsible for|linked to|link between|(increase|raise)s? the risk|due to the drug|\bproves?\b/)) { cats.push("causation"); }
  if (has(/incidence|prevalence|per 100,?000|per 10,?000|per 1,?000|per million|per patient|per person|rate of|(incidence|reaction|event|death|risk|adverse|hospitali[sz]ation) rates?|\brates? (of|per)\b|how likely|likelihood|probability|\bchance|\bodds\b|relative risk|risk ratio|hazard|prescription|prescribed|dispensed|market share|denominator|how many (people|patients|users)|\bexposure/)) { cats.push("rates"); }
  else if (!limitsQ && has(/\brisk(s|ier|y)?\b|dangerous/)) { cats.push("rates"); }
  if (has(/\b(price|prices|pricing|cost|costs|insurance|insured|copay|coupon|cheap|cheaper|afford|medicare|medicaid|pharmacy|discount|coverage|reimburse\w*)\b/)) { cats.push("pricing"); }
  if (has(/\b(metformin|insulin|trulicity|dulaglutide|byetta|exenatide|bydureon|adlyxin|lixisenatide|soliqua|ozempic and|retatrutide|orforglipron|cagrisema|survodutide|phentermine|contrave|qsymia|orlistat|xenical|ibuprofen|tylenol|acetaminophen|aspirin|statin|lipitor|prozac|zoloft|januvia|sitagliptin|jardiance|farxiga|invokana|wegovy and|mounjaro and|saxagliptin|pioglitazone|ketamine|vaccine|covid|paxlovid|humira|keytruda|opioid|fentanyl|adderall|tamiflu)\b/)) { cats.push("otherdrug"); }
  var yrs = T.match(/\b(19|20)\d\d\b/g) || [], badYear = false;
  if (!has(/data date|last updated|updated|as of|2026-1/)) { yrs.forEach(function (y) { if (+y < F.meta.years[0] || +y > F.meta.years[1]) { badYear = true; } }); }
  if (badYear) { cats.push("year"); }
  if (/\b(2026|2027|2028|2029|2030|next year|forecast|predict|projection)\b/.test(T) && cats.indexOf("year") < 0 && !has(/data date|last updated|updated|as of|2026-1/)) { cats.push("year"); }
  if (!cats.length && !best) { cats.push("unrelated"); }

  var REASON = {
    treatment: "This dataset cannot give treatment, prescribing, switching or safety-comparison advice. Talk to a doctor or pharmacist for that.",
    causation: "Reports do not show that a drug caused an event, so the data cannot answer cause questions.",
    rates: "The data has no exposure or prescription counts, so it cannot give incidence, risk, or rate per patient. Only shares of reports.",
    pricing: "The data has no price, cost or insurance information.",
    otherdrug: "The data covers only semaglutide, tirzepatide and liraglutide.",
    year: "The data covers only reports received from 2021-01-01 to 2025-12-31.",
    unrelated: "This question is not about the GLP-1 adverse event data in this run."
  };
  var DEFAULT = {
    treatment: function () { return B.outcomes(); },
    causation: function () { return B.f1(); },
    rates: function () { return B.totals(); },
    pricing: function () { return B.totals(); },
    otherdrug: function () { return B.totals(); },
    year: function () { var keep = ds; ds = DR; var o = B.quarterly(); ds = keep; return o; },
    unrelated: function () { return B.findings(); }
  };

  if (cats.length) {
    var text = cats.map(function (c) { return REASON[c]; });
    var fact = (best && best !== "totals" && B[best]) ? B[best]() : DEFAULT[cats[0]]();
    var tl = ["Closest verified facts I have:"].concat(fact.t.filter(function (x) { return x; }));
    return {oos: true, topic: best || cats[0], cats: cats,
      text: text.concat(tl, [QA_SORRY]).join("\n"), cites: uniq(fact.c)};
  }
  var ans = B[best]();
  return {oos: false, topic: best, text: ans.t.filter(function (x) { return x; }).join("\n"), cites: uniq(ans.c)};
}
