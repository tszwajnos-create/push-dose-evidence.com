"""Independent publisher, safety and indexed publication-update checks."""
import datetime as dt
import email.utils
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from update import request_bytes, LOCAL_TIME, error_detail

FILE = Path("surveillance.json")
FEEDS = {
    "FDA drug recalls": "",
    "NEJM contents": "https://www.nejm.org/action/showFeed?jc=nejm&type=etoc&feed=rss",
}
NOTICE = {"RetractionIn": "Retracted", "ErratumIn": "Correction",
          "ExpressionOfConcernIn": "Expression of concern",
          "UpdateIn": "Updated", "RepublishedIn": "Republished"}
PATTERN = re.compile(r"emergency|resuscitat|stroke|shock|poison|sepsis|analges|critical care|anticoag|cardiac arrest|acute|intubat|vasopressor|overdose|infarction|hemorrhag|thrombo|arrhythmia|seizure|trauma|toxicolog|migraine|fibrillation|anaphyla|retraction|correction", re.I)


def parse_feed(raw, source):
    root = ET.fromstring(raw)
    items = root.findall(".//{*}item")
    if not items:
        raise ValueError("Empty or unrecognized feed")
    rows = {}
    for item in items:
        title = (item.findtext("{*}title") or "").strip()
        url = (item.findtext("{*}link") or "").strip()
        when = item.findtext("{*}pubDate") or item.findtext("{*}date") or ""
        if not title or urlsplit(url).scheme != 'https':
            continue
        try:
            date = dt.date.fromisoformat(when[:10])
        except ValueError:
            date = email.utils.parsedate_to_datetime(when).date() if when else None
        doi = re.search(r"10\.1056/[\w.-]+", url, re.I)
        rows[url] = dict(title=title, url=url, date=str(date) if date else "",
                         doi=doi.group().lower() if doi else "")
    if not rows:
        raise ValueError("No usable feed links")
    return {"checked": len(rows), "items": [a for a in rows.values()
            if source.startswith("FDA") or PATTERN.search(a["title"])]}


def notices(ids):
    seen, flags = set(), {}
    for start in range(0, len(ids), 120):
        batch = ids[start:start+120]
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id=" + ",".join(batch)
        root = ET.fromstring(request_bytes(url))
        for cite in root.findall("PubmedArticle/MedlineCitation"):
            key = cite.findtext("PMID")
            seen.add(key)
            for ref in cite.findall("CommentsCorrectionsList/CommentsCorrections"):
                kind = NOTICE.get(ref.get("RefType"))
                if kind:
                    flags.setdefault(key, []).append([kind, ref.findtext("PMID") or key])
            if cite.find(".//PublicationType[.='Retracted Publication']") is not None and not any(x[0]=="Retracted" for x in flags.get(key, [])):
                flags.setdefault(key, []).append(["Retracted", key])
    if not ids or set(ids) != seen:
        raise ValueError("Incomplete publication status response")
    return {"checked": len(seen), "flags": flags}


def recalls():
    today = dt.datetime.now(LOCAL_TIME).date()
    start = today - dt.timedelta(days=13)
    endpoint = "https://api.fda.gov/drug/enforcement.json?"
    query = f"search=report_date:[{start:%Y%m%d}+TO+{today:%Y%m%d}]&sort=report_date:desc&limit=100"
    response = json.loads(request_bytes(endpoint + query))
    count = response["meta"]["results"]["total"]
    rows = {}
    for entry in response["results"]:
        code = entry["recall_number"]
        if not re.fullmatch(r"[A-Za-z0-9-]+", code):
            continue
        rows[code] = dict(title=entry["product_description"][:220], code=code,
            url=endpoint+"search=recall_number:%22"+code+"%22",
            date=dt.datetime.strptime(entry["report_date"], "%Y%m%d").date().isoformat())
    return {"checked":len(response["results"]), "available":count, "items":list(rows.values())}


def refresh(outcome):
    state = json.loads(FILE.read_text()) if FILE.exists() else {}
    now = dt.datetime.now(LOCAL_TIME).isoformat(timespec="seconds")
    state.update(attempt=now, outcome=outcome)
    sources = state.setdefault("sources", {})
    def save():
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2))
        tmp.replace(FILE)
    save()
    ids = sorted({str(a['pmid']) for a in json.load(open("catalog.json"))["studies"] if str(a.get("pmid")).isdigit()})
    for name in [*FEEDS, "PubMed notices"]:
        try:
            if name.startswith("FDA"):
                result = recalls()
            elif name in FEEDS:
                result = parse_feed(request_bytes(FEEDS[name]),name)
            else:
                result = notices(ids)
            sources[name] = dict(result, asof=now, status="ok")
            print("VERIFY", name, result["checked"], len(result.get("items",result.get("flags",{}))))
        except Exception as exc:
            print("::warning::", name, error_detail(exc))
            sources.setdefault(name, {})["status"] = "unavailable"
        save()


if __name__ == "__main__":
    refresh(sys.argv[1])
