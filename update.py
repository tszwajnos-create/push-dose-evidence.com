"""Push Dose Evidence: transparent PubMed and Europe PMC surveillance.

Automated discovery only. This script never invents numerical outcomes or claims
that abstracts have been independently appraised.
"""
from __future__ import annotations

import datetime as dt
import calendar
from concurrent.futures import ThreadPoolExecutor
import time
import threading
import urllib.error
import xml.etree.ElementTree as ET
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
    "Infectious disease": "sepsis OR septic shock OR antibiotic OR antimicrobial OR influenza OR antiviral OR oseltamivir",
    "Trauma": "trauma OR hemorrhage OR haemorrhage OR anticoagulation reversal",
    "Sedation & RSI": "intubation OR induction OR sedation OR analgesia",
    "Endocrine": "ketoacidosis OR hypoglycemia OR hyperkalemia OR hyperkalaemia OR diabetic emergency",
    "Medication safety": "medication safety OR emergency pharmacist OR medication error",
    "Pediatrics": "pediatric emergency OR paediatric emergency OR pediatric resuscitation OR paediatric resuscitation",
    "Anticoagulation and reversal": "anticoagulation OR anticoagulant reversal OR intracerebral hemorrhage OR intracranial haemorrhage",
    "Push-dose vasopressors": "push-dose OR bolus vasopressor OR peri-intubation vasopressor",
    "Magnesium": "magnesium AND (migraine OR atrial fibrillation OR rapid ventricular response OR metoprolol OR diltiazem)",
    "Analgesia": "acute pain OR analgesia OR opioid OR fentanyl",
    "Metabolic emergencies": "hyperkalemia OR hyperkalaemia OR ketoacidosis OR hypoglycemia",
    "Psychiatry": "acute agitation OR psychiatric emergency",
}

