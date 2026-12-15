"""Conservative, source-quoted journal club briefs and numerical visual abstracts.

Works without an AI API key. It extracts only intact statements from the
indexed abstract and exact source-substring ratios with their 95% confidence
intervals. These are reading aids, NOT clinical judgments or full-text reviews.
"""
from __future__ import annotations
import html
import re

SENTENCES = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")
P_VALUE = re.compile(r"(?<![a-z])p\s*(?:=|<|>|≤|≥)\s*(?:0?\.\d+|\d+(?:\.\d+)?)", re.I)
CI_TEXT = re.compile(r"\b(?:95\s*%\s*(?:CI|confidence interval)|confidence interval)", re.I)
METHOD = re.compile(r"\b(?:randomi[sz]ed|double.blind|triple.blind|prospective|retrospective|cohort|control group|placebo|patients?|adults|children|enrolled)\b", re.I)
RESULT = re.compile(r"\b(?:primary outcome|primary endpoint|result|significant|versus|compared|difference|reduction|risk|effect|rate|mortality|improv|change|confidence interval|95%\s*CI|p\s*[=<>])\b", re.I)
SAFETY = re.compile(r"\b(?:adverse events?|adverse effects?|safety|serious adverse|bleeding|hypotension|arrhythmia|tolerability)\b", re.I)
LIMITATION = re.compile(r"\b(?:limitations?|underpowered|small sample|single.center|retrospective design|selection bias|confound)\b", re.I)
# A ratio and its two bounds must be present in the same contiguous source
# statement. We never infer a risk ratio or a clinical direction of benefit.
RATIO_CI = re.compile(
    r"\b(?P<kind>adjusted\s+(?:odds|risk|hazard)\s+ratio|"
    r"(?:odds|risk|hazard)\s+ratio|relative\s+risk|"
    r"(?<![A-Za-z])(?:aOR|OR|RR|HR))"
    r"\s*(?:of|=|:)?\s*(?P<value>\d+(?:\.\d+)?)"
    r"\s*(?:[,;(\[]\s*)?"
    r"(?:95\s*%\s*(?:CI|confidence\s+interval))\s*[:=]?\s*"
    r"(?P<lower>\d+(?:\.\d+)?)\s*(?:-|–|—|to|,)\s*"
    r"(?P<upper>\d+(?:\.\d+)?)",
    re.I
)
CAP = 1100


