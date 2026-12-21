"""Render latest issue into static HTML as a no-JavaScript safety net.

JavaScript enhances the site with filters, graphics and historical navigation;
the publication itself should never show only 'Loading...' if it fails.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import math
import evidence_briefs
import pdf_repository

ROOT = pathlib.Path(__file__).resolve().parent
INDEX = ROOT / "index.html"
REPORTS = ROOT / "reports.json"
START = "<!-- STATIC_ISSUE_START -->"
END = "<!-- STATIC_ISSUE_END -->"


def escape(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def safe_link(article: dict) -> str:
    pmid = str(article.get("pmid") or "").strip()
    if pmid.isdigit():
        return "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/"
    return "https://europepmc.org/"


def older_evidence(article: dict, date: str) -> bool:
    import datetime as dt
    try:
        return (dt.date.fromisoformat(date) - dt.date.fromisoformat(str(article.get("date") or ""))).days > 30
    except (ValueError, TypeError):
        return False


def feature_order(articles: list, date: str) -> list:
    def key(a):
        low = older_evidence(a, date) or bool(re.search(r"reflexology|acupuncture|drug.coated balloon|urethral dilation|rationale and design|oxygen therapy during mechanical ventilation", str(a.get("title") or ""), re.I))
        return (not low, a.get("score") or 0, str(a.get("date") or ""))
    return sorted(articles, key=key, reverse=True)


def feature_map() -> dict:
    path = ROOT / "feature_figures.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def feature_graphic(article: dict, feature: dict, position: int) -> str:
    fig = feature.get("figure", {})
    rows = fig.get("rows", [])
    if not rows:
        return ""
    unit = escape(fig.get("unit"))
    def number(n):
        return escape(str(n) if not isinstance(n, float) else format(n, "g"))
    parts = ['<figure class="feature-graphic '+('feature-dark' if position == 0 else 'feature-light')+'">',
             '<div class="graphic-top"><span>Study results</span><span>'+escape(fig.get("basis") or "Abstract data")+'</span></div><h4>'+escape(fig.get("title"))+'</h4>']
    if fig.get("type") == "bars":
        maximum = fig["max"]
        if not maximum > 0 or any(not 0 <= r["value"] <= maximum for r in rows):
            return ""
        parts.append('<div class="feature-bars">')
        for r in rows:
            parts.append('<div class="feature-row"><div class="feature-row-label"><span>'+escape(r["label"])+'</span><strong>'+number(r["value"])+unit+'</strong></div><div class="feature-track"><i style="width:'+f'{r["value"]/maximum*100:.2f}'+'%"></i></div></div>')
        parts.append('</div><div class="feature-axis"><span>0'+unit+'</span><span>'+number(maximum)+unit+'</span></div>')
    elif fig.get("type") == "interval":
        if any(not 0 < r["low"] <= r["value"] <= r["high"] for r in rows):
            return ""
        lower = min(1, *(r["low"] for r in rows)) * .87
        upper = max(1, *(r["high"] for r in rows)) * 1.13
        scale = lambda v: (v-lower)/(upper-lower)*100
        parts.append('<div class="feature-intervals">')
        for r in rows:
            parts.append('<div class="feature-row"><div class="feature-row-label"><span>'+escape(r["label"])+'</span><strong>'+unit+' '+number(r["value"])+'</strong></div><div class="feature-interval-track"><i class="null-marker" style="left:'+f'{scale(1):.2f}'+'%"></i><i class="interval-range" style="left:'+f'{scale(r["low"]):.2f}'+'%;width:'+f'{scale(r["high"])-scale(r["low"]):.2f}'+'%"></i><i class="interval-point" style="left:'+f'{scale(r["value"]):.2f}'+'%"></i></div><small class="interval-label">95% CI '+number(r["low"])+' to '+number(r["high"])+'</small></div>')
        parts.append('</div><div class="feature-axis"><span>Linear ratio scale</span><span>Null = 1</span></div>')
    else:
        return ""
    parts.append('<figcaption>'+escape(fig.get("note"))+' <a href="'+escape(safe_link(article))+'" target="_blank" rel="noopener noreferrer">Source ↗</a></figcaption>')
    if fig.get("quote"):
        parts.append('<details class="feature-source-quote"><summary>Quoted abstract statement</summary><p>'+escape(fig["quote"])+'</p></details>')
    parts.append('</figure>')
    return "".join(parts)


def automatic_feature(article: dict, visuals: dict) -> dict:
    """Render only source-traced data. Keep an unmapped estimate tied to its quote."""
    curated = visuals.get(str(article.get("pmid") or ""), {})
    for fig in curated.get("figures", []):
        rows = fig.get("groups", [])
        if fig.get("type") == "bars" and rows and all(isinstance(g.get("value"), (int, float)) and math.isfinite(g["value"]) and g["value"] >= 0 for g in rows):
            unit = str(fig.get("unit") or "")
            return {"figure": {"type": "bars", "title": fig.get("title"),
                "unit": (" " + unit) if unit and unit != "%" else unit,
                "max": max(1, *(g["value"] for g in rows)),
                "rows": [{"label": g["label"], "value": g["value"]} for g in rows],
                "basis": "Source-traced results",
                "note": ("Primary endpoint. " if fig.get("primary") else "Secondary endpoint. ") +
                    ("Reported p = " + str(fig["p_value"]) + ". " if fig.get("p_value") else "") + str(fig.get("note") or "")}}
    intervals = evidence_briefs.ratio_intervals(article.get("abstract", ""), max_items=1)
    if not intervals:
        return {}
    r = intervals[0]
    return {"figure": {"type": "interval", "title": "Reported effect estimate", "unit": r["kind"],
        "rows": [{"label": "Abstract estimate", "value": r["estimate"], "low": r["lower"], "high": r["upper"]}],
        "note": "Automated extraction of a reported ratio and 95% CI. Confirm the endpoint and interpretation in the source.",
        "quote": r["source_sentence"]}}


def exact_statistic(article: dict, position: int) -> str:
    """Use a typographic excerpt, not an invented chart, if no ratio can be plotted."""
    if position > 1:
        return ""
    brief = evidence_briefs.brief(article)
    quotes = [q for q in brief.get("statistical_quotes", []) if 25 <= len(q) <= 380]
    if not quotes:
        return ""
    return ('<figure class="feature-graphic feature-light feature-quotation"><div class="graphic-top">'
            '<span>From the abstract</span><span>Source excerpt</span></div><blockquote>' +
            escape(quotes[0]) + '</blockquote><figcaption>Exact source statement. Verify endpoint and methods in the publication. '
            '<a href="' + escape(safe_link(article)) + '" target="_blank" rel="noopener noreferrer">Source ↗</a></figcaption></figure>')


def issue_html(report: dict, prefix: str = "", visuals: dict | None = None, archive: bool = False) -> str:
    articles = feature_order(report.get("articles", []), report.get("date", ""))
    n = len(articles)
    features = feature_map()
    pdf_entries = pdf_repository.manifest().get("articles",{})
    if visuals is None:
        path = ROOT / "visuals.json"
        visuals = json.loads(path.read_text(encoding="utf-8")).get("articles", {}) if path.exists() else {}
    sections = [
        '<section id="static-preview" class="static-preview" aria-labelledby="static-preview-title">',
        '<div class="static-preview-head"><h2 id="static-preview-title">Selected research</h2>',
        '<span class="static-count">' + str(n) + ' selected</span></div>',
        '<div class="static-feed">',
    ]
    if not articles:
        message = ("No treatment-focused studies were verified; search coverage was incomplete."
                   if report.get("search_status") == "Search incomplete" or report.get("failed_topics")
                   else "No treatment-focused studies met the daily criteria. See the source literature for coverage.")
        sections.append('<p class="empty-state">' + message + '</p>')
    for i, article in enumerate(articles):
        title = escape(re.sub(r"</?(?:i|b|em|strong|sup|sub)>", "", str(article.get("title", "Untitled study")), flags=re.I))
        journal = escape(article.get("journal", "Journal not listed"))
        kind = escape("Observational study" if re.search(r"retrospective|observational|cohort", str(article.get("title", "")), re.I) else article.get("design", "Study design not confirmed"))
        topic = escape("Second Look" if older_evidence(article, report.get("date", "")) else article.get("topic", "Acute care"))
        url = escape(safe_link(article))
        featured = i == 0
        feature = features.get(str(article.get("pmid")), {})
        graphic = feature_graphic(article, feature or automatic_feature(article, visuals), i) or exact_statistic(article, i)
        excerpt = str(article.get("abstract") or "").strip()
        limit = 320 if featured else 230 if i == 1 else 145
        if len(excerpt) > limit:
            excerpt = excerpt[:limit].rsplit(" ", 1)[0] + "…"
        excerpt = feature.get("deck") or excerpt
        display_title = escape(feature.get("headline")) or title
        pmid = str(article.get("pmid") or "")
        detail_link = '<a class="study-link" href="' + prefix + 'study/?pmid=' + pmid + '">Read study summary →</a>' if pmid.isdigit() else ""
        headline_url = prefix + 'study/?pmid=' + pmid if pmid.isdigit() else url
        pdf_links = ""
        if pmid.isdigit():
            entry = pdf_entries.get(pmid,{})
            if entry.get("status") != "retracted":
                pdf,full,_,_ = pdf_repository.source_links(article,entry)
                if pdf_repository.stored(entry,pmid):
                    pdf_links = '<a class="article-pdf-link" href="'+prefix+'pdfs/files/'+pmid+'.pdf" target="_blank" rel="noopener noreferrer">PDF ↗</a>'
                elif pdf:
                    pdf_links = '<a class="article-pdf-link" href="'+escape(pdf)+'" target="_blank" rel="noopener noreferrer">PDF ↗</a>'
                elif full:
                    pdf_links = '<a class="article-fulltext-link" href="'+escape(full)+'" target="_blank" rel="noopener noreferrer">Full text ↗</a>' 
        controls = ""
        if archive and pmid.isdigit():
            reader_record = {k: article.get(k, "") for k in ("pmid", "title", "date", "journal", "authors", "doi", "topic", "design")}
            reader_record["pmid"] = pmid
            reader_record["study_type"] = article.get("study_type") or article.get("design", "")
            reader_record["abstract"] = str(article.get("abstract") or "")[:450]
            reader_record["source_url"] = safe_link(article)
            controls = ('<span class="reading-actions" data-reading-pmid="' + pmid + '" data-reading-study="' +
                escape(json.dumps(reader_record, ensure_ascii=False)) + '"><button type="button" class="reading-button" '
                'data-reading-action="save" aria-pressed="false">Save</button><button type="button" class="reading-button" '
                'data-reading-action="read" aria-pressed="false">Mark read</button></span>')
        anchor = ' id="pmid-' + pmid + '"' if archive and pmid.isdigit() else ""
        sections.append(
            '<article class="static-study' + (' lead-study' if featured else ' compact-study') + (' first-story' if i == 0 else ' second-story' if i == 1 else '') + (' has-feature-graphic' if graphic else '') +
            '"' + anchor + '><div class="story-copy"><div class="article-meta"><span>' + topic + '</span><span class="meta-dot"></span><span>' + kind +
            '</span></div><h3><a href="' + headline_url + '" title="' + title + '">' + display_title + '</a></h3>' +
            '<p class="journal">' + journal + ' · ' + ('Earlier publication: ' if older_evidence(article, report.get("date", "")) else 'Published ') + escape(article.get("date")) + '</p>' +
            ('<p class="abstract-preview">' + escape(excerpt) + '</p>' if excerpt else "") +
            '<div class="article-actions">' + detail_link + '<a href="' + url + '" target="_blank" rel="noopener noreferrer">Original article ↗</a>' + pdf_links + controls + '</div></div>' + graphic + '</article>'
        )
    sections.extend([
        '</div><p class="static-footer-note">Sources: indexed literature records. Automated screening only; independently verify study methods and treatment outcomes.</p>',
        '</section>',
    ])
    return "\n".join(sections)


def build(index: str, data: dict) -> str:
    if index.count(START) != 1 or index.count(END) != 1:
        raise ValueError("Static-issue marker pair missing or duplicated")
    if index.index(START) > index.index(END):
        raise ValueError("Static-issue markers out of order")
    reports = data.get("reports") or []
    if not reports:
        raise ValueError("No published reports to embed")
    latest = max(reports, key=lambda r: r.get("date", ""))
    replacement = START + "\n" + issue_html(latest) + "\n" + END
    updated = re.sub(re.escape(START) + r".*?" + re.escape(END),
                     lambda _: replacement, index, count=1, flags=re.S)
    # Keep the page's first-view headings useful even if JavaScript is blocked.
    values = {
        "hero-date": "Issue: " + escape(latest.get("date", "")),
        "stat-selected": str(len(latest.get("articles") or [])),
        "stat-topics": str(len({a.get("topic") for a in latest.get("articles", []) if a.get("topic")})),
        "stat-screened": str(latest.get("records_unique", "—")),
        "run-health": escape(latest.get("search_status") or ("Search incomplete" if latest.get("failed_topics") else "Latest issue ready")),
        "data-note": escape(latest.get("note", "MEDLINE research summary")),
    }
    for element_id, value in values.items():
        pattern = r'(<[^>]+id="' + re.escape(element_id) + r'"[^>]*>)(.*?)(</[^>]+>)'
        updated, count = re.subn(pattern, lambda m, value=value: m.group(1) + value + m.group(3),
                                 updated, count=1, flags=re.S)
        if count != 1:
            raise ValueError("Missing expected issue heading: " + element_id)
    return updated


def main() -> None:
    data = json.loads(REPORTS.read_text(encoding="utf-8"))
    original = INDEX.read_text(encoding="utf-8")
    built = build(original, data)
    if built != original:
        INDEX.write_text(built, encoding="utf-8")
        print("Rendered static issue fallback into index.html.")
    else:
        print("Static issue already matches the latest report.")


if __name__ == "__main__":
    main()