PHARM_TITLE = re.compile(
    r"\b(?:pharmacotherap\w*|pharmacolog\w*|drug\w*|medication\w*|"
    r"antibiotic\w*|antimicrobial\w*|anticoagula\w*|antiplatelet\w*|antiviral\w*|"
    r"thromboly\w*|vasopressor\w*|analgesi\w*|sedati\w*|opioid\w*|"
    r"antidote\w*|insulin|glucagon|thiamine|magnesium|epinephrine|"
    r"adrenaline|norepinephrine|noradrenaline|phenylephrine|vasopressin|"
    r"ketamine|etomidate|propofol|remimazolam|midazolam|fentanyl|morphine|"
    r"hydromorphone|buprenorphine|naloxone|flumazenil|rocuronium|"
    r"oseltamivir|baloxavir|salbutamol|albuterol|dextrose|hydrocortisone|dexamethasone|methylprednisolone|calcium gluconate|calcium chloride|sodium bicarbonate|levetiracetam|valproate|lacosamide|nicardipine|clevidipine|labetalol|droperidol|haloperidol|olanzapine|ceftriaxone|acyclovir|fomepizole|acetylcysteine|sugammadex|isoflurane|"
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
    r"diabetic ketoacidosis|ketoacidosis|DKA|hypoglycemia|hyperkalemia|hyperkalaemia|intracerebral hemorrhage|"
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
    r"comorbidity ind\w*|metabolic score|risk tool|risk prediction|diagnostic accuracy|"
    r"biomarker\w*|machine learning|screening program|"
    r"quality improvement|workflow|patient engagement|"
    r"utilization pattern|prescribing trend|secular trend|"
    r"survey|implementation process|administrative|hospital.to.home)\b", re.I
)
NON_DRUG_INTERVENTION = re.compile(
    r"\b(?:reflexology|acupuncture|acupressure|massage therapy|manual therapy|"
    r"physical therapy|exercise training|drug.coated balloon|urethral dilation|"
    r"reperfusion treatment quality|spatiotemporal computing|rationale and design|"
    r"trial protocol|oxygen therapy during mechanical ventilation)\b", re.I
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
    if re.search(r"\b(?:nursing students?|medical students?|pharmacy students?|game.based learning|knowledge retention)\b", title, re.I):
        return "secondary", "Training and education study."
    if NON_DRUG_INTERVENTION.search(title) or (re.search(r"\b(?:guide catheter|balloon catheter|thrombectomy device)\b", title, re.I) and not STRONG_DRUG.search(title)):
        return "secondary", "Non-drug intervention, device/procedure, study protocol or supportive-care overview."
    if NON_THERAPEUTIC.search(title):
        return "secondary", "Care delivery, measurement, medication process, or non-treatment research."
    if NON_ED_PROCEDURE.search(title):
        return "secondary", "Primarily elective/perioperative rather than acute EM care."
    abstract = clean(article.get("abstract"))
    if not (PHARM_TITLE.search(title) or (THERAPY_TITLE.search(title) and PHARM_TITLE.search(abstract))):
        return "secondary", "No clearly named therapeutic agent or actionable drug class in the title."
    if not TREATMENT_QUESTION.search(title) and not any(x in design.lower() for x in ("randomized trial", "guideline", "meta-analysis")):
        return "secondary", "No direct acute medication treatment/dosing question evident from the title."
    return "primary", "Direct acute medication treatment, dosing, safety or intervention comparison to consider."

CHILDREN = re.compile(r"\b(?:pediatric|paediatric|child(?:ren)?|infant|neonat\w*|adolescent)\b", re.I)
HTML_TAGS = re.compile(r"<[^>]*>")
WS = re.compile(r"\s+")


def clean(value: object) -> str:
    return WS.sub(" ", html.unescape(HTML_TAGS.sub(" ", str(value or "")))).strip()


def determine_design(title: str, types: str) -> tuple[str, int, int]:
    combined = (title + " " + types).lower()
    if "meta-analysis" in combined or "systematic review" in combined:
        return "Systematic review / meta-analysis", 13, 16
    if re.search(r"\b(?:randomized|randomised)\b", combined) and "trial" in combined:
        return "Randomized trial", 15, 20
    if re.search(r"\b(?:cohort|observational|case.control|registry|propensity|retrospective)\b", combined):
        return "Observational study", 10, 11
    if "guideline" in combined or "consensus statement" in combined:
        return "Guideline / consensus", 12, 16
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
        ("Endocrine", r"\b(?:ketoacidosis|DKA|hypoglycemi\w*|hyperkalemia|hyperkalaemia|insulin)\b"),
        ("Neurology", r"\b(?:stroke|seizure|epilepticus|migraine|thromboly\w*|tenecteplase|alteplase)\b"),
        ("Trauma", r"\b(?:trauma|hemorrhag\w*|haemorrhag\w*|massive transfusion|prothrombin complex)\b"),
        ("Infectious disease", r"\b(?:sepsis|septic|influenza|oseltamivir|antibiotic\w*|antimicrobial\w*|infection\w*|cefepime|vancomycin)\b"),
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
    if LOW_VALUE_TYPES.search(types) or "book chapter" in types:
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
    if not ed_title and not (title_med and ED_CONTEXT.search(abstract[:900]) and TREATMENT_QUESTION.search(title)):
        return None
    ed = 30 if ed_title else 23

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
    if score < 60:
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
    lane, lane_reason = editorial_lane({"title": title, "design": design, "abstract": abstract})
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
        "authors": clean(record.get("authorString")),
        "journal": journal,
        "date": publication_date,
        "topic": classify_topic(title, abstract),
        "score": score,
        "score_details": parts,
        "score_version": 2,
        "design": design,
        "review_status": "Automated title/abstract screen only",
        "source": record.get("_source", "Europe PMC / MEDLINE"),
    }


