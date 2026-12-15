"""Reconstruct six calendar months of EM pharmacotherapy research from Europe PMC.

Retrospective issues are organized by FIRST ONLINE publication date, NOT by what
a reader actually saw on that historical day. No studies or outcomes are made up.
Uses page-limited, disclosed MEDLINE searching; it is not exhaustive.
"""
from __future__ import annotations
import datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from zoneinfo import ZoneInfo
import update

ROOT = pathlib.Path(__file__).resolve().parent
DEST = ROOT / "data" / "historical.json"
TZ = ZoneInfo("America/Chicago")
MAX_PAGES = 1
PAGE_SIZE = 300
PER_DAY = 6
OTHER_PER_DAY = 4
CATALOG_PER_DAY = 45

SEARCH = (
    "(emergency OR resuscitation OR intensive OR critical OR sepsis OR shock OR "
    "intubation OR analgesia OR stroke OR migraine OR overdose OR poisoning OR "
    "cardiac arrest OR trauma OR seizure OR atrial fibrillation OR ketoacidosis) "
    "AND (drug OR medication OR ketamine OR epinephrine OR antibiotic OR "
    "thrombolysis OR anticoagulation OR fentanyl OR insulin OR sedation OR "
    "vasopressor OR analgesia OR magnesium OR treatment OR dosing OR "
    "pharmacotherapy OR antidote) AND SRC:MED"
)


def shift_months(date: dt.date, months: int) -> dt.date:
    y = date.year + (date.month - 1 + months) // 12
    m = (date.month - 1 + months) % 12 + 1
    if m == 12:
        nextmonth = dt.date(y + 1, 1, 1)
    else:
        nextmonth = dt.date(y, m + 1, 1)
    lastday = (nextmonth - dt.timedelta(days=1)).day
    return dt.date(y, m, min(date.day, lastday))


def weeks(start: dt.date, end: dt.date):
    current = start
    while current <= end:
        stop = min(current + dt.timedelta(days=13), end)
        yield current, stop
        current = stop + dt.timedelta(days=1)


def query_week(start: dt.date, end: dt.date) -> tuple[list[dict], bool]:
    query = SEARCH + f" AND FIRST_PDATE:[{start} TO {end}]"
    cursor = "*"
    all_rows = []
    seen_cursors = set()
    limited = False
    for page in range(MAX_PAGES):
        params = urllib.parse.urlencode({
            "query": query,
            "format": "json",
            "resultType": "core",
            "pageSize": PAGE_SIZE,
            "cursorMark": cursor,
        })
        req = urllib.request.Request(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params,
            headers={"User-Agent": "PushDoseEvidence-historical-archive/1.0"},
        )
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    response = json.load(resp)
                break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                if attempt == 1:
                    raise
                time.sleep(1.2 * (attempt + 1))
        rows = response.get("resultList", {}).get("result", [])
        all_rows.extend(rows)
        if int(response.get("hitCount") or 0) > len(all_rows):
            limited = True
        nextcursor = response.get("nextCursorMark")
        if not nextcursor or nextcursor in seen_cursors or nextcursor == cursor or len(rows) < PAGE_SIZE:
            break
        seen_cursors.add(cursor)
        cursor = nextcursor
        if page == MAX_PAGES - 1:
            limited = True
        time.sleep(0.15)
    return all_rows, limited


def publication_day(rec: dict) -> str | None:
    value = str(rec.get("firstPublicationDate") or "")
    return value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else None


def study_type(rec: dict) -> str:
    pubtypes = rec.get("pubTypeList") or {}
    types = " ".join(pubtypes.get("pubType") or []).lower()
    title = update.clean(rec.get("title")).lower()
    combined = types + " " + title
    if "case report" in combined or "case series" in combined:
        return "Case report"
    if ("randomized" in combined or "randomised" in combined) and "trial" in combined:
        return "Randomized controlled trial"
    if "meta-analysis" in combined:
        return "Meta-analysis"
    if "systematic review" in combined:
        return "Systematic review"
    if "guideline" in combined or "consensus" in combined:
        return "Guideline / consensus"
    if any(w in combined for w in ("cohort", "observational", "case-control", "registry")):
        return "Observational study"
    if "clinical trial" in combined:
        return "Clinical trial (other)"
    if "review" in combined:
        return "Review (other)"
    return "Other research"


