"""Publish permanent issue pages, calendar index and study-design catalog.

Works offline from reports.json + an optional downloaded data/historical.json.
The output is plain GitHub Pages HTML. Numbers are displayed only as literal
source excerpts or from individually source-checked visuals.json.
"""
from __future__ import annotations
import datetime as dt
import html
import json
import pathlib
import re
import evidence_briefs
import render_static
import pdf_repository
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent
REPORTS = ROOT / "reports.json"
HISTORICAL = ROOT / "data" / "historical.json"
VISUALS = ROOT / "visuals.json"
ISSUES_DIR = ROOT / "issues"
ARCHIVE_DIR = ROOT / "archive"
BROWSE_DIR = ROOT / "browse"
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
PVAL = re.compile(r"(?i)\bp\s*(?:=|<|>)\s*(?:\d+(?:\.\d+)?|\.\d+)")
CI = re.compile(r"(?i)(?:95%\s*(?:confidence interval|CI)\s*[:=(]?|CI\s*95%\s*[:=(]?)[^.;\n]{0,100}")
LABELS = (
    "Randomized controlled trial", "Meta-analysis", "Systematic review",
    "Case report", "Observational study", "Guideline / consensus",
    "Clinical trial (other)", "Review (other)", "Other research"
)


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def load(path, fallback):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else fallback


def link(a):
    pmid = str(a.get("pmid") or "")
    return "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/" if pmid.isdigit() else "https://europepmc.org/"


def type_of(a):
    kind = str(a.get("design") or a.get("study_type") or "").lower()
    title = str(a.get("title") or "").lower()
    if "case report" in kind or "case report" in title:
        return "Case report"
    if "meta-analysis" in kind or "meta-analysis" in title:
        return "Meta-analysis"
    if "systematic review" in kind or "systematic review" in title:
        return "Systematic review"
    if re.search(r"rationale and design|study protocol|trial protocol", title):
        return "Other research"
    if re.search(r"retrospective|observational|cohort", title):
        return "Observational study"
    if a.get("study_type") in LABELS:
        return a["study_type"]
    if "randomized" in kind or "randomised" in kind:
        return "Randomized controlled trial"
    if "guideline" in kind or "consensus" in kind:
        return "Guideline / consensus"
    if "observational" in kind or "cohort" in kind:
        return "Observational study"
    if "trial" in kind:
        return "Clinical trial (other)"
    if "review" in kind:
        return "Review (other)"
    return "Other research"


def source_statements(abstract):
    """Quote intact nearby text. These are not interpreted as effect estimates."""
    if not abstract:
        return []
    parts = SENTENCE.split(str(abstract))
    hits = []
    for sentence in parts:
        sentence = sentence.strip()
        if (PVAL.search(sentence) or CI.search(sentence)) and 25 <= len(sentence) <= 500:
            hits.append(sentence)
        if len(hits) >= 2:
            break
    return hits


def abstract_excerpt(a, limit=500):
    abstract = str(a.get("abstract") or "").strip()
    if not abstract:
        return "No indexed abstract was available. Review the original publication."
    end = min(len(abstract), limit)
    if len(abstract) > limit:
        split = abstract.rfind(" ", 0, limit)
        end = split if split > limit // 2 else limit
    return abstract[:end] + ("…" if end < len(abstract) else "")