# Journal-specific surveillance through PubMed, not a claim of visiting
# publisher sites. Multiple journal batches prevent a prolific title from
# filling a single shared result page.
JOURNALS = (
    "N Engl J Med", "JAMA", "Lancet", "BMJ", "JAMA Intern Med",
    "Ann Emerg Med", "Acad Emerg Med", "Am J Emerg Med", "Emerg Med J",
    "J Emerg Med", "CJEM", "Resuscitation", "Crit Care", "Crit Care Med",
    "Intensive Care Med", "Am J Respir Crit Care Med", "Chest",
    "J Intensive Care", "J Crit Care", "Lancet Respir Med", "JAMA Netw Open",
    "Clin Toxicol (Phila)", "J Med Toxicol", "Ann Pharmacother",
    "Pharmacotherapy", "Am J Health Syst Pharm", "J Am Coll Clin Pharm",
    "J Clin Pharm Ther", "J Am Coll Cardiol", "Circulation", "Heart Rhythm",
    "Eur Heart J", "Stroke", "Neurology", "JAMA Neurol", "Lancet Neurol",
    "Clin Infect Dis", "Lancet Infect Dis", "Antimicrob Agents Chemother",
    "Anesthesiology", "Anesth Analg", "Br J Anaesth", "J Trauma Acute Care Surg",
    "Pediatr Emerg Care", "Pediatrics", "JAMA Pediatr", "Diabetes Care",
    "Headache", "Cephalalgia", "Ann Intensive Care",
)
# These are page/batch sizes, not limits on the number screened.
EPMC_PAGE_SIZE = 100
PUBMED_BATCH_SIZE = 150
PUBMED_UID_LIMIT = 10000  # NCBI ESearch limit per query, not a local screening cap.
_REQUEST_LOCK = threading.Lock()
_LAST_REQUEST: dict[str, float] = {}
_MIN_INTERVAL = {"eutils.ncbi.nlm.nih.gov": 0.36, "www.ebi.ac.uk": 0.8}
ED_TERMS = "emergency OR critical care OR intensive care OR acute OR prehospital OR critically ill"
MED_TERMS = ("drug OR pharmacotherapy OR treatment OR medication OR randomized OR randomised "
             "OR therapy OR guideline OR dosing OR vasopressor OR antiviral OR anticoagulant")


class SearchResults(list):
    """List-compatible search result with explicit completeness accounting."""

    def __init__(self, rows=(), *, matched=None, pages=0, issues=()):
        super().__init__(rows)
        self.matched = matched
        self.pages = pages
        self.issues = list(issues)


def error_detail(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code} {exc.reason}"
    if isinstance(exc, urllib.error.URLError):
        return "Connection error: " + str(exc.reason)[:180]
    return type(exc).__name__ + ": " + str(exc)[:180]


def throttle(url: str) -> None:
    host = urllib.parse.urlsplit(url).hostname or ""
    interval = _MIN_INTERVAL.get(host, 0)
    # Share spacing across parallel Europe PMC workers and retry attempts.
    with _REQUEST_LOCK:
        remaining = _LAST_REQUEST.get(host, 0) + interval - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        _LAST_REQUEST[host] = time.monotonic()


def request_bytes(url: str) -> bytes:
    """Retry each individual page without repeating pages already retrieved."""
    request = urllib.request.Request(url, headers={"User-Agent": "PushDoseEvidence/5.0"})
    for attempt in range(3):
        throttle(url)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.read()
        except (OSError, TimeoutError) as exc:
            if attempt == 2:
                raise
            delay = 1 + 2 * attempt
            if isinstance(exc, urllib.error.HTTPError):
                retry_after = (exc.headers or {}).get("Retry-After", "")
                if str(retry_after).isdigit():
                    # Honor an explicit server cooldown rather than retrying
                    # early. If excessive, mark the query incomplete.
                    if int(retry_after) > 120:
                        raise
                    delay = max(delay, int(retry_after))
            time.sleep(delay)
    raise RuntimeError("Request failed")


def search_europe_pmc(query: str) -> SearchResults:
    endpoint = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
    cursor, cursors = "*", set()
    rows, seen_ids, issues = [], set(), []
    matched, pages = None, 0
    while True:
        cursors.add(cursor)
        params = urllib.parse.urlencode({
            "query": query, "format": "json", "resultType": "core",
            "pageSize": EPMC_PAGE_SIZE, "cursorMark": cursor,
        })
        try:
            data = json.loads(request_bytes(endpoint + params))
            hit_count = int(data["hitCount"])
            if hit_count < 0:
                raise ValueError("Negative Europe PMC hit count")
            result_list = data.get("resultList")
            if not isinstance(result_list, dict):
                raise ValueError("Europe PMC response did not contain search results")
            batch = result_list.get("result", [])
            if not isinstance(batch, list):
                raise ValueError("Europe PMC results page was malformed")
        except Exception as exc:
            issues.append(f"Page {pages + 1}: {error_detail(exc)}")
            break
        pages += 1
        if matched is None:
            matched = hit_count
        elif matched != hit_count:
            if not any("hit count changed" in issue for issue in issues):
                issues.append(f"Europe PMC hit count changed during pagination ({matched} to {hit_count})")
            matched = max(matched, hit_count)
        for record in batch:
            key = str(record.get("pmid") or record.get("id") or record.get("doi") or "")
            if key and key not in seen_ids:
                seen_ids.add(key)
                rows.append(record)
            elif not key:
                issues.append(f"Page {pages}: returned record without a usable identifier")
        if len(rows) >= matched:
            break
        next_cursor = data.get("nextCursorMark")
        if not batch or not next_cursor or next_cursor in cursors:
            issues.append(f"Pagination stopped at {len(rows)} of {matched} records (empty page or stalled cursor)")
            break
        cursor = next_cursor
    if matched is not None and len(rows) != matched:
        issues.append(f"Retrieved {len(rows)} of {matched} reported matches")
    return SearchResults(rows, matched=matched, pages=pages, issues=issues)


