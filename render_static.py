"""Render latest issue into static HTML as a no-JavaScript safety net.

JavaScript enhances the site with filters, graphics and historical navigation;
the publication itself should never show only 'Loading...' if it fails.
"""
from __future__ import annotations

import html
import json
import pathlib
import re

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


def issue_html(report: dict) -> str:
    articles = feature_order(report.get("articles", []), report.get("date", ""))
    n = len(articles)
    sections = [
        '<section id="static-preview" class="static-preview" aria-labelledby="static-preview-title">',
        '<div class="static-preview-head"><h2 id="static-preview-title">The Signal</h2>',
        '<span class="static-count">' + str(n) + ' selected</span></div>',
        '<div class="static-feed">',
    ]
    if not articles:
        message = ("No treatment-focused studies were verified; search coverage was incomplete."
                   if report.get("search_status") == "Search incomplete" or report.get("failed_topics")
                   else "No treatment-focused studies met the daily criteria. See the source literature for coverage.")
        sections.append('<p>' + message + '</p>')
    for i, article in enumerate(articles):
        title = escape(re.sub(r"</?(?:i|b|em|strong|sup|sub)>", "", str(article.get("title", "Untitled study")), flags=re.I))
        journal = escape(article.get("journal", "Journal not listed"))
        kind = escape(article.get("design", "Study design not confirmed"))
        topic = escape("Second Look" if older_evidence(article, report.get("date", "")) else article.get("topic", "Acute care"))
        url = escape(safe_link(article))
        featured = i == 0
        excerpt = str(article.get("abstract") or "").strip()
        limit = 440 if featured else 180
        if len(excerpt) > limit:
            excerpt = excerpt[:limit].rsplit(" ", 1)[0] + "…"
        pmid = str(article.get("pmid") or "")
        detail_link = '<a class="study-link" href="study/?pmid=' + pmid + '">Read study summary →</a>' if pmid.isdigit() else ""
        headline_url = 'study/?pmid=' + pmid if pmid.isdigit() else url
        sections.append(
            '<article class="static-study' + (' lead-study' if featured else ' compact-study') + (' first-story' if i == 0 else '') +
            '"><div class="story-copy"><div class="article-meta"><span>' + topic + '</span><span class="meta-dot"></span><span>' + kind +
            '</span></div><h3><a href="' + headline_url + '">' + title + '</a></h3>' +
            '<p class="journal">' + journal + ' · ' + ('Earlier publication: ' if older_evidence(article, report.get("date", "")) else 'Published ') + escape(article.get("date")) + '</p>' +
            ('<p class="abstract-preview">' + escape(excerpt) + '</p>' if excerpt else "") +
            '<div class="article-actions">' + detail_link + '<a href="' + url + '" target="_blank" rel="noopener noreferrer">Original article ↗</a></div></div></article>'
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
