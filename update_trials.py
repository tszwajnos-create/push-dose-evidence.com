"""Next Dose: cautious surveillance of upcoming acute-care drug trials.

ClinicalTrials.gov v2 provides registry records, NOT evidence of treatment efficacy.
No claims are made about future publications or results.
"""
from __future__ import annotations
import datetime as dt
import json
import pathlib
import re
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
OUTPUT = ROOT / "trials.json"
LOCAL_TIME = ZoneInfo("America/Chicago")
QUERY_TERMS = {
    "Resuscitation and shock": "(septic shock OR cardiac arrest OR resuscitation OR vasopressor)",
    "Emergency airway and sedation": "(rapid sequence intubation OR ketamine intubation OR emergency sedation OR acute agitation)",
    "Neurologic emergencies": "(status epilepticus OR acute ischemic stroke OR emergency migraine)",
    "Toxicology": "(overdose OR antidote OR poisoning OR opioid toxicity)",
    "Cardiology": "(atrial fibrillation rapid ventricular OR acute heart failure OR cardioversion)",
    "Emergency pharmacotherapy": "(diabetic ketoacidosis OR trauma hemorrhage OR emergency department analgesia)",
}
STATUSES = {
    "NOT_YET_RECRUITING",
    "RECRUITING",
    "ENROLLING_BY_INVITATION",
    "ACTIVE_NOT_RECRUITING",
}
ACUTE = re.compile(
    r"\b(?:emergency|acute|critically ill|critical care|intensive care|"
    r"resuscitat\w*|cardiac arrest|sepsis|septic|shock|intubat\w*|"
    r"trauma|hemorrhag\w*|haemorrhag\w*|status epilepticus|"
    r"seizure|overdose|poisoning|antidote|migraine|atrial fibrillation|"
    r"cardioversion|ketoacidosis|DKA|hypoglycemia|"
    r"acute pain|acute agitation|ischemic stroke|ischaemic stroke)\b", re.I
)
EXCLUDE_TITLE = re.compile(
    r"\b(?:chronic pain|postoperative|post-operative|perioperative|"
    r"elective surgery|rehabilitation|telemedicine|adherence|"
    r"disease management|remote monitoring|prevention of|"
    r"quality of life|community follow.up)\b", re.I
)
PHARM_INTERVENTIONS = {"DRUG", "BIOLOGICAL"}