def pubmed_date(node: ET.Element | None) -> str:
    if node is None:
        return ""
    year, month, day = (node.findtext(x, "") for x in ("Year", "Month", "Day"))
    if not year.isdigit():
        return ""
    try:
        m = int(month) if month.isdigit() else list(calendar.month_abbr).index(month[:3].title())
        return dt.date(int(year), m, int(day)).isoformat() if day.isdigit() else f"{year}-{m:02d}"
    except (ValueError, TypeError):
        return year


def parse_pubmed(raw: bytes) -> list[dict]:
    root = ET.fromstring(raw)
    if root.tag != "PubmedArticleSet":
        raise ValueError("Unexpected PubMed XML response")
    out = []
    for node in root.findall("PubmedArticle"):
        cite = node.find("MedlineCitation")
        if cite is None:
            continue
        article = cite.find("Article")
        if article is None:
            continue
        title_node = article.find("ArticleTitle")
        title = "".join(title_node.itertext()) if title_node is not None else ""
        abstract = " ".join(
            ((x.get("Label") + ": ") if x.get("Label") else "") + "".join(x.itertext())
            for x in article.findall("Abstract/AbstractText")
        )
        ids = {x.get("IdType"): x.text for x in node.findall("PubmedData/ArticleIdList/ArticleId")}
        electronic = pubmed_date(article.find("ArticleDate[@DateType='Electronic']"))
        issue_date = pubmed_date(article.find("Journal/JournalIssue/PubDate"))
        pmcid = ids.get("pmc") or ""
        out.append({
            "pmid": cite.findtext("PMID", ""), "doi": ids.get("doi") or "",
            "pmcid": pmcid, "title": title, "abstractText": abstract,
            "journalTitle": article.findtext("Journal/Title", ""),
            "authorString": ", ".join(
                a.findtext("CollectiveName") or " ".join(filter(None, [a.findtext("LastName"), a.findtext("Initials")]))
                for a in article.findall("AuthorList/Author")
            ),
            "firstPublicationDate": electronic or issue_date,
            "pubTypeList": {"pubType": [x.text or "" for x in article.findall("PublicationTypeList/PublicationType")]},
            "_source": "PubMed / NCBI",
        })
    # EFetch can return book records alongside journal articles. Account for
    # their identifiers even though books are excluded from article triage.
    for node in root.findall("PubmedBookArticle"):
        doc = node.find("BookDocument")
        if doc is None:
            continue
        title_node = doc.find("ArticleTitle")
        if title_node is None:
            title_node = doc.find("Book/BookTitle")
        ids = {x.get("IdType"): x.text for x in node.findall(".//ArticleIdList/ArticleId")}
        out.append({
            "pmid": doc.findtext("PMID", ""), "doi": ids.get("doi") or "",
            "title": "".join(title_node.itertext()) if title_node is not None else "",
            "abstractText": "", "journalTitle": doc.findtext("Book/BookTitle", ""),
            "firstPublicationDate": pubmed_date(doc.find("Book/PubDate")),
            "pubTypeList": {"pubType": ["Book Chapter"]},
            "_source": "PubMed / NCBI",
        })
    return out