def curated_figures(a, visuals):
    featured = visuals.get(str(a.get("pmid", "")))
    if not featured:
        return ""
    out = ['<div class="evidence-figure"><div class="figure-kicker">SOURCE-TRACED OUTCOMES · HUMAN VERIFICATION REQUIRED</div>']
    if featured.get("key_finding"):
        out.append('<p class="evidence-takeaway">' + esc(featured["key_finding"]) + '</p>')
    for figure in featured.get("figures", []):
        endpoint = "PRIMARY ENDPOINT" if figure.get("primary") else "SECONDARY ENDPOINT"
        out.append('<div class="figure-section"><div class="figure-title">' + esc(figure.get("title")) +
                   '<small>' + endpoint + '</small></div>')
        if figure.get("type") == "finding":
            out.append('<p>' + esc(figure.get("finding")) + '</p>')
        if figure.get("type") == "bars":
            groups = figure.get("groups", [])
            vals = [float(g.get("value", 0)) for g in groups if isinstance(g.get("value"), (float, int))]
            highest = max([1] + vals)
            for g in groups:
                val = float(g.get("value", 0))
                if val < 0:
                    continue
                width = min(100, 100 * val / highest)
                out.append('<div class="evidence-bar"><span>' + esc(g.get("label")) +
                           '</span><div class="evidence-bar-track"><i style="width:' + f"{width:.2f}" +
                           '%"></i></div><strong>' + esc(g.get("display")) + '</strong></div>')
        if figure.get("p_value"):
            out.append('<p class="figure-stat">Reported p = ' + esc(figure["p_value"]) + '</p>')
        if figure.get("note"):
            out.append('<p class="figure-note">' + esc(figure["note"]) + '</p>')
        out.append('</div>')
    src = str(featured.get("source_url") or "")
    if src.startswith("https://"):
        out.append('<a href="' + esc(src) + '" target="_blank" rel="noopener noreferrer">Original source for the figures ↗</a>')
    out.append('</div>')
    return "\n".join(out)


def evidence_card(a, idx, visuals):
    """Every card has a visible evidence profile; not every paper has a bar chart."""
    num = str(idx).zfill(2)
    title = esc(a.get("title", "Untitled study"))
    extra = curated_figures(a, visuals)
    p_statements = source_statements(a.get("abstract", "")) if not extra else []
    evidence = extra or (
        '<div class="source-statements"><strong>Statistics quoted from the indexed abstract</strong>' +
        ''.join('<blockquote>' + esc(s) + '</blockquote>' for s in p_statements) +
        '<small>Exact abstract excerpts, not independently interpreted outcome comparisons. Confirm what each statistic measures.</small></div>'
        if p_statements else
        '<div class="source-statements"><strong>Numerical outcome graphic unavailable</strong>'
        '<p>No interpretable comparative effect and uncertainty estimate was verified from the indexed excerpt. '
        'No values have been inferred or invented.</p></div>'
    )
    pdf = str(a.get("pdf_url") or "")
    pdf_html = ('<a href="' + esc(pdf) + '" target="_blank" rel="noopener noreferrer">Publisher PDF ↗</a>'
                if pdf.startswith("https://") else '')
    return (
        '<article class="archive-paper" id="pmid-' + esc(str(a.get("pmid") or "")) + '"><div class="paper-number">' + num +
        '</div><div class="paper-content"><div class="paper-byline">' +
        esc(type_of(a)) + ' · ' + esc(a.get("topic") or "Clinical pharmacotherapy") + '</div>' +
        '<h2>' + title + '</h2><p class="paper-citation">' + esc(a.get("journal", "")) +
        ' · First published ' + esc(a.get("date") or "date not available") + '</p>' +
        '<div class="evidence-summary"><strong>Study overview from the indexed abstract</strong>'
        '<p>' + esc(abstract_excerpt(a)) + '</p></div>' +
        '<div class="evidence-profile"><div><small>STUDY DESIGN</small><strong>' +
        esc(type_of(a)) + '</strong></div><div><small>CLINICAL AREA</small><strong>' +
        esc(a.get("topic") or "Emergency pharmacotherapy") +
        '</strong></div><div><small>EVIDENCE BASIS</small><strong>' +
        ('Source-checked publication figures' if extra else 'Indexed abstract only') +
        '</strong></div></div>' + evidence +
        '<details class="jc-expander"><summary>Read source-based journal club brief and effect estimates ↓</summary>' +
        evidence_briefs.render(a) + evidence_briefs.render_ai_draft(a) + '</details>' +
        '<div class="paper-links">' + ('<a href="../../study/?pmid=' + esc(a.get("pmid")) + '">Study summary →</a>' if str(a.get("pmid") or "").isdigit() else '') + '<a href="' + esc(link(a)) +
        '" target="_blank" rel="noopener noreferrer">PubMed record ↗</a>' + pdf_html +
        ('<a href="' + esc(a["full_text_url"]) + '" target="_blank" rel="noopener noreferrer">Open full text ↗</a>'
         if str(a.get("full_text_url") or "").startswith("https://") else '') +
        '</div></div></article>'
    )