def clean(value: object) -> str:
    text = str(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def statements(source: str) -> list[str]:
    result = []
    for part in SENTENCES.split(clean(source)):
        if len(part) > 850:
            # Do not fabricate sentence boundaries or splice statistics.
            continue
        if len(part) >= 25:
            result.append(part)
    return result


def quotes(sentences: list[str], pattern: re.Pattern, limit: int = 2) -> list[str]:
    selected = []
    for text in sentences:
        if pattern.search(text) and text not in selected:
            selected.append(text)
        if len(selected) == limit:
            break
    return selected


def ratio_intervals(source: str, max_items: int = 2) -> list[dict]:
    """Return an estimate + CI only when text provides the complete trio."""
    value = clean(source)
    findings = []
    for sentence in statements(value):
        for match in RATIO_CI.finditer(sentence):
            estimate, lower, upper = [float(match.group(name)) for name in ("value", "lower", "upper")]
            if not (0 < lower <= estimate <= upper < 100):
                continue
            if estimate > 35 or upper / lower > 500:
                continue
            findings.append({
                "kind": match.group("kind"),
                "estimate": estimate,
                "lower": lower,
                "upper": upper,
                "quoted": match.group(0),
                "source_sentence": sentence,
                "confidence_level": 95,
                "type": "ratio_ci",
                "human_verified": False,
            })
            if len(findings) >= max_items:
                return findings
    return findings


def brief(article: dict) -> dict:
    title = clean(article.get("title"))
    source = clean(article.get("abstract"))
    sentences = statements(source)
    method = quotes(sentences, METHOD, limit=2)
    outcomes = quotes(sentences, RESULT, limit=3)
    statistics = quotes(sentences, re.compile(P_VALUE.pattern + "|" + CI_TEXT.pattern, re.I), limit=3)
    safety = quotes(sentences, SAFETY, limit=2)
    limits = quotes(sentences, LIMITATION, limit=1)
    basis = "Indexed abstract"
    if article.get("abstract_truncated") or (len(source) >= 500 and source.endswith("…")):
        basis = "Truncated indexed abstract"
    if not source:
        basis = "Title and citation only"
    return {
        "version": 1,
        "title": title,
        "source_url": ("https://pubmed.ncbi.nlm.nih.gov/" + str(article["pmid"]) + "/"
                       if str(article.get("pmid") or "").isdigit() else ""),
        "basis": basis,
        "study_type": clean(article.get("study_type") or article.get("design") or "Study type unconfirmed"),
        "clinical_area": clean(article.get("topic") or "Not classified"),
        "study_question": title,  # The title, not an inferred PICO.
        "methods_quotes": method,
        "result_quotes": outcomes,
        "statistical_quotes": statistics,
        "safety_quotes": safety,
        "limitations_quotes": limits,
        "ratio_intervals": ratio_intervals(source),
        "review_status": "Automated source excerpt; not a critical appraisal",
        "human_verified": False,
        "practice_status": "Not determined. Verify methods, endpoint hierarchy, effect sizes, safety, and applicability in the full paper.",
    }


def html_escape(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _quote_section(name: str, items: list[str], no_data: str) -> str:
    if not items:
        return '<section class="jc-field"><h4>' + html_escape(name) + \
               '</h4><p class="jc-unavailable">' + html_escape(no_data) + '</p></section>'
    return '<section class="jc-field"><h4>' + html_escape(name) + '</h4>' + \
           ''.join('<blockquote>' + html_escape(item) + '</blockquote>' for item in items) + '</section>'


def confidence_visual(item: dict) -> str:
    """Visualize published ratio 95% CI on a linear range, with null=1.

    The source quote and the exact numerical values are present in the DOM for
    accessibility. The null is a guide, NOT a claim of statistical significance
    or endpoint assignment.
    """
    low, mid, high = item["lower"], item["estimate"], item["upper"]
    left = min(low, 1) * 0.83
    right = max(high, 1) * 1.17
    if right <= left:
        return ""
    scale = lambda x: (x - left) / (right - left) * 100
    point, lower, upper, null = [scale(x) for x in (mid, low, high, 1)]
    values = [point, lower, upper, null]
    if not all(0 <= x <= 100 for x in values):
        return ""
    pct = lambda x: f"{x:.3f}"
    label = html_escape(item["kind"])
    return (
        '<figure class="jc-ci" role="group" aria-label="' + label + ' ' +
        html_escape(mid) + ', 95 percent confidence interval ' +
        html_escape(low) + ' to ' + html_escape(high) + '">'
        '<figcaption><strong>' + label + ' ' + html_escape(mid) + '</strong>'
        '<span>95% CI ' + html_escape(low) + '–' + html_escape(high) + '</span></figcaption>'
        '<div class="jc-ci-axis" aria-hidden="true">'
        '<i class="jc-ci-null" style="left:' + pct(null) + '%"></i>'
        '<i class="jc-ci-range" style="left:' + pct(lower) +
        '%;width:' + pct(upper-lower) + '%"></i>'
        '<i class="jc-ci-dot" style="left:' + pct(point) + '%"></i></div>'
        '<div class="jc-ci-axis-label"><span>' + html_escape(round(left,2)) +
        '</span><span>Null ratio = 1</span><span>' + html_escape(round(right,2)) + '</span></div>'
        '<details><summary>Show exact source statement</summary><blockquote>' +
        html_escape(item["source_sentence"]) + '</blockquote></details>'
        '<p>Source-reported interval; endpoint, adjustments and direction of benefit '
        'require verification in the publication.</p></figure>'
    )


def render(article: dict) -> str:
    b = brief(article)
    source = b["source_url"]
    title = b["study_question"]
    fragments = [
        '<section class="journal-club-brief" aria-labelledby="jc-heading-' +
        html_escape(article.get("pmid") or "unknown") + '">',
        '<div class="jc-head"><div><p class="kicker">JOURNAL CLUB · SOURCE-BASED BRIEF</p>'
        '<h3 id="jc-heading-' + html_escape(article.get("pmid") or "unknown") + '">'
        'What the indexed evidence reports</h3></div>'
        '<span class="jc-status">Not pharmacist verified</span></div>',
        '<p class="jc-question"><strong>Study question/title:</strong> ' + html_escape(title) + '</p>',
        '<p class="jc-basis">Evidence basis: ' + html_escape(b["basis"]) + '. '
        'This is an automated source-excerpt worksheet, not a completed PICO or risk-of-bias evaluation.</p>',
        '<div class="jc-grid">',
        _quote_section("Reported design / participants", b["methods_quotes"],
                       "Population, intervention, comparator, and design details require full-text confirmation."),
        _quote_section("Reported efficacy results", b["result_quotes"],
                       "No sufficiently detailed outcome statement found in the available abstract."),
        _quote_section("P values and confidence intervals", b["statistical_quotes"],
                       "No source-reported p value or confidence interval found in the available abstract."),
        _quote_section("Safety observations", b["safety_quotes"],
                       "No safety outcomes located in the available abstract. Absence of reporting is not evidence of safety."),
        _quote_section("Limitations stated by authors", b["limitations_quotes"],
                       "Risk of bias and external validity have not been assessed."),
        '</div>',
    ]
    if b["ratio_intervals"]:
        fragments.append('<h4 class="jc-outcomes-head">Effect estimates reported with 95% confidence intervals</h4>')
        fragments.extend(confidence_visual(m) for m in b["ratio_intervals"])
    fragments.extend([
        '<div class="jc-bottom-line"><h4>Clinical bottom line</h4>'
        '<p>No independent treatment recommendation is assigned to this automatically extracted brief. '
        'A pharmacist should verify the study question, intervention, comparator, endpoint hierarchy, '
        'effect size, adverse events and applicability before interpreting clinical significance.</p></div>',
        '<div class="jc-actions"><a href="' + html_escape(source) +
        '" target="_blank" rel="noopener noreferrer">Check original article ↗</a>'
        '<span>Automated extract · Human critical appraisal outstanding</span></div>',
        '</section>',
    ])
    return "\n".join(fragments)


# Optional deeper AI draft. An external inference API key must be separately
# configured by the site owner. These fields cannot be considered verified
# merely because a model supplied them.
AI_SECTIONS = [
    ("Clinical question / PICO", "clinical_question"),
    ("Study design and methods", "study_design"),
    ("Population", "population"),
    ("Intervention", "intervention"),
    ("Comparator", "comparator"),
    ("Primary endpoint", "primary_outcome"),
    ("Secondary endpoints", "secondary_outcomes"),
    ("Safety outcomes", "safety"),
    ("Statistical interpretation", "statistics"),
    ("Internal validity", "internal_validity"),
    ("Strengths", "strengths"),
    ("Limitations", "limitations"),
    ("External validity", "external_validity"),
    ("Pharmacist considerations", "pharmacist_implications"),
    ("Provisional take-home", "take_home"),
    ("Remaining uncertainty", "uncertainties"),
]


def render_ai_draft(article: dict) -> str:
    review = article.get("journal_club") or {}
    if not isinstance(review, dict):
        return ""
    if review.get("review_status") != "AI-generated draft: human verification required":
        return ""
    sections = []
    for label, key in AI_SECTIONS:
        value = review.get(key)
        if not isinstance(value, str):
            value = "Not reported in the available source."
        sections.append('<section class="jc-field"><h4>' + html_escape(label) +
                        '</h4><p>' + html_escape(value) + '</p></section>')
    basis = html_escape(review.get("basis") or "Source basis not documented")
    return (
        '<div class="jc-ai-draft"><div class="jc-head"><h3>AI-assisted extended journal club</h3>'
        '<span class="jc-status">Human review required</span></div>'
        '<p class="jc-basis">Evidence basis: ' + basis +
        '. The draft is generated from available source text and is not an '
        'independently verified clinical evaluation. Confirm statistical '
        'results and original endpoints before clinical use.</p>'
        '<div class="jc-grid">' + "\n".join(sections) + '</div></div>'
    )