PUBMED_DATE_RANGE = re.compile(
    r'\("(?P<start>\d{4}/\d{2}/\d{2})"\[(?P<field>dp|edat|epdat|crdt)\]\s*:\s*"(?P<end>\d{4}/\d{2}/\d{2})"\[(?P=field)\]\)'
)


def split_pubmed_query(query: str) -> list[str]:
    """Split an oversized PubMed date query into disjoint inclusive ranges."""
    match = PUBMED_DATE_RANGE.search(query)
    if not match:
        return []
    start = dt.date.fromisoformat(match["start"].replace("/", "-"))
    end = dt.date.fromisoformat(match["end"].replace("/", "-"))
    if start >= end:
        return []
    midpoint = start + (end - start) // 2
    def sub(first, last):
        a, b = first.strftime("%Y/%m/%d"), last.strftime("%Y/%m/%d")
        field = match["field"]
        return query[:match.start()] + f'("{a}"[{field}] : "{b}"[{field}])' + query[match.end():]
    return [sub(start, midpoint), sub(midpoint + dt.timedelta(days=1), end)]


def search_pubmed(query: str) -> SearchResults:
    endpoint = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    base = {"db": "pubmed", "tool": "pushdoseevidence"}
    params = urllib.parse.urlencode({**base, "term": query, "retmode": "json",
                                    "retmax": PUBMED_UID_LIMIT, "sort": "pub date"})
    try:
        result = json.loads(request_bytes(endpoint + "esearch.fcgi?" + params)).get("esearchresult")
        if not isinstance(result, dict) or "idlist" not in result or result.get("ERROR") or result.get("errorlist", {}).get("fieldsnotfound"):
            raise ValueError("PubMed search response was incomplete")
        matched = int(result["count"])
        ids = list(dict.fromkeys(str(uid) for uid in result["idlist"]))
        if matched < 0 or any(not uid.isdigit() for uid in ids):
            raise ValueError("PubMed returned invalid count or identifiers")
    except Exception as exc:
        return SearchResults(issues=["ESearch: " + error_detail(exc)])

    pages = 1  # ESearch request; each metadata batch counted separately.
    issues = []
    if matched > PUBMED_UID_LIMIT:
        subqueries = split_pubmed_query(query)
        if subqueries:
            parts = [search_pubmed(q) for q in subqueries]
            records = {}
            for part in parts:
                pages += part.pages
                issues.extend(part.issues)
                for rec in part:
                    records[str(rec["pmid"])] = rec
            # Counts may change during retrieval, or records may span date
            # fields. Compare deduplicated records to the parent count.
            if len(records) != matched:
                issues.append(f"Split query retrieved {len(records)} unique records of {matched} parent matches")
            return SearchResults(records.values(), matched=matched, pages=pages, issues=issues)
        issues.append(f"NCBI returned {matched} matches, beyond its {PUBMED_UID_LIMIT} UID ceiling; date query could not be split further")

    if len(ids) != min(matched, PUBMED_UID_LIMIT):
        issues.append(f"ESearch returned {len(ids)} unique identifiers of {matched} reported matches")

    rows = []
    for offset in range(0, len(ids), PUBMED_BATCH_SIZE):
        batch = ids[offset:offset + PUBMED_BATCH_SIZE]
        params = urllib.parse.urlencode({**base, "id": ",".join(batch), "retmode": "xml"})
        try:
            found = parse_pubmed(request_bytes(endpoint + "efetch.fcgi?" + params))
        except Exception as exc:
            issues.append(f"EFetch batch {offset // PUBMED_BATCH_SIZE + 1}: {error_detail(exc)}")
            # Keep batches already collected and attempt remaining batches.
            continue
        pages += 1
        expected = set(batch)
        received = {str(rec["pmid"]): rec for rec in found if str(rec["pmid"]) in expected}
        rows.extend(received.values())
        if len(received) != len(expected):
            issues.append(f"EFetch batch {offset // PUBMED_BATCH_SIZE + 1}: returned {len(received)} of {len(expected)} requested records")
    if len(rows) != matched:
        issues.append(f"Retrieved {len(rows)} of {matched} reported matches")
    return SearchResults(rows, matched=matched, pages=pages, issues=issues)