def shell(title, body, prefix, issue=False):
    page_class = ' class="editorial-home archival-edition"' if issue else ' class="editorial-home archival-index"'
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="description" content="Emergency medicine pharmacotherapy archive and source-based study summaries.">'
        '<title>' + esc(title) + ' | Push Dose Evidence</title>'
        '<link rel="stylesheet" href="' + prefix + 'styles.css?v=20261221i">'
        '<link rel="stylesheet" href="' + prefix + 'archive.css?v=20261221h">'
        '<script src="' + prefix + 'reader.js?v=20261221g" defer></script></head><body'+page_class+'>'
        '<a class="skip-link" href="#archived-content">Skip to content</a>'
        '<header class="site-header"><div class="shell publication-utility"><span>Emergency medicine &amp; critical care</span>'
        '<div class="header-tools"><a class="saved-nav" href="' + prefix + 'browse/?saved=1">Reading list <span data-saved-count></span></a>'
        '<button id="theme-button" class="theme-button" type="button" aria-label="Switch color theme">Dark mode</button></div></div>'
        '<div class="shell masthead"><a class="brand" href="' + prefix + '">'
        '<span class="wordmark">Push Dose <em>Evidence</em></span>'
        '<span class="brand-description">A daily review of emergency medicine pharmacotherapy</span></a></div>'
        '<div class="nav-band"><nav class="shell main-nav" aria-label="Main navigation"><a href="' + prefix + '">Latest issue</a>'
        '<a href="' + prefix + 'archive/"'+(' class="current" aria-current="true"' if issue else '')+'>Issue archive</a><a href="' + prefix + 'browse/">Study library</a><a href="' + prefix + 'pdfs/">PDF library</a>'
        '<a href="' + prefix + 'trials/">Next Dose</a><a href="' + prefix + 'editorial/">Editorial standards</a></nav></div></header>'
        '<main id="archived-content" class="'+('shell home' if issue else 'archive-shell')+'">' + body + '</main>'
        '<footer class="archive-footer"><div class="archive-shell">Automated literature discovery and AI-assisted evidence presentation. '
        'Human verification required before clinical application. '
        '<a href="' + prefix + 'editorial/">Editorial standards and corrections</a></div></footer></body></html>'
    )


