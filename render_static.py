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


def issue_html(report: dict) -> str:
    date = escape(report.get("date", "Latest"))
    articles = report.get("articles", [])
    n = len(articles)
    sections = [
        '<section id="static-preview" class="static-preview" aria-labelledby="static-preview-title">',
        '<div class="static-preview-head"><div><p class="kicker">LATEST PUBLISHED EDITION</p>',
        '<h2 id="static-preview-title">' + date + ' · Treatment research</h2></div>',
        '<span class="static-count">' + str(n) + ' selected</span></div>',
        '<p class="static-intro">This reading list is embedded directly in the page so articles remain accessible if the interactive archive cannot load.</p>',
    ]
    if not articles:
        message = ("No treatment-focused studies were verified; search coverage was incomplete."
                   if report.get("search_status") == "Search incomplete" or report.get("failed_topics")
                   else "No treatment-focused studies met the daily criteria. See the source literature for coverage.")
        sections.append('<p>' + message + '</p>')
    for i, a in enumerate(articles[:8], 1):
        title = escape(a.get("title", "Untitled study"))
        journal = escape(a.get("journal", "Journal not listed"))
        kind = escape(a.get("design", "Study design not confirmed"))
        url = escape(safe_link(a))
        sections.append(
            '<article class="static-study"><span class="static-number">' + f"{i:02d}" + '</span>'
            '<div><h3><a href="' + url + '" target="_blank" rel="noopener noreferrer">' + title + '</a></h3>'
            '<p>' + journal + ' · ' + kind + '</p></div></article>'
        )
    sections.extend([
        '<p class="static-footer-note">Sources: indexed literature records. Automated screening only; independently verify study methods and treatment outcomes.</p>',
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