def search_plan(start: dt.date, today: dt.date, include_pubmed: bool) -> tuple[list, list]:
    europe, pubmed = [], []
    for field in ("FIRST_PDATE", "FIRST_IDATE"):
        date = f"{field}:[{start} TO {today}]"
        for topic, terms in TOPIC_SEARCHES.items():
            europe.append((f"Europe PMC/{field}/{topic}", f"({terms}) AND ({ED_TERMS}) AND ({MED_TERMS}) AND {date} AND SRC:MED"))
    if include_pubmed:
        topics = " OR ".join("(" + terms + ")" for terms in TOPIC_SEARCHES.values())
        for field in ("dp", "edat", "epdat", "crdt"):
            a, b = start.strftime("%Y/%m/%d"), today.strftime("%Y/%m/%d")
            date = f'("{a}"[{field}] : "{b}"[{field}])'
            query = f"({topics}) AND ({ED_TERMS}) AND ({MED_TERMS}) AND {date}"
            pubmed.append((f"PubMed/{field}/all topics", query))
            if field in {"epdat", "crdt"}:
                continue
            for i in range(0, len(JOURNALS), 10):
                group = JOURNALS[i:i+10]
                journals = " OR ".join(f'"{journal}"[jour]' for journal in group)
                pubmed.append((f"PubMed/{field}/journals {i+1}-{i+len(group)}", f"({journals}) AND ({ED_TERMS}) AND ({MED_TERMS}) AND {date}"))
    return europe, pubmed


def article_keys(article: dict) -> set[str]:
    keys = set()
    pmid = str(article.get("pmid") or "").strip()
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", str(article.get("doi") or "").strip(), flags=re.I).casefold()
    title = re.sub(r"[^\w]+", " ", clean(article.get("title")).casefold()).strip()
    if pmid: keys.add("pmid:" + pmid)
    if doi: keys.add("doi:" + doi)
    if title: keys.add("title:" + title)
    return keys


