"""Push Dose Evidence: transparent, conservative Europe PMC surveillance.

Automated discovery only. This script never invents numerical outcomes or claims
that abstracts have been independently appraised.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import pathlib
import re
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
REPORTS = HERE / "reports.json"
LOCAL_TIME = ZoneInfo("America/Chicago")
MAX_ARTICLES = 8
MAX_SECONDARY = 10
WINDOW_DAYS = 7

TOPIC_SEARCHES = {
    "Resuscitation": "cardiac arrest OR vasopressor OR shock OR resuscitation",
    "Toxicology": "overdose OR poisoning OR antidote OR toxicology",
    "Cardiology": "atrial fibrillation OR cardioversion OR arrhythmia OR heart failure",
    "Neurology": "stroke OR status epilepticus OR seizure OR migraine",
    "Infectious disease": "sepsis OR septic shock OR antibiotic OR antimicrobial",
    "Trauma": "trauma OR hemorrhage OR haemorrhage OR anticoagulation reversal",
    "Sedation & RSI": "intubation OR induction OR sedation OR analgesia",
    "Endocrine": "ketoacidosis OR hypoglycemia OR diabetic emergency",
    "Medication safety": "medication safety OR emergency pharmacist OR medication error",
    "Pediatrics": "pediatric emergency OR paediatric resuscitation",
    "Psychiatry": "acute agitation OR psychiatric emergency",
}

PHARM_TITLE = re.compile(
    r"\b(?:pharmacotherap\w*|pharmacolog\w*|drug\w*|medication\w*|"
    r"antibiotic\w*|antimicrobial\w*|anticoagula\w*|antiplatelet\w*|"
    r"thromboly\w*|vasopressor\w*|analgesi\w*|sedati\w*|opioid\w*|"
    r"antidote\w*|insulin|glucagon|thiamine|magnesium|epinephrine|"
    r"adrenaline|norepinephrine|noradrenaline|phenylephrine|vasopressin|"
    r"ketamine|etomidate|propofol|remimazolam|midazolam|fentanyl|morphine|"
    r"hydromorphone|buprenorphine|naloxone|flumazenil|rocuronium|"
    r"succinylcholine|metoprolol|diltiazem|amiodarone|adenosine|"
    r"lidocaine|alteplase|tenecteplase|tranexamic|prothrombin complex|"
    r"4f.pcc|andexanet|cefepime|vancomycin|piperacillin|meropenem|"
    r"corticosteroid\w*|glucocorticoid\w*|anticonvulsant\w*|"
    r"antipsychotic\w*|benzodiazepine\w*|antiviral\w*|antifungal\w*|"
    r"antihypertensive\w*|beta.blocker\w*|calcium.channel.blocker\w*|"
    r"reversal agent\w*|reversal therap\w*|dosing|dose.response)\b",
    re.I,
)
THERAPY_TITLE = re.compile(r"\b(?:treatment|therapy|management|guideline|consensus|prevention)\b", re.I)
ED_TITLE = re.compile(
    r"\b(?:emergency department|emergency medicine|emergency care|"
    r"prehospital|out.of.hospital|critically ill|critical care|intensive care|"
    r"ICU|cardiac arrest|resuscitation|shock|trauma|sepsis|septic|"
    r"overdose|poisoning|intubation|status epilepticus|stroke|"
    r"diabetic ketoacidosis|ketoacidosis|DKA|hypoglycemia|"
    r"atrial fibrillation|cardioversion|migraine|acute pain|"
    r"hemorrhage|haemorrhage|acute agitation|anaphylaxis)\b",
    re.I,
)
ED_CONTEXT = re.compile(
    r"\b(?:emergency department|emergency medicine|critical care|"
    r"intensive care|critically ill|resuscitation|trauma|sepsis|"
    r"prehospital|acute care|ICU)\b", re.I
)
LOW_VALUE_TYPES = re.compile(
    r"\b(?:case reports?|case.study|case.report|letter|editorial|"
    r"comment|reply|protocol|news|biography|validation study)\b", re.I
)
TITLE_EXCLUDE = re.compile(
    r"\b(?:case report|letter to the editor|reply to|comment on|"
    r"protocol for|study protocol|retraction|corrigendum)\b", re.I
)
OUTPATIENT_EXCLUDE = re.compile(
    r"\b(?:hospital.to.home|post.stroke follow.up|telemedicine|"
    r"medication adherence|self.management program|"
    r"chronic disease management|chronic wound|"
    r"rehabilitation program|outpatient follow.up|primary care)\b", re.I
)

# Editorial lanes: a broad mention of drugs is not evidence that a study
# compares treatments or can guide an acute prescribing decision.
NON_THERAPEUTIC = re.compile(
    r"\b(?:telemedicine|whatsapp|remote follow.up|post.stroke follow.up|"
    r"medication adherence|self.management|discrepanc\w*|reconcil\w*|"
    r"comorbidity ind\w*|risk tool|risk prediction|diagnostic accuracy|"
    r"biomarker\w*|machine learning|screening program|"
    r"quality improvement|workflow|patient engagement|"
    r"utilization pattern|prescribing trend|secular trend|"
    r"survey|implementation process|administrative|hospital.to.home)\b", re.I
)
NON_ED_PROCEDURE = re.compile(
    r"\b(?:postoperative|post-operative|perioperative|pulsed field ablation|"
    r"elective surgery|noncardiac surgery|surgical prophylaxis|"
    r"elective procedure|anesthesia intensive care unit)\b", re.I
)
TREATMENT_QUESTION = re.compile(
    r"\b(?:versus|vs\.?|compared with|comparison|comparative|"
    r"randomi[sz]ed|efficacy|effectiveness|dose|dosing|infusion|"
    r"administration|treatment|therapy|antidote|reversal|"
    r"resistance|pharmacokinetic\w*|pharmacodynamic\w*|"
    r"effect of|effects of|safety of|adverse event\w*|"
    r"outcomes? of|adjunct|route|protocol|"
    r"therapeutic target|medication use)\b", re.I
)
STRONG_DRUG = re.compile(
    r"\b(?:thiamine|fentanyl|ketamine|etomidate|propofol|remimazolam|"
    r"magnesium|epinephrine|norepinephrine|vasopressin|"
    r"rocuronium|succinylcholine|metoprolol|diltiazem|"
    r"amiodarone|adenosine|alteplase|tenecteplase|"
    r"tranexamic acid|prothrombin complex|4f.pcc|naloxone|"
    r"buprenorphine|cefepime|vancomycin|insulin|"
    r"antibiotic\w*|antimicrobial\w*|anticoagula\w*|"
    r"vasopressor\w*|sedati\w*|analgesi\w*|antidote\w*)\b", re.I
)


def editorial_lane(article: dict) -> tuple[str, str]:
    """Return treatment-first vs broader research, with transparent rationale.

    Rules use the title primarily; supporting articles remain discoverable
    without crowding the home page. Human curation is still needed.
    """
    title = clean(article.get("title"))
    design = clean(article.get("design"))
    if NON_THERAPEUTIC.search(title):
        return "secondary", "Care delivery, measurement, medication process, or non-treatment research."
    if NON_ED_PROCEDURE.search(title):
        return "secondary", "Primarily elective/perioperative rather than acute EM care."
    if not STRONG_DRUG.search(title):
        return "secondary", "No clearly named therapeutic agent or actionable drug class in the title."
    if not TREATMENT_QUESTION.search(title) and "randomized trial" not in design.lower():
        return "secondary", "No direct acute medication treatment/dosing question evident from the title."
    return "primary", "Direct acute medication treatment, dosing, safety or intervention comparison to consider."

CHILDREN = re.compile(r"\b(?:pediatric|paediatric|child(?:ren)?|infant|neonat\w*|adolescent)\b", re.I)
HTML_TAGS = re.compile(r"<[^>]*>")
WS = re.compile(r"\s+")


def clean(value: object) -> str:
    return WS.sub(" ", html.unescape(HTML_TAGS.sub(" ", str(value or "")))).strip()


def determine_design(title: str, types: str) -> tuple[str, int, int]:
    combined = (title + " " + types).lower()
    if re.search(r"\b(?:randomized|randomised)\b", combined) and "trial" in combined:
        return "Randomized trial", 15, 20
    if "meta-analysis" in combined or "systematic review" in combined:
        return "Systematic review / meta-analysis", 13, 16
    if "guideline" in combined or "consensus statement" in combined:
        return "Guideline / consensus", 12, 16
    if re.search(r"\b(?:cohort|observational|case.control|registry|propensity)\b", combined):
        return "Observational study", 10, 11
    if "review" in combined:
        return "Narrative / scoping review", 6, 5
    if "clinical trial" in combined:
        return "Clinical trial", 12, 14
    return "Other primary research", 6, 7


def classify_topic(title: str, abstract: str) -> str:
    # Title first: avoids adult studies labeled "Pediatrics" because the
    # Pediatrics search happened to return them first.
    t = title.lower()
    if CHILDREN.search(t):
        return "Pediatrics"
    patterns = [
        ("Toxicology", r"\b(?:overdose|poisoning|intoxicat\w*|antidote|toxicolog\w*|naloxone)\b"),
        ("Endocrine", r"\b(?:ketoacidosis|DKA|hypoglycemi\w*|insulin)\b"),
        ("Neurology", r"\b(?:stroke|seizure|epilepticus|migraine|thromboly\w*|tenecteplase|alteplase)\b"),
        ("Trauma", r"\b(?:trauma|hemorrhag\w*|haemorrhag\w*|massive transfusion|prothrombin complex)\b"),
        ("Infectious disease", r"\b(?:sepsis|septic|antibiotic\w*|antimicrobial\w*|infection\w*|cefepime|vancomycin)\b"),
        ("Sedation & RSI", r"\b(?:intubat\w*|rapid.sequence|sedat\w*|analgesi\w*|pain|ketamine|etomidate|propofol|fentanyl)\b"),
        ("Cardiology", r"\b(?:atrial fibrillation|arrhythmi\w*|cardioversion|heart failure|adenosine|metoprolol|amiodarone)\b"),
        ("Resuscitation", r"\b(?:cardiac arrest|resuscitat\w*|shock|vasopressor\w*|norepinephrine|epinephrine)\b"),
        ("Psychiatry", r"\b(?:agitation|psychiatr\w*|antipsychotic\w*)\b"),
        ("Medication safety", r"\b(?:pharmacist\w*|medication error\w*|medication discrepanc\w*|drug safety)\b"),
    ]
    for name, pattern in patterns:
        if re.search(pattern, t, re.I):
            return name
    if CHILDREN.search(abstract[:450]) and not re.search(r"\badult", title, re.I):
        return "Pediatrics"
    return "Other EM pharmacotherapy"


def score_article(record: dict) -> dict | None:
    title = clean(record.get("title"))
    abstract = clean(record.get("abstractText"))
    if not title or TITLE_EXCLUDE.search(title) or OUTPATIENT_EXCLUDE.search(title):
        return None
    pubtypes = record.get("pubTypeList") or {}
    types = " ".join(pubtypes.get("pubType", [])).lower()
    if LOW_VALUE_TYPES.search(types):
        return None

    title_med = bool(PHARM_TITLE.search(title))
    indirect_med = bool(THERAPY_TITLE.search(title) and PHARM_TITLE.search(abstract))
    # Mentioning a medication only in an unrelated abstract isn't enough.
    if not (title_med or indirect_med):
        return None
    pharma = 25 if title_med else 16

    ed_title = bool(ED_TITLE.search(title))
    # Primary screening is based on the TITLE: general mentions of emergency
    # medicine in an abstract cannot upgrade a non-acute medication study.
    if not ed_title:
        return None
    ed = 30

    design, evidence, practice = determine_design(title, types)
    if not title_med:
        practice = max(4, practice - 4)
    novelty = 5  # Neutral heuristic, not a claim of novelty.
    parts = {
        "ed_applicability": ed,
        "pharmacotherapy": pharma,
        "practice_impact": practice,
        "evidence_strength": evidence,
        "novelty_proxy": novelty,
    }
    score = sum(parts.values())
    if score < 70:
        return None

    pmid = str(record.get("pmid") or "").strip()
    doi = str(record.get("doi") or "").strip()
    if not pmid or not pmid.isdigit():
        return None
    journal = clean(
        record.get("journalTitle")
        or ((record.get("journalInfo") or {}).get("journal") or {}).get("title")
    )
    publication_date = str(record.get("firstPublicationDate") or "")
    full_text = record.get("fullTextUrlList") or {}
    urls = full_text.get("fullTextUrl") or []
    if isinstance(urls, dict):
        urls = [urls]
    pdf_url = ""
    # Link to an actual provider-declared PDF, never invent its URL.
    for link in urls:
        if str(link.get("documentStyle", "")).lower() == "pdf":
            candidate = str(link.get("url") or "").strip()
            if candidate.startswith("https://"):
                pdf_url = candidate
                break
    pmcid = str(record.get("pmcid") or "").strip()
    is_open_access = str(record.get("isOpenAccess") or "").upper() == "Y"
    lane, lane_reason = editorial_lane({"title": title, "design": design})
    return {
        "lane": lane,
        "lane_reason": lane_reason,
        "pdf_url": pdf_url,
        "full_text_url": ("https://europepmc.org/articles/" + pmcid) if pmcid else "",
        "is_open_access": is_open_access,
        "pmcid": pmcid,
        "title": title,
        "abstract": abstract[:6000],
        "abstract_truncated": len(abstract) > 6000,
        "pmid": pmid,
        "doi": doi,
        "journal": journal,
        "date": publication_date,
        "topic": classify_topic(title, abstract),
        "score": score,
        "score_details": parts,
        "score_version": 2,
        "design": design,
        "review_status": "Automated title/abstract screen only",
        "source": "Europe PMC / MEDLINE",
    }


def search_europe_pmc(query: str) -> list[dict]:
    params = urllib.parse.urlencode({
        "query": query,
        "format": "json",
        "resultType": "core",
        "pageSize": 100,
    })
    req = urllib.request.Request(
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params,
        headers={"User-Agent": "PushDoseEvidence/2.0 (+https://europepmc.org)"},
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        result = json.load(response)
    return result.get("resultList", {}).get("result", [])


def build_report(existing: dict, today: dt.date) -> dict:
    start = today - dt.timedelta(days=WINDOW_DAYS - 1)
    # Preserve each published issue and its article selections verbatim.
    # Only the current issue is regenerated (for a code change or manual rerun).
    old_reports = [r for r in existing.get("reports", [])
                   if r.get("date") != str(today) and r.get("screening_version", 0) >= 2]
    already_published = {
        str(v).lower()
        for r in old_reports
        for a in r.get("articles", [])
        for v in (a.get("pmid"), a.get("doi"))
        if v
    }
    checked = set()
    candidates = []
    failures = []
    fetched_records = 0

    for topic, terms in TOPIC_SEARCHES.items():
        query = (
            "(" + terms + ") AND "
            "(emergency OR critical care OR intensive care OR acute OR prehospital) AND "
            "(drug OR pharmacotherapy OR treatment OR medication OR randomized) AND "
            "(FIRST_PDATE:[" + str(start) + " TO " + str(today) + "] OR "
            "FIRST_IDATE:[" + str(start) + " TO " + str(today) + "]) AND SRC:MED"
        )
        try:
            records = search_europe_pmc(query)
        except Exception as exc:
            failures.append(topic + " (" + type(exc).__name__ + ")")
            continue
        fetched_records += len(records)
        for rec in records:
            key = str(rec.get("pmid") or rec.get("doi") or "")
            if not key or key in checked:
                continue
            checked.add(key)
            article = score_article(rec)
            if not article:
                continue
            if article["pmid"].lower() in already_published or (
                article["doi"] and article["doi"].lower() in already_published
            ):
                continue
            candidates.append(article)

    if len(failures) == len(TOPIC_SEARCHES):
        raise RuntimeError("All literature searches failed: previous report preserved.")

    candidates.sort(
        key=lambda a: (a["score"], a["date"], a["title"].casefold()),
        reverse=True,
    )
    # Separate direct medication decisions from other relevant EM research.
    # De-duplicate across both lanes before applying their independent caps.
    chosen = []
    secondary = []
    used = set()
    for a in candidates:
        keys = [str(x).lower() for x in (a["pmid"], a["doi"]) if x]
        if any(k in used for k in keys):
            continue
        lane = a.get("lane", "secondary")
        target, limit = (chosen, MAX_ARTICLES) if lane == "primary" else (secondary, MAX_SECONDARY)
        if len(target) >= limit:
            continue
        target.append(a)
        used.update(keys)
        if len(chosen) >= MAX_ARTICLES and len(secondary) >= MAX_SECONDARY:
            break

    note = (
        "Automated title/abstract screening (Europe PMC MEDLINE), seven-day "
        "rolling window, maximum 100 results per topic. No full-text review "
        "or verified numerical outcome extraction. "
        + ("Partial search failures: " + ", ".join(failures) + ". " if failures else "")
        + ("No new direct treatment-focused studies passed the screening threshold. " if not chosen else "")
        + (f"Showing {len(chosen)} treatment-focused and {len(secondary)} broader research items." )
    )
    report = {
        "date": str(today),
        "articles": chosen,
        "secondary_articles": secondary,
        "note": note.strip(),
        "records_returned": fetched_records,
        "records_unique": len(checked),
        "eligible_before_daily_cap": len(candidates),
        "searches_succeeded": len(TOPIC_SEARCHES) - len(failures),
        "searches_attempted": len(TOPIC_SEARCHES),
        "failed_topics": failures,
        "screening_version": 3,
    }
    return {"reports": sorted([report] + old_reports, key=lambda r: r["date"], reverse=True)}


def main() -> None:
    today = dt.datetime.now(LOCAL_TIME).date()
    data = json.loads(REPORTS.read_text(encoding="utf-8")) if REPORTS.exists() else {"reports": []}
    updated = build_report(data, today)
    # Atomic write: failed queries never erase yesterday's report.
    temporary = REPORTS.with_suffix(".tmp")
    temporary.write_text(json.dumps(updated, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary.replace(REPORTS)
    current = updated["reports"][0]
    print(
        f"{today}: screened {current['records_unique']} unique search results; "
        f"published {len(current['articles'])} primary and {len(current['secondary_articles'])} secondary; successful searches "
        f"{current['searches_succeeded']}/{current['searches_attempted']}."
    )


if __name__ == "__main__":
    main()