def issue_page(r, visuals, previous, following):
    date = str(r["date"])
    recovered = r.get("issue_type") == "missed_run_recovery"
    historical = r.get("issue_type") == "retrospective_reconstruction"
    papers = r.get("articles", [])
    others = r.get("secondary_articles", [])
    label = "Recovered missed issue" if recovered else ("Retrospective reconstruction" if historical else "Published daily issue")
    provenance = (
        'Articles grouped by their first indexed publication date. This edition was reconstructed later and was not actually published by the website on that date.'
        if historical else ('This issue was searched and reconstructed later after the original scheduled run was missed.'
                            if recovered else 'Preserved daily literature selection as published by the site.'))
    pretty_date = dt.date.fromisoformat(date).strftime("%B %d, %Y").replace(" 0", " ")
    nav = '<nav class="issue-page-nav" aria-label="Navigate historical issues">' + (
        '<a href="../' + previous + '/">← ' + esc(previous) + '</a>' if previous else '<span></span>'
    ) + '<a href="../../archive/">All issues</a>' + (
        '<a href="../' + following + '/">' + esc(following) + ' →</a>' if following else '<span></span>'
    ) + '</nav>'
    supplemental = ('<details class="supplementary-panel archive-secondary"><summary>Additional research &amp; Second Look (' + str(len(others)) + ')</summary>'
                    '<div class="archived-supplement">' + '\n'.join(
                        '<article><div class="article-meta">'+esc(type_of(a))+' · '+esc(a.get("topic") or "Acute care")+'</div>'
                        '<h3><a href="'+('../../study/?pmid='+esc(a.get("pmid")) if str(a.get("pmid") or "").isdigit() else esc(link(a)))+'">'+esc(a.get("title"))+'</a></h3>'
                        '<p class="journal">'+esc(a.get("journal"))+' · '+esc(a.get("date"))+'</p><a href="'+esc(link(a))+'" target="_blank" rel="noopener noreferrer">Original article ↗</a></article>'
                        for a in others) + '</div></details>' if others else '')
    # Preserve the previous detailed study review, but avoid duplicating its large cards on the front page.
    details = ('<details class="edition-details"><summary>Detailed evidence notes ('+str(len(papers))+')</summary>'
               '<div class="paper-list">'+'\n'.join(
                   evidence_card(a, i, visuals).replace(' id="pmid-'+esc(a.get("pmid"))+'"', '', 1)
                   for i,a in enumerate(render_static.feature_order(papers,date),1))+'</div></details>') if papers else ''
    sidebar = (
        '<aside class="issue-sidebar"><section class="sidebar-section"><h2>Search the library</h2>'
        '<form action="../../browse/" method="get" class="library-search"><label for="library-query" class="visually-hidden">Search the full archive</label>'
        '<input id="library-query" name="q" type="search" placeholder="e.g. ketamine, magnesium"><button type="submit">Search</button></form>'
        '<a href="../../browse/">Explore all dates and study types →</a></section>'
        '<section class="sidebar-section"><h2>Article PDFs</h2><p>Full text and downloadable copies for this edition.</p><a href="../../pdfs/#date-'+esc(date)+'">Open this issue’s PDF library →</a></section>'
        '<section class="sidebar-section"><h2>About this issue</h2><p class="issue-status">'+esc(label)+'</p><p>'+esc(provenance)+'</p>'
        + ('<details class="method-details"><summary>Search coverage and methods</summary><p class="source-note">'+esc(r.get("note"))+'</p></details>' if r.get("note") else '')+'</section>'
        '<section class="sidebar-section"><h2>Browse the archive</h2><p>Choose any date, or navigate to an adjacent edition.</p>'
        '<a href="../../archive/">View the archive calendar →</a></section>'
        '<section class="sidebar-section trial-callout"><h2>Next Dose</h2><p>Follow ongoing interventional studies in emergency medicine and critical care.</p>'
        '<a href="../../trials/">Explore Next Dose →</a></section>'
        '<section class="sidebar-section"><h2>Editorial standards</h2><p>Verify all study results and methods in the original publication.</p>'
        '<a href="../../editorial/">Read editorial standards →</a></section></aside>'
    )
    body = (
        '<div class="archive-intro edition-intro"><section class="issue-masthead">'
        '<div class="edition-title"><span class="issue-date">Issue: '+esc(pretty_date)+'</span><h1>The Morning Bolus</h1></div>'
        '<div class="issue-meta"><span><strong>'+str(len(papers))+'</strong> treatment studies</span><span>'+str(len(others))+' additional papers</span></div></section>'
        '<div class="edition-provenance"><strong>'+esc(label)+'</strong><span>'+esc(provenance)+'</span></div></div>'
        +nav+'<div class="editorial-layout"><div class="issue-main">'
        +render_static.issue_html(r, prefix="../../", visuals=visuals, archive=True)
        +supplemental+details+'</div>'+sidebar+'</div>'+nav
    )
    return shell(date, body, "../../", issue=True)


def catalog_record(article):
    return {
        "pmid": str(article.get("pmid") or ""),
        "title": str(article.get("title") or ""),
        "date": str(article.get("date") or ""),
        "topic": str(article.get("topic") or ""),
        "journal": str(article.get("journal") or ""),
        "authors": str(article.get("authors") or ""),
        "doi": str(article.get("doi") or ""),
        "study_type": type_of(article),
        "source_url": link(article),
        "abstract": str(article.get("abstract") or "")[:450],
    }


