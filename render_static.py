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


def art_category(article: dict) -> str:
    title = str(article.get("title") or "").lower()
    topic = str(article.get("topic") or "").lower()
    if re.search(r"epinephrine|noradrenaline|norepinephrine|bolus|cardiac arrest|vasopressor", title):
        return "resuscitation"
    if re.search(r"inhalational|inhaled|methoxyflurane|asthma|bronchodilator", title):
        return "respiratory"
    if re.search(r"resuscitation|cardiology|anticoagulation|trauma", topic):
        return "resuscitation"
    if re.search(r"analgesia|respiratory|asthma", topic):
        return "respiratory"
    if re.search(r"neurology|sedation|psychiatry|pediatric", topic):
        return "acute-care"
    return "infusion"


def issue_html(report: dict) -> str:
    articles = report.get("articles", [])
    n = len(articles)
    sections = [
        '<section id="static-preview" class="static-preview" aria-labelledby="static-preview-title">',
        '<div class="static-preview-head"><h2 id="static-preview-title">Featured research</h2>',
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
        topic = escape(article.get("topic", "Acute care"))
        url = escape(safe_link(article))
        featured = i < 2
        excerpt = str(article.get("abstract") or "").strip()
        limit = 320 if featured else 180
        if len(excerpt) > limit:
            excerpt = excerpt[:limit].rsplit(" ", 1)[0] + "…"
        art = ('<figure class="story-art"><div class="topic-art topic-' + art_category(article) +
               '" role="img" aria-label="Illustrative clinical equipment photograph"></div><figcaption>Illustrative image (AI-generated)</figcaption></figure>') if featured else ""
        pmid = str(article.get("pmid") or "")
        detail_link = '<a class="study-link" href="study/?pmid=' + pmid + '">Read study summary →</a>' if pmid.isdigit() else ""
        sections.append(
            '<article class="static-study' + (' lead-study' if featured else ' compact-study') + (' first-story' if i == 0 else '') +
            '"><div class="story-copy"><div class="article-meta"><span>' + topic + '</span><span class="meta-dot"></span><span>' + kind +
            '</span></div><h3><a href="' + url + '" target="_blank" rel="noopener noreferrer">' + title + '</a></h3>' +
            '<p class="journal">' + journal + ' · ' + escape(article.get("date")) + '</p>' + art +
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