def catalog_entry(rec: dict) -> dict | None:
    title = update.clean(rec.get("title"))
    pmid = str(rec.get("pmid") or "")
    day = publication_day(rec)
    if not title or not day or not pmid.isdigit():
        return None
    # Broader discovery than the homepage, including case reports, while
    # retaining an acute-care medication focus.
    if not update.ED_TITLE.search(title) or not update.PHARM_TITLE.search(title):
        return None
    if update.OUTPATIENT_EXCLUDE.search(title):
        return None
    return {
        "pmid": pmid, "title": title, "date": day,
        "journal": update.clean(rec.get("journalTitle")),
        "topic": update.classify_topic(title, update.clean(rec.get("abstractText"))),
        "study_type": study_type(rec),
        "doi": str(rec.get("doi") or ""),
        "abstract": update.clean(rec.get("abstractText"))[:500],
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/",
    }


def select(weekly_records: list[dict], start: dt.date, end: dt.date) -> dict:
    by_day = defaultdict(lambda: {"primary": [], "secondary": [], "catalog": []})
    duplicates = set()
    for row in weekly_records:
        day = publication_day(row)
        if not day or not (str(start) <= day <= str(end)):
            continue
        pmid = str(row.get("pmid") or "")
        if not pmid or pmid in duplicates:
            continue
        duplicates.add(pmid)
        entry = catalog_entry(row)
        if entry:
            by_day[day]["catalog"].append(entry)
        score = update.score_article(row)
        if score:
            score["study_type"] = study_type(row)
            by_day[day]["primary" if score.get("lane") == "primary" else "secondary"].append(score)
    days = []
    catalog = []
    day = start
    while day <= end:
        key = str(day)
        group = by_day[key]
        primary = sorted(group["primary"], key=lambda x:(x["score"], x["title"]), reverse=True)[:PER_DAY]
        secondary = sorted(group["secondary"], key=lambda x:(x["score"], x["title"]), reverse=True)[:OTHER_PER_DAY]
        today_catalog = sorted(
            group["catalog"],
            key=lambda x:(
                x["study_type"] in {"Randomized controlled trial","Meta-analysis","Systematic review"},
                bool(update.TREATMENT_QUESTION.search(x["title"])),
                x["title"]
            ),
            reverse=True
        )[:CATALOG_PER_DAY]
        catalog.extend(today_catalog)
        days.append({
            "date": key,
            "issue_type": "retrospective_reconstruction",
            "articles": primary,
            "secondary_articles": secondary,
            "note": "Retrospectively reconstructed from indexed first-publication dates. Not a historical record of what appeared on the website that day. Screened automatically; completeness and outcomes unverified.",
            "screening_version": 3,
            "records_unique": len(group["catalog"]),
        })
        day += dt.timedelta(days=1)
    return {"days": days, "catalog": catalog, "unique_matched_records": len(duplicates)}


def build(today: dt.date) -> dict:
    start = shift_months(today, -6)
    end = today - dt.timedelta(days=1)  # Live daily report has its own issue.
    all_results = []
    errors = []
    limited_weeks = []
    # Search non-overlapping periods concurrently. Each request is bounded
    # and failures are reported with their exact date interval.
    windows = list(weeks(start, end))
    with ThreadPoolExecutor(max_workers=3) as workers:
        futures = {workers.submit(query_week, a, b): (a, b) for a, b in windows}
        for future in as_completed(futures):
            a, b = futures[future]
            try:
                result, limited = future.result()
                all_results.extend(result)
                if limited:
                    limited_weeks.append(str(a))
                print(f"{a} - {b}: {len(result)} records", flush=True)
            except Exception as exc:
                errors.append(str(a) + ": " + type(exc).__name__)
                print("Warning: " + errors[-1], flush=True)
    if len(errors) == len(windows):
        raise RuntimeError("Every historical query failed: not overwriting archive.")
    selected = select(all_results, start, end)
    if not selected['catalog'] and not any(day['articles'] for day in selected['days']):
        raise RuntimeError('No clinical studies were retrieved; preserving current archive.')
    return {
        "start": str(start),
        "end": str(end),
        "generated_on": str(today),
        "source": "Europe PMC / MEDLINE first-publication date",
        "search_note": "Six-calendar-month retrospective reconstruction. At most 300 detailed MEDLINE records per 14-day interval, ranked by Europe PMC relevance. Capped and failed intervals are reported; this is NOT an exhaustive literature search.",
        "failed_weeks": errors,
        "capped_weeks": limited_weeks,
        "total_rows": len(all_results),
        **selected,
    }


def main():
    today = dt.datetime.now(TZ).date()
    DEST.parent.mkdir(exist_ok=True, parents=True)
    result = build(today)
    temp = DEST.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(DEST)
    print(f"Stored {len(result['days'])} historical dates; "
          f"{len(result['catalog'])} searchable studies; "
          f"{sum(len(r['articles']) for r in result['days'])} selected treatment papers.",
          flush=True)


if __name__ == "__main__":
    main()