def archive_home(index):
    dates = index["issues"]
    months = defaultdict(list)
    for record in dates:
        months[record["date"][:7]].append(record)
    blocks = []
    for month in sorted(months, reverse=True):
        # Every calendar date is clickable even if no study met screening.
        items = ''.join(
            '<a class="calendar-day ' + ('has-papers' if x["articles"] else 'no-papers') +
            '" href="../issues/' + x["date"] + '/" title="' +
            esc(x["date"] + ": " + str(x["articles"]) + " treatment articles") + '">' +
            esc(x["date"][8:]) + '<small>' + str(x["articles"]) + '</small></a>'
            for x in sorted(months[month], key=lambda r:r["date"])
        )
        blocks.append('<section class="archive-month" id="month-' + month +
                      '"><h2>' + esc(month) + '</h2><div class="calendar-days">' + items + '</div></section>')
    body = (
        '<div class="archive-intro"><h1>Issue archive</h1>'
        '<p>Explore past emergency medicine pharmacotherapy reports. Dates reconstructed from the last six months '
        'are clearly distinguished from editions genuinely published by this website.</p></div>'
        '<div class="archive-picker"><label for="archive-date">Go to date</label>'
        '<input type="date" id="archive-date" min="' + esc(index["oldest"]) + '" max="' +
        esc(index["newest"]) + '"><button type="button" id="archive-open">Open issue</button>'
        '<span id="archive-note" aria-live="polite"></span></div>'
        '<div class="archive-months">' + "\n".join(blocks) + '</div>'
        '<script src="../archive.js" defer></script>'
    )
    return shell("Issue archive", body, "../")


def browse_home(catalog):
    counts = Counter(x["study_type"] for x in catalog)
    options = ''.join('<option value="' + esc(kind) + '">' + esc(kind) +
                      ' (' + str(counts[kind]) + ')</option>' for kind in LABELS)
    recent = sorted(catalog, key=lambda x:(x["date"],x["title"]), reverse=True)[:15]
    fallback = ''.join('<article class="browse-item"><h2><a target="_blank" rel="noopener noreferrer" href="' +
                       esc(x["source_url"]) + '">' + esc(x["title"]) + '</a></h2><p>' +
                       esc(x["date"]) + ' · ' + esc(x["study_type"]) + ' · ' +
                       esc(x["journal"]) + '</p></article>' for x in recent)
    body = (
        '<div class="archive-intro"><h1 id="library-title">Study library</h1>'
        '<p>The Evidence Shelf: search across randomized trials, meta-analyses, systematic reviews, case reports, '
        'observational studies and guidelines across the archive. Saved and read preferences stay in this browser.</p></div>'
        '<form class="browse-filters" id="browse-form">'
        '<label>Study type<select id="study-type"><option value="">All study types</option>' + options +
        '</select></label><label>Clinical topic<select id="study-topic"><option value="">All topics</option></select></label>'
        '<label>Search title or medication<input type="search" id="study-search" placeholder="e.g. ketamine, magnesium"></label>'
        '<label>From<input type="date" id="study-from"></label><label>To<input type="date" id="study-to"></label><label>Reading status<select id="study-reading"><option value="">All studies</option><option value="saved">Saved studies</option><option value="unread">Unread studies</option><option value="read">Read studies</option></select></label>'
         '<label>Population (keyword)<select id="study-population"><option value="">All populations</option><option value="adult">Adults</option><option value="pediatric">Pediatrics</option><option value="pregnant">Pregnancy</option><option value="critical">Critical illness</option></select></label><button type="reset" id="study-reset">Reset</button></form>'
        '<section class="watchlist" aria-labelledby="watch-title"><h2 id="watch-title">Research watchlist</h2><div class="watch-actions"><input id="watch-term" type="search" placeholder="e.g. push-dose epinephrine" aria-label="Research watchlist search term"><button id="watch-add" type="button">Save search</button></div><div id="watch-terms"></div><p class="source-note">Saved searches stay on this device. Select a term to filter the library.</p></section>'
        '<section class="compare-panel" id="compare-panel" hidden aria-labelledby="compare-title"><div class="compare-heading"><h2 id="compare-title">Compare studies</h2><button type="button" id="compare-clear">Clear comparison</button></div><p id="compare-help" role="status">Select up to three articles for comparison.</p><div id="compare-results"></div></section>' 
        '<p id="storage-note" class="source-note">Reading preferences are stored on this device.</p><p id="study-result-count" class="archive-stat" aria-live="polite">Showing recent examples; loading searchable index…</p>'
        '<div id="study-results" class="browse-results">' + fallback + '</div>'
        '<button type="button" id="study-more" class="archive-load-more" hidden>Load more results</button>'
        '<p class="archive-disclaimer">Search results reflect a selective, limited indexed-literature retrieval, '
        'not an exhaustive systematic search. Case reports appear here for reference, not as comparative treatment evidence.</p>'
        '<script src="../browse.js?v=20261221e" defer></script>'
    )
    return shell("Search by study design", body, "../")