def build_report(existing: dict, today: dt.date, include_pubmed: bool = False) -> dict:
    start = today - dt.timedelta(days=WINDOW_DAYS - 1)
    old_reports = [r for r in existing.get("reports", []) if r.get("date") != str(today)]
    prior_today = next((r for r in existing.get("reports", []) if r.get("date") == str(today)), None)
    def prior_ids(field):
        return {
            key for report in old_reports for a in report.get(field, [])
            for key in article_keys(a)
        }
    prior_primary = prior_ids("articles")
    prior_secondary = prior_ids("secondary_articles")
    # Include backfilled issues in the duplicate ledger without copying them into daily reports.
    history = HERE / "data/historical.json"
    if history.exists() and include_pubmed:
        for day in json.loads(history.read_text(encoding="utf-8"))["days"]:
            if day["date"] >= str(today):
                continue
            for field, ledger in (("articles", prior_primary), ("secondary_articles", prior_secondary)):
                for item in day.get(field, []):
                    ledger.update(article_keys(item))
    records = {}
    failures, counts, details = [], {}, {}
    successful = 0
    fetched_records = 0
    duplicate_records = 0
    europe, pubmed = search_plan(start, today, include_pubmed)

    def fetch(job, fn):
        name, query = job
        try:
            rows = fn(query)
            # Europe PMC can reject complex Solr queries under load. Retry
            # failed first pages with a shorter, broader query. Clinical
            # relevance is still assessed by the local screening rules.
            if (name.startswith("Europe PMC/") and not rows
                    and getattr(rows, "issues", None)):
                suffix = f" AND ({ED_TERMS}) AND ({MED_TERMS})"
                if suffix in query:
                    simpler = query.replace(suffix, "", 1)
                    recovered = fn(simpler)
                    if not getattr(recovered, "issues", []):
                        print(f"{name}: recovered using broader query", flush=True)
                        rows = recovered
                    elif recovered:
                        rows = recovered
            return name, rows, ""
        except Exception as exc:
            return name, SearchResults(issues=[error_detail(exc)]), ""

    def consume(result):
        nonlocal successful, fetched_records, duplicate_records
        name, rows, error = result
        issues = list(getattr(rows, "issues", []))
        if error:
            issues.append(error)
        matched = getattr(rows, "matched", None)
        pages = getattr(rows, "pages", 0)
        if issues:
            failures.append(f"{name} ({'; '.join(issues)})")
            print(f"::warning::{name}: {'; '.join(issues)}", flush=True)
        else:
            successful += 1
        fetched_records += len(rows)
        counts[name] = len(rows)
        details[name] = {"matched": matched, "retrieved": len(rows), "pages": pages,
                         "status": "partial" if rows and issues else ("failed" if issues else "complete"),
                         "errors": issues}
        print(f"{name}: {len(rows)}/{matched if matched is not None else 'unknown'} records; {pages} requests; {details[name]['status']}", flush=True)
        for row in rows:
            key = str(row.get("pmid") or row.get("doi") or "").strip().casefold()
            if not key:
                continue
            if key in records:
                duplicate_records += 1
                old = records[key]
                # Keep the richest source excerpt; retain other source metadata.
                if len(clean(row.get("abstractText"))) > len(clean(old.get("abstractText"))):
                    records[key] = {**old, **{k: v for k, v in row.items() if v}}
                else:
                    records[key] = {**row, **{k: v for k, v in old.items() if v}}
            else:
                records[key] = row

    with ThreadPoolExecutor(max_workers=2) as pool:
        for result in pool.map(lambda job: fetch(job, search_europe_pmc), europe):
            consume(result)

    # NCBI queries are deliberately sequential for rate limiting. If three
    # consecutive requests fail after retries, record the skipped coverage.
    streak = 0
    for job in pubmed:
        if streak >= 3:
            failures.append(job[0] + " (skipped after repeated source failures)")
            details[job[0]] = {"matched": None, "retrieved": 0, "pages": 0,
                                "status": "skipped", "errors": ["Repeated source failures"]}
            continue
        result = fetch(job, search_pubmed)
        rows = result[1]
        streak = streak + 1 if getattr(rows, "issues", []) and not rows else 0
        consume(result)

    if not successful and not fetched_records:
        raise RuntimeError("All literature searches failed: previous report preserved.")

    def screen():
        candidates = []
        prior_duplicates, excluded = 0, 0
        for rec in records.values():
            article = score_article(rec)
            if not article:
                excluded += 1
                continue
            try:
                age = (today - dt.date.fromisoformat(article["date"])).days
            except (ValueError, TypeError):
                age = None
            if age is not None and age > 30:
                article["lane"] = "secondary"
                article["lane_reason"] = "Older publication retrieved in the indexing window; retained as a Second Look, not new research."
                article["late_indexed"] = True
            keys = article_keys(article)
            if keys & prior_primary or (article["lane"] == "secondary" and keys & prior_secondary):
                prior_duplicates += 1
                continue
            if keys & prior_secondary:
                article["lane_reason"] += " Previously listed as broader research; promoted after updated screening."
                article["previously_secondary"] = True
            candidates.append(article)
        return candidates, prior_duplicates, excluded

    candidates, prior_duplicates, excluded = screen()
    fallback = []
    if not any(x["lane"] == "primary" for x in candidates):
        # Verify a seemingly empty treatment issue with a broader second pass.
        for field in ("FIRST_PDATE", "FIRST_IDATE"):
            fallback.append((f"Europe PMC/{field}/broader verification", f"({ED_TERMS}) AND ({MED_TERMS}) AND {field}:[{start} TO {today}] AND SRC:MED"))
        for job in fallback:
            consume(fetch(job, search_europe_pmc))
        candidates, prior_duplicates, excluded = screen()

    candidates.sort(key=lambda a: (
        a["lane"] == "primary",
        a.get("date", "") >= str(start),
        a["score"], a["date"], a["title"].casefold()
    ), reverse=True)
    chosen, secondary, used = [], [], set()
    for article in candidates:
        keys = article_keys(article)
        if keys & used:
            continue
        target, limit = (chosen, MAX_ARTICLES) if article["lane"] == "primary" else (secondary, MAX_SECONDARY)
        if len(target) >= limit:
            continue
        target.append(article)
        used.update(keys)

    # On a same-day rerun, preserve studies previously published if partial
    # retrieval has missed them. Keep them in their respective editorial lanes.
    if prior_today:
        old_articles = {str(a.get("pmid")): a for a in prior_today.get("articles", []) + prior_today.get("secondary_articles", [])}
        for article in chosen + secondary:
            prior = old_articles.get(str(article.get("pmid")))
            if prior and prior.get("journal_club"):
                article["journal_club"] = prior["journal_club"]
        for target, field in ((chosen, "articles"), (secondary, "secondary_articles")):
            for article in prior_today.get(field, []):
                keys = article_keys(article)
                if not keys & used:
                    retained = dict(article)
                    lane, reason = editorial_lane(retained)
                    try:
                        older = (today - dt.date.fromisoformat(retained.get("date", ""))).days > 30
                    except (ValueError, TypeError):
                        older = False
                    if older:
                        lane, reason = "secondary", "Older publication retrieved in the indexing window; retained as a Second Look, not new research."
                        retained["late_indexed"] = True
                    if target is secondary or lane == "secondary":
                        retained.update(lane="secondary", lane_reason=reason)
                        secondary.append(retained)
                    else:
                        chosen.append(retained)
                    used.update(keys)

    incomplete = bool(failures)
    status = "Search incomplete" if incomplete else "Search completed"
    if not chosen and not incomplete:
        status = "No eligible treatment articles"
    sources = "Europe PMC and PubMed" if include_pubmed else "Europe PMC"
    note = (
        f"{status}. Automated title/abstract screening ({sources}); separate publication and indexing dates, seven-day window. "
        f"Retrieved {fetched_records} records; screened {len(records)} unique records; excluded {excluded}; "
        f"{duplicate_records} repeated source records and {prior_duplicates} previously featured records. "
        + (f"Search failures: {', '.join(failures)}. " if failures else "")
        + f"Pagination: {successful}/{len(europe) + len(pubmed) + len(fallback)} searches fully retrieved their reported matches; {sum(x['pages'] for x in details.values())} successful API requests. No fixed per-query article cap. "
        + (f"PubMed journal surveillance targets {len(JOURNALS)} indexed journals; not direct publisher-site searches. " if include_pubmed else "")
        + ("No new treatment-focused articles verified; this is not evidence of no publications. " if not chosen and incomplete else "")
        + f"Showing {len(chosen)} treatment-focused and {len(secondary)} broader research items. "
        "Scores are screening heuristics; numerical results are not independently verified."
    )
    report = {
        "date": str(today), "articles": chosen, "secondary_articles": secondary,
        "note": note, "search_status": status,
        "records_returned": fetched_records, "records_unique": len(records),
        "records_excluded": excluded, "duplicate_source_records": duplicate_records,
        "duplicate_previous_records": prior_duplicates,
        "eligible_before_daily_cap": len(candidates),
        "searches_succeeded": successful, "searches_attempted": len(europe) + len(pubmed) + len(fallback),
        "failed_topics": failures, "capped_searches": [], "source_counts": counts,
        "search_details": details, "screening_version": 7, "completed_at": dt.datetime.now(LOCAL_TIME).isoformat(),
    }
    return {**existing, "reports": sorted([report] + old_reports, key=lambda r: r["date"], reverse=True)}


def main() -> None:
    today = dt.datetime.now(LOCAL_TIME).date()
    data = json.loads(REPORTS.read_text(encoding="utf-8")) if REPORTS.exists() else {"reports": []}
    # Recover the most recent missed daily date in the rolling
    # window. These issues are explicitly marked as reconstructed, not
    # retroactively represented as originally published editions.
    recent = {r.get("date") for r in data.get("reports", [])}
    earliest = min(recent) if recent else str(today)
    missing = [today - dt.timedelta(days=i) for i in range(1, WINDOW_DAYS)
               if str(today - dt.timedelta(days=i)) not in recent
               and str(today - dt.timedelta(days=i)) > earliest]
    for day in sorted(missing[:1]):
        try:
            data = build_report(data, day, include_pubmed=True)
            recovered = next(r for r in data["reports"] if r["date"] == str(day))
            recovered["issue_type"] = "missed_run_recovery"
            recovered["reconstructed_at"] = dt.datetime.now(LOCAL_TIME).isoformat()
            recovered["note"] = "Recovered after a missed scheduled run. " + recovered["note"]
        except RuntimeError as exc:
            print(f"::warning::Could not recover {day}: {exc}")
    updated = build_report(data, today, include_pubmed=True)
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
