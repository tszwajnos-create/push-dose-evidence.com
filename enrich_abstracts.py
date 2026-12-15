"""Enrich selected articles with full indexed abstracts via Europe PMC MEDLINE.

Free, no API token required. A failed request preserves the existing article.
The retrieved abstract is source text, NOT an AI-generated appraisal.
"""
from __future__ import annotations
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
REPORTS = ROOT / "reports.json"
HISTORY = ROOT / "data" / "historical.json"
BATCH = 20
MAX_ABSTRACT = 10000


def candidate_articles(data: dict, historical: dict) -> dict[str, list[dict]]:
    byid: dict[str, list[dict]] = {}
    for r in data.get("reports", []):
        for a in r.get("articles", []):
            pmid = str(a.get("pmid") or "")
            if pmid.isdigit() and (len(a.get("abstract", "")) < 2500 or a.get("abstract_truncated")):
                byid.setdefault(pmid, []).append(a)
    for day in historical.get("days", []):
        for a in day.get("articles", []):
            pmid = str(a.get("pmid") or "")
            if pmid.isdigit() and (len(a.get("abstract", "")) < 2500 or a.get("abstract_truncated")):
                byid.setdefault(pmid, []).append(a)
    return byid


def retrieve(pmids: list[str]) -> dict[str, str]:
    if not pmids:
        return {}
    if len(pmids) > BATCH or any(not x.isdigit() for x in pmids):
        raise ValueError("Expected at most 20 numeric PubMed IDs")
    search = "(" + " OR ".join("EXT_ID:" + x for x in pmids) + ") AND SRC:MED"
    params = urllib.parse.urlencode({"query": search, "format": "json", "resultType": "core", "pageSize": 100})
    req = urllib.request.Request(
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params,
        headers={"User-Agent": "PushDoseEvidence-abstract-enrichment/1.0"},
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        payload = json.load(response)
    abstracts = {}
    allowed = set(pmids)
    for record in payload.get("resultList", {}).get("result", []):
        pmid = str(record.get("pmid") or "")
        abstract = str(record.get("abstractText") or "")
        if pmid in allowed and len(abstract) > 100:
            abstract = re.sub(r"<[^>]+>", " ", abstract)
            abstract = re.sub(r"\s+", " ", abstract).strip()
            abstracts[pmid] = abstract[:MAX_ABSTRACT]
    return abstracts


def enrich(reports: dict, historical: dict, get_batch=retrieve) -> tuple[int, int]:
    matches = candidate_articles(reports, historical)
    updated, failures = 0, 0
    keys = list(matches)
    for i in range(0, len(keys), BATCH):
        pmids = keys[i:i+BATCH]
        try:
            found = get_batch(pmids)
        except (OSError, ValueError, TimeoutError) as exc:
            failures += 1
            print("Abstract batch skipped: " + type(exc).__name__, flush=True)
            continue
        for pmid, abstract in found.items():
            for article in matches.get(pmid, []):
                original = article.get("abstract", "")
                if len(abstract) > len(original) and abstract.startswith(original[:min(75, len(original))]):
                    article["abstract"] = abstract
                    article["abstract_truncated"] = len(abstract) >= MAX_ABSTRACT
                    article["abstract_source_detail"] = "Full indexed abstract fetched from Europe PMC MEDLINE"
                    updated += 1
                elif len(abstract) > len(original) and len(original) <= 780:
                    # Historical excerpts can begin with a structured heading
                    # that is absent in a publisher's re-indexed abstract.
                    article["abstract"] = abstract
                    article["abstract_truncated"] = len(abstract) >= MAX_ABSTRACT
                    article["abstract_source_detail"] = "Full indexed abstract fetched from Europe PMC MEDLINE"
                    updated += 1
        time.sleep(0.1)
    return updated, failures


def _save(path: pathlib.Path, data: dict) -> None:
    temporary = path.with_suffix(".enrich.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    temporary.replace(path)


def main() -> None:
    reports = json.loads(REPORTS.read_text(encoding="utf8"))
    historical = json.loads(HISTORY.read_text(encoding="utf8")) if HISTORY.exists() else {}
    count, errors = enrich(reports, historical)
    if count:
        _save(REPORTS, reports)
        if HISTORY.exists():
            _save(HISTORY, historical)
    print(f"Full abstract enrichment: {count} article records expanded; {errors} unavailable batches.")


if __name__ == "__main__":
    main()