def build():
    reports = load(REPORTS, {"reports":[]}).get("reports", [])
    historical = load(HISTORICAL, {"days":[], "catalog":[]})
    visuals = load(VISUALS, {"articles":{}}).get("articles", {})
    bydate = {x["date"]:x for x in historical.get("days", []) if STAMP.fullmatch(x.get("date", ""))}
    # Real published issues take precedence over retrospective reconstructions.
    bydate.update({x["date"]:x for x in reports if STAMP.fullmatch(x.get("date", ""))})
    all_dates = sorted(bydate)
    if not all_dates:
        raise ValueError("No dated issues available")
    ISSUES_DIR.mkdir(exist_ok=True)
    ARCHIVE_DIR.mkdir(exist_ok=True)
    BROWSE_DIR.mkdir(exist_ok=True)

    index = {
        "oldest": all_dates[0], "newest": all_dates[-1],
        "coverage": historical.get("search_note", "Live daily issues only; historical backfill is pending."),
        "backfilled": bool(historical.get("days")),
        "issues": [
            {"date":date, "articles":len(bydate[date].get("articles", [])),
             "other":len(bydate[date].get("secondary_articles", [])),
             "reconstructed":bydate[date].get("issue_type") in ("retrospective_reconstruction", "missed_run_recovery")}
            for date in reversed(all_dates)
        ],
    }
    (ROOT/"archive_index.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    archive_html = archive_home(index)
    (ARCHIVE_DIR/"index.html").write_text(archive_html, encoding="utf8")

    for n, date in enumerate(all_dates):
        target = ISSUES_DIR / date
        target.mkdir(exist_ok=True)
        before = all_dates[n-1] if n else None
        after = all_dates[n+1] if n+1 < len(all_dates) else None
        html_page = issue_page(bydate[date], visuals, before, after)
        output = target / "index.html"
        if not output.exists() or output.read_text(encoding="utf8") != html_page:
            output.write_text(html_page, encoding="utf8")

    # Small source-traced preview index for the interactive daily homepage.
    # All values come from the exact indexed abstracts in the daily and historical data.
    daily_briefs = {}
    for report in (bydate[d] for d in all_dates):
        for article in report.get("articles", []):
            pmid = str(article.get("pmid") or "")
            if pmid.isdigit():
                daily_briefs[pmid] = evidence_briefs.brief(article)
    (ROOT/"briefs.json").write_text(
        json.dumps({"basis":"Indexed PubMed / Europe PMC abstracts; automated quotes, not clinical appraisals",
                    "briefs":daily_briefs}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf8")

    studies = {}
    # Discoverable records include case reports even though the daily digest
    # excludes them from recommendations.
    for a in historical.get("catalog", []):
        if str(a.get("pmid") or "").isdigit():
            studies[str(a["pmid"])] = catalog_record(a)
    for report in reports:
        for a in report.get("articles", []) + report.get("secondary_articles", []):
            if str(a.get("pmid") or "").isdigit():
                studies[str(a["pmid"])] = catalog_record(a)
    # Some reconstructed secondary studies were omitted from the original
    # selective catalog. Index their existing records without replacing any
    # daily publication or changing study selection.
    for day in bydate.values():
        for article in day.get("articles", []) + day.get("secondary_articles", []):
            pmid = str(article.get("pmid") or "")
            if pmid.isdigit() and pmid not in studies:
                studies[pmid] = catalog_record(article)
    catalog = sorted(studies.values(), key=lambda a:(a["date"],a["title"]), reverse=True)
    (ROOT/"catalog.json").write_text(
        json.dumps({"updated_on":all_dates[-1], "studies":catalog,
                    "source":"Selective, non-exhaustive PubMed and Europe PMC research index"},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    (BROWSE_DIR/"index.html").write_text(browse_home(catalog), encoding="utf8")
    pdf_repository.build_page(bydate,shell)
    print(f"Generated {len(all_dates)} permanent date pages and {len(catalog)} searchable studies.")


if __name__ == "__main__":
    build()