def fetch_trials(term: str) -> list[dict]:
    params = urllib.parse.urlencode({
        "query.term": term,
        "format": "json",
        "pageSize": 100,
        "sort": "LastUpdatePostDate:desc",
        "filter.overallStatus": ",".join(sorted(STATUSES)),
    })
    request = urllib.request.Request(
        "https://clinicaltrials.gov/api/v2/studies?" + params,
        headers={"User-Agent": "PushDoseEvidence/NextDose (clinical trial surveillance)"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response).get("studies", [])


def normalize_study(study: dict, today: dt.date) -> dict | None:
    protocol = study.get("protocolSection") or {}
    id_mod = protocol.get("identificationModule") or {}
    status = protocol.get("statusModule") or {}
    design = protocol.get("designModule") or {}
    arms = protocol.get("armsInterventionsModule") or {}
    description = protocol.get("descriptionModule") or {}
    nct = str(id_mod.get("nctId") or "")
    title = str(id_mod.get("briefTitle") or "").strip()
    if not re.fullmatch(r"NCT\d{8}", nct) or not title or EXCLUDE_TITLE.search(title):
        return None
    if str(design.get("studyType") or "") != "INTERVENTIONAL":
        return None
    recruitment = str(status.get("overallStatus") or "")
    if recruitment not in STATUSES:
        return None
    interventions = [
        {"name": str(item.get("name", "")).strip(), "type": item.get("type", "")}
        for item in (arms.get("interventions") or [])
        if item.get("type") in PHARM_INTERVENTIONS and item.get("name")
    ]
    if not interventions:
        return None
    conditions = [str(s) for s in (protocol.get("conditionsModule") or {}).get("conditions", [])]
    short_text = " ".join([title] + conditions + [description.get("briefSummary") or ""][:1])
    if not ACUTE.search(short_text):
        return None
    # Do not infer that a published trial will result in a future article.
    primary = status.get("primaryCompletionDateStruct") or {}
    completion = status.get("completionDateStruct") or {}
    primary_date = str(primary.get("date") or "")
    completion_date = str(completion.get("date") or "")
    todaystr = str(today)
    if primary_date and primary_date < todaystr[:len(primary_date)] and recruitment not in {"RECRUITING", "NOT_YET_RECRUITING"}:
        # Keep recent or forthcoming trials preferentially; past estimated
        # completion dates are not evidence that results are published.
        pass
    enrollment = design.get("enrollmentInfo") or {}
    updated = (status.get("lastUpdatePostDateStruct") or {}).get("date", "")
    phases = design.get("phases") or []
    masks = (design.get("designInfo") or {}).get("maskingInfo") or {}
    score = 0
    score += 5 if re.search(r"\bemergency department|prehospital|acute\b", title, re.I) else 0
    score += 3 if any(x in phases for x in ("PHASE3", "PHASE4")) else 0
    score += 2 if design.get("designInfo", {}).get("allocation") == "RANDOMIZED" else 0
    score += 2 if "versus" in title.lower() or re.search(r"\bvs\.?\b", title.lower()) else 0
    score += 1 if recruitment == "RECRUITING" else 0
    return {
        "nct_id": nct,
        "title": title,
        "status": recruitment,
        "phase": phases,
        "enrollment": enrollment.get("count"),
        "enrollment_type": enrollment.get("type", ""),
        "interventions": interventions[:6],
        "conditions": conditions[:6],
        "primary_completion_date": primary_date,
        "primary_completion_date_type": primary.get("type", ""),
        "completion_date": completion_date,
        "completion_date_type": completion.get("type", ""),
        "last_update_posted": updated,
        "allocation": (design.get("designInfo") or {}).get("allocation", ""),
        "masking": masks.get("masking", ""),
        "url": "https://clinicaltrials.gov/study/" + nct,
        "score": score,
        "basis": "Registry metadata only. Not peer-reviewed evidence or a publication forecast.",
    }


def build(today: dt.date) -> dict:
    seen = set()
    studies = []
    failures = []
    total_returned = 0
    for topic, query in QUERY_TERMS.items():
        try:
            results = fetch_trials(query)
        except Exception as e:
            failures.append(topic + " (" + type(e).__name__ + ")")
            continue
        total_returned += len(results)
        for item in results:
            record = normalize_study(item, today)
            if record is None or record["nct_id"] in seen:
                continue
            seen.add(record["nct_id"])
            record["topic"] = topic
            studies.append(record)
    if len(failures) == len(QUERY_TERMS):
        raise RuntimeError("All ClinicalTrials.gov searches failed; preserve previous snapshot")
    studies.sort(key=lambda t: (t["score"], t["last_update_posted"], t["nct_id"]), reverse=True)
    return {
        "as_of": str(today),
        "source": "ClinicalTrials.gov API v2",
        "source_url": "https://clinicaltrials.gov/",
        "screening_method": "Automated, conservative registry metadata triage. Not a systematic search.",
        "attempted_queries": len(QUERY_TERMS),
        "successful_queries": len(QUERY_TERMS) - len(failures),
        "failed_queries": failures,
        "records_returned": total_returned,
        "studies": studies[:12],
        "note": "Trial registration does not establish efficacy, safety, completion, results availability, or future publication. Dates may be estimates and can change. Verify the source registry.",
    }


def main() -> None:
    now = dt.datetime.now(LOCAL_TIME).date()
    result = build(now)
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(OUTPUT)
    print(f"Next Dose: {len(result['studies'])} trials selected; "
          f"queries {result['successful_queries']}/{result['attempted_queries']} succeeded.")


if __name__ == "__main__":
    main()
