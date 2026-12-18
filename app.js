"use strict";
const byId = (id) => document.getElementById(id);
const htmlEscape = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clinicalTopics = [
  ["Resuscitation", "✚"], ["Toxicology", "⚗"], ["Cardiology", "♥"],
  ["Neurology", "◉"], ["Infectious disease", "◇"], ["Trauma", "✱"],
  ["Sedation & RSI", "◌"], ["Endocrine", "◈"], ["Medication safety", "✓"],
  ["Pediatrics", "✧"], ["Psychiatry", "◎"], ["Other EM pharmacotherapy", "●"]
];
const state = { reports: [], visible: 8, topic: "", search: "", date: "", priority: 0 };
const publishedPage = "https://pubmed.ncbi.nlm.nih.gov/";
let editorialVisuals = {};
let sourceBriefs = {};
function fmtNumber(value) {
  return typeof value === "number" ? new Intl.NumberFormat("en-US").format(value) : "—";
}
function pct(value, max) {
  return Math.min(100, Math.max(0, (Number(value) / Math.max(1, max)) * 100));
}
function scoreClass(value) {
  return Number(value) >= 80 ? "high" : Number(value) >= 60 ? "medium" : "low";
}
function formatDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value))) return String(value || "Date unavailable");
  return new Date(value + "T12:00:00Z").toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
}
function sourceLink(article) {
  if (/^\d+$/.test(String(article.pmid || ""))) return publishedPage + encodeURIComponent(article.pmid) + "/";
  if (/^10\.\d{4,9}\/\S+$/.test(String(article.doi || ""))) return "https://doi.org/" + encodeURIComponent(article.doi).replace("%2F", "/");
  return "";
}
function selectedReport() {
  return state.reports.find((report) => report.date === state.date) || state.reports[0] || null;
}
function allArticles() {
  return selectedReport()?.articles || [];
}
function secondaryArticles() {
  return selectedReport()?.secondary_articles || [];
}
function filteredArticles() {
  const terms = state.search.trim().toLocaleLowerCase();
  return allArticles().filter((article) => {
    const haystack = [article.title, article.abstract, article.topic, article.journal, article.design].join(" ").toLocaleLowerCase();
    return (!terms || haystack.includes(terms)) &&
      (!state.topic || article.topic === state.topic) &&
      (Number(article.score) >= state.priority);
  });
}
function scoreVisual(score) {
  const safe = Math.max(0, Math.min(100, Number(score) || 0));
  return '<div class="score-donut" style="--score:' + safe + '%"><span>' + safe + '<small>OF 100</small></span></div>';
}
function publishedFigure(article, { compact = false } = {}) {
  const evidence = editorialVisuals[String(article.pmid || "")];
  if (!evidence || !Array.isArray(evidence.figures)) return "";
  const source = /^https:\/\//.test(evidence.source_url || "") ? evidence.source_url : sourceLink(article);
  const head = '<header class="figure-heading"><div><span class="figure-kicker">FROM THE PUBLICATION</span>' +
    '<h4>Study outcomes</h4></div><span class="figure-review-status">Source-checked · Human review recommended</span></header>';
  const sections = evidence.figures.map(fig => {
    const endpoint = fig.primary ? 'Primary endpoint' : 'Secondary endpoint';
    const label = '<div class="figure-subhead"><strong>' + htmlEscape(fig.title || "Study outcome") +
      '</strong><span>' + endpoint + '</span></div>';
    if (fig.type === "finding") {
      return '<section class="figure-item">' + label +
        '<p class="figure-interpretation">' + htmlEscape(fig.finding || "") + '</p>' +
        '<div class="figure-finding-stats">' + htmlEscape(fig.label || "") +
        (fig.p_value ? ' · p = ' + htmlEscape(fig.p_value) : '') + '</div>' +
        (fig.note ? '<p class="figure-caption">' + htmlEscape(fig.note) + '</p>' : '') + '</section>';
    }
    if (fig.type !== "bars" || !Array.isArray(fig.groups)) return "";
    const groups = fig.groups.filter(g => Number.isFinite(Number(g.value)) && Number(g.value) >= 0);
    if (!groups.length) return "";
    const maximum = Math.max(1, ...groups.map(g => Number(g.value)));
    const bars = groups.map(g => {
      const width = Math.round(1000 * Number(g.value) / maximum) / 10;
      return '<div class="figure-bar-row"><div class="figure-bar-label">' + htmlEscape(g.label) + '</div>' +
        '<div class="figure-bar-track"><span class="figure-bar-fill" style="width:' + width + '%"></span></div>' +
        '<div class="figure-bar-value">' + htmlEscape(g.display || g.value) + '</div>' +
        (!compact && g.detail ? '<div class="figure-bar-detail">' + htmlEscape(g.detail) + '</div>' : '') + '</div>';
    }).join('');
    return '<section class="figure-item">' + label + '<div class="figure-bars">' + bars + '</div>' +
      (fig.p_value ? '<div class="figure-pvalue">Between-group p = ' + htmlEscape(fig.p_value) + '</div>' : '') +
      (fig.note ? '<p class="figure-caption">' + htmlEscape(fig.note) + '</p>' : '') + '</section>';
  }).join("");
  return '<div class="published-visual' + (compact ? ' compact' : '') + '">' + head +
    (!compact && evidence.study_meta ? '<p class="figure-study-meta">' + htmlEscape(evidence.study_meta) + '</p>' : '') +
    sections + '<footer><span>' + htmlEscape(evidence.evidence_basis || "Original publication") +
    '</span>' + (source ? '<a href="' + htmlEscape(source) + '" target="_blank" rel="noopener noreferrer">Check source ↗</a>' : '') +
    '</footer></div>';
}
function sourceMetrics(review) {
  if (!Array.isArray(review.metrics) || !review.metrics.length) {
    return '<p class="muted">No outcome comparison passed the source-quotation verification gate. The primary publication should be consulted for numerical results.</p>';
  }
  return review.metrics.map((m) => {
    const a = Number(m.intervention), b = Number(m.comparator);
    if (!Number.isFinite(a) || !Number.isFinite(b)) return "";
    const max = Math.max(1, a, b);
    const label = htmlEscape(m.label || "Outcome comparison");
    const unit = htmlEscape(m.unit || "");
    return '<div class="outcome-graphic"><h4>' + label + '</h4>' +
      '<div class="outcome-row"><span>Intervention</span><div class="outcome-track"><i style="width:' + pct(a,max) + '%"></i></div><strong>' + a + unit + '</strong></div>' +
      '<div class="outcome-row"><span>Comparator</span><div class="outcome-track"><i class="comparator" style="width:' + pct(b,max) + '%"></i></div><strong>' + b + unit + '</strong></div>' +
      '<details><summary>Source quotation for verification</summary><p class="source-quote">' + htmlEscape(m.source_quote) + '</p></details>' +
      '<small>AI-extracted values matched to this source quotation. Statistical interpretation requires human review.</small></div>';
  }).join("");
}
function briefPreview(article) {
  const summary = sourceBriefs[String(article.pmid || "")];
  if (!summary) return "";
  const ratio = (summary.ratio_intervals || []).find(m =>
    [m.lower,m.estimate,m.upper].every(x => Number.isFinite(Number(x)) && Number(x) > 0) &&
    Number(m.lower) <= Number(m.estimate) && Number(m.estimate) <= Number(m.upper) &&
    Number(m.upper) < 100
  );
  const title = '<div class="mini-brief-head"><strong>Results in the published abstract</strong>' +
    '<small>Automated source excerpt · Verify in full text</small></div>';
  if (ratio) {
    const low = Number(ratio.lower), mid = Number(ratio.estimate), high = Number(ratio.upper);
    const amin = Math.min(low,1) * .83, amax = Math.max(high,1) * 1.17;
    const scale = n => ((n - amin) / (amax - amin)) * 100;
    const p = scale(mid), a = scale(low), b = scale(high), n = scale(1);
    if ([p,a,b,n].every(x=>Number.isFinite(x) && x>=0 && x<=100)) {
      return '<div class="mini-brief">' + title +
        '<div class="mini-ci-name"><strong>' + htmlEscape(ratio.kind) + ' ' + htmlEscape(ratio.estimate) + '</strong>' +
        '<span>95% CI ' + htmlEscape(ratio.lower) + '–' + htmlEscape(ratio.upper) + '</span></div>' +
        '<div class="mini-ci-scale" role="img" aria-label="' +
        htmlEscape(ratio.kind + ' ' + ratio.estimate + ', 95 percent confidence interval ' + ratio.lower + ' to ' + ratio.upper) + '">' +
        '<i class="mini-ci-null" style="left:' + n + '%"></i>' +
        '<i class="mini-ci-range" style="left:' + a + '%;width:' + (b-a) + '%"></i>' +
        '<i class="mini-ci-point" style="left:' + p + '%"></i></div>' +
        '<p class="mini-brief-quote">' + htmlEscape(ratio.source_sentence) + '</p>' +
        '<small>Exact abstract statement. Endpoint and clinical significance not independently verified.</small></div>';
    }
  }
  const excerpts = Array.isArray(summary.statistical_quotes) && summary.statistical_quotes.length
    ? summary.statistical_quotes : (summary.result_quotes || []);
  const quote = excerpts[0];
  if (!quote) {
    return '<div class="mini-brief">' + title +
      '<p>No interpretable comparative result with verified numeric data was found in the indexed excerpt. No effect estimate has been inferred.</p></div>';
  }
  return '<div class="mini-brief">' + title +
    '<blockquote>' + htmlEscape(quote) + '</blockquote>' +
    '<small>Source quotation, not an independently verified primary outcome or treatment conclusion.</small></div>';
}
function dailyVisual(article) {
  return publishedFigure(article, { compact: true }) || briefPreview(article) || abstractSourceEvidence(article);
}
function abstractSourceEvidence(article) {
  const abstract = String(article.abstract || "");
  const parts = abstract.split(/(?<=[.!?])\s+(?=[A-Z])/);
  const hasStat = /(?:\bp\s*(?:=|<|>)\s*(?:0?\.\d+|\d+(?:\.\d+)?)|95%\s*(?:confidence interval|CI)\b)/i;
  const excerpts = parts.filter(part => part.length > 24 && part.length < 500 && hasStat.test(part)).slice(0,2);
  const title = '<div class="abstract-visual-head"><strong>Outcome evidence from indexed abstract</strong><small>Source excerpts · Human verification required</small></div>';
  if (!excerpts.length) return '<div class="abstract-visual">' + title +
    '<p>Quantitative results could not be verified from the available abstract excerpt. No comparison chart, p value, or confidence interval has been inferred.</p></div>';
  return '<div class="abstract-visual">' + title +
    excerpts.map(ex => '<blockquote>' + htmlEscape(ex) + '</blockquote>').join('') +
    '<p>These quotations have not been independently mapped to primary or secondary endpoints. Confirm all statistics in the original paper.</p></div>';
}
function journalClub(article) {
  const review = article.journal_club;
  if (!review || !review.review_status) {
    return '<div class="review-empty"><h4>Full critical appraisal</h4><p>Not yet available. The original paper should be reviewed before making a treatment recommendation.</p></div>';
  }
  const fields = [
    ["Clinical question / PICO", "clinical_question"],
    ["Study design and methods", "study_design"],
    ["Population", "population"],
    ["Intervention", "intervention"],
    ["Comparator", "comparator"],
    ["Primary outcome", "primary_outcome"],
    ["Secondary outcomes", "secondary_outcomes"],
    ["Safety and adverse effects", "safety"],
    ["Statistical interpretation", "statistics"],
    ["Internal validity / risk of bias", "internal_validity"],
    ["Strengths", "strengths"],
    ["Limitations", "limitations"],
    ["External validity", "external_validity"],
    ["ED pharmacist implications", "pharmacist_implications"],
    ["Clinical takeaway", "take_home"],
    ["What remains uncertain", "uncertainties"]
  ];
  return '<div class="ai-review"><div class="ai-warning">AI-generated journal club draft · Human verification required</div>' +
    '<p class="review-basis"><strong>Evidence reviewed:</strong> ' + htmlEscape(review.basis || "Evidence basis not recorded") + '</p>' +
    '<h4>Outcome graphics</h4>' + sourceMetrics(review) +
    '<div class="review-grid">' + fields.map(([label, key]) => '<section><h4>' + htmlEscape(label) +
      '</h4><p>' + htmlEscape(review[key] || "Not reported in available source") + '</p></section>').join("") +
    '</div></div>';
}
function articleDetails(article) {
  const values = article.score_details;
  let breakdown = "";
  if (values) {
    const items = [
      ["ED relevance", values.ed_applicability, 30],
      ["Pharmacotherapy", values.pharmacotherapy, 25],
      ["Practice impact", values.practice_impact, 20],
      ["Evidence", values.evidence_strength, 15],
      ["Novelty proxy", values.novelty_proxy, 10]
    ];
    breakdown = '<h4>Automated screening score</h4><div class="score-breakdown">' +
      items.map(([name, value, max]) => '<span>' + htmlEscape(name) + '<strong>' + htmlEscape(value) + ' / ' + max + '</strong></span>').join("") +
      '</div><p>The score is a rule-based literature triage estimate, not a validated quality assessment or verified measure of clinical importance.</p>';
  }
  const excerpt = article.abstract ? htmlEscape(article.abstract) + (article.abstract_truncated ? "…" : "") : "No source abstract is available in this record.";
  return '<details class="study-expander"><summary class="expand-summary">Open study details and journal club ↓</summary><div class="article-details">' +
    '<span class="detail-pill">' + htmlEscape(article.review_status || "Automated source preview") + '</span>' +
    '<h4 style="margin-top:14px">Source abstract excerpt</h4><p>' + excerpt + '</p>' +
    breakdown + journalClub(article) + '</div></details>';
}
function makeArticleCard(article, position) {
  const link = sourceLink(article);
  const score = Math.max(0, Math.min(100, Number(article.score) || 0));
  const legacy = !article.score_details;
  const shortAbstract = String(article.abstract || "").slice(0, 220);
  return '<article class="article-card"><div class="article-rank">' + String(position + 1).padStart(2, "0") + '</div><div>' +
    '<div class="article-meta"><span class="editorial-design">' + htmlEscape(article.design || "Study type not confirmed") + '</span>' +
    '<span class="topic">' + htmlEscape(article.topic || "Unclassified") + '</span><span class="topic">· ' + htmlEscape(article.design || "Design unverified") + '</span></div>' +
    '<h3>' + htmlEscape(article.title) + '</h3>' +
    '<p class="journal">' + htmlEscape(article.journal || "Journal not supplied") + ' · ' + htmlEscape(formatDate(article.date)) + '</p>' +
    '<p class="abstract-preview">' + (shortAbstract ? htmlEscape(shortAbstract) + (String(article.abstract).length > 220 ? "…" : "") : "Review the original paper for study details and outcomes.") + '</p>' +
    '<div class="article-actions">' + (link ? '<a href="' + htmlEscape(link) + '" target="_blank" rel="noopener noreferrer">View original study ↗</a>' : "") +
    (/^\d+$/.test(String(article.pmid || "")) && /^\d{4}-\d{2}-\d{2}$/.test(String(selectedReport()?.date || "")) ?
      '<a href="issues/' + selectedReport().date + '/#pmid-' + encodeURIComponent(article.pmid) + '">Visual evidence and dated summary →</a>' : "") +
    (article.doi ? '<a href="https://doi.org/' + encodeURIComponent(article.doi).replace("%2F", "/") + '" target="_blank" rel="noopener noreferrer">DOI ↗</a>' : "") +
    (article.pdf_url && /^https:\/\//.test(article.pdf_url) ? '<a class="pdf-link" href="' + htmlEscape(article.pdf_url) + '" target="_blank" rel="noopener noreferrer">PDF ↗</a>' : article.full_text_url && /^https:\/\//.test(article.full_text_url) ? '<a class="pdf-link" href="' + htmlEscape(article.full_text_url) + '" target="_blank" rel="noopener noreferrer">Open full text ↗</a>' : "") +
    '</div>' + dailyVisual(article) + articleDetails(article) + '</div></article>';
}
function renderFeatured(report) {
  const featured = report?.articles?.find(a => editorialVisuals[String(a.pmid || "")]) || report?.articles?.[0];
  if (!featured) {
    byId("featured").innerHTML = '<div class="empty-state"><h3>No treatment studies selected for this issue</h3><p>The issue archive and source literature remain available. Check search status before interpreting an empty issue.</p></div>';
    return;
  }
  const link = sourceLink(featured);
  const published = editorialVisuals[String(featured.pmid || "")];
  byId("featured").innerHTML =
    '<div class="feature-top"><span class="feature-eyebrow">FEATURED STUDY</span><span class="feature-topic">' + htmlEscape(featured.topic) + '</span></div>' +
    '<h3>' + htmlEscape(featured.title) + '</h3>' +
    '<p class="journal">' + htmlEscape(featured.journal || "Journal not supplied") + ' · ' +
      htmlEscape(formatDate(featured.date)) + ' · ' + htmlEscape(featured.design || "Study type not confirmed") + '</p>' +
    (published?.key_finding ?
      '<p class="feature-finding"><strong>Reported findings</strong>' + htmlEscape(published.key_finding) + '</p>' :
      '<p class="feature-finding"><strong>Why it is included</strong>Acute medication treatment question selected by title/abstract screening. Outcomes have not yet been independently reviewed.</p>') +
    dailyVisual(featured) +
    '<div class="feature-actions">' +
    (link ? '<a class="primary-link" href="' + htmlEscape(link) + '" target="_blank" rel="noopener noreferrer">Read the study ↗</a>' : "") +
    '<a class="secondary-link" href="#archive">Browse the reading list ↓</a></div>';
}
function renderTopics(articles) {
  const counts = {};
  articles.forEach((a) => { counts[a.topic || "Other EM pharmacotherapy"] = (counts[a.topic || "Other EM pharmacotherapy"] || 0) + 1; });
  const sorted = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  byId("topic-chart").innerHTML = '<div class="mini-heading"><span class="kicker">THE SIGNAL</span><h3>Topics at a glance</h3></div>' +
    (sorted.length ? sorted.slice(0, 6).map(([topic, n]) =>
      '<div class="topic-bar-row"><span>' + htmlEscape(topic) + '</span><div class="topic-bar"><i style="width:' + pct(n, sorted[0][1]) + '%"></i></div><strong>' + n + '</strong></div>'
    ).join("") : '<p class="muted">No selected articles for this day.</p>');
  byId("radar-grid").innerHTML = clinicalTopics.filter(([topic]) => topic !== "Other EM pharmacotherapy")
    .map(([topic, symbol]) => '<button class="radar-item" type="button" data-topic="' + htmlEscape(topic) + '"><span class="radar-icon" aria-hidden="true">' + symbol + '</span>' +
      '<span><strong>' + htmlEscape(topic) + '</strong><small>' + (counts[topic] || 0) + ' selected today</small></span></button>').join("");
  byId("radar-grid").querySelectorAll("[data-topic]").forEach((button) => {
    button.addEventListener("click", () => {
      state.topic = button.getAttribute("data-topic");
      byId("topic-filter").value = state.topic;
      state.visible = 8;
      renderArticles();
      document.getElementById("archive").scrollIntoView({ behavior: "smooth" });
    });
  });
}
function selectIssue(date) {
  if (!state.reports.some((report) => report.date === date)) return false;
  state.date = date;
  state.visible = 8;
  state.topic = "";
  state.search = "";
  state.priority = 0;
  byId("search").value = "";
  byId("topic-filter").value = "";
  byId("date-filter").value = date;
  render();
  // A direct link to a dated issue can be bookmarked or shared.
  const url = new URL(window.location.href);
  url.searchParams.set("issue", date);
  window.history.replaceState({}, "", url);
  return true;
}
function renderIssueArchive() {
  const sorted = [...state.reports].sort((a,b) => b.date.localeCompare(a.date));
  const i = sorted.findIndex(r => r.date === state.date);
  byId("issue-calendar").value = state.date;
  byId("issue-calendar").min = sorted[sorted.length - 1]?.date || "";
  byId("issue-calendar").max = sorted[0]?.date || "";
  byId("previous-issue").disabled = i === sorted.length - 1 || i < 0;
  byId("next-issue").disabled = i === 0 || i < 0;
  byId("issue-strip").innerHTML = sorted.map(report => {
    const n = (report.articles || []).length;
    const isActive = report.date === state.date;
    return '<button type="button" class="issue-tile' + (isActive ? ' active' : '') +
      '" data-date="' + htmlEscape(report.date) + '" aria-current="' + (isActive ? "date" : "false") + '">' +
      '<span>' + htmlEscape(formatDate(report.date)) + '</span>' +
      '<strong>' + n + ' treatment' + (n === 1 ? '' : 's') + '</strong>' +
      '<small>' + (report.secondary_articles || []).length + ' other studies</small></button>';
  }).join("");
  byId("issue-strip").querySelectorAll("button[data-date]").forEach(btn => {
    btn.addEventListener("click", () => selectIssue(btn.getAttribute("data-date")));
  });
}
function renderSecondary() {
  const items = secondaryArticles();
  byId("secondary-count").textContent = items.length + " broader research items";
  byId("secondary-counter").textContent = "(" + items.length + ")";
  byId("secondary-list").innerHTML = items.length
    ? items.map((a, i) => makeArticleCard(a, i)).join("")
    : '<div class="empty-state">No additional research articles were selected for this issue.</div>';
}
function renderArticles() {
  const list = filteredArticles();
  byId("results-label").textContent = fmtNumber(list.length) + " matching articles";
  byId("article-list").innerHTML = list.length ? list.slice(0, state.visible).map((a, i) => makeArticleCard(a, i)).join("") :
    '<div class="empty-state">No articles match these filters. Clear your search, select another date, or choose all topics.</div>';
  byId("load-more").hidden = list.length <= state.visible;
  byId("title-list").innerHTML = list.map((a) => "<li>" + htmlEscape(a.title) + "</li>").join("");
}
function render() {
  const report = selectedReport();
  const articles = report?.articles || [];
  const legacy = !report || !report.screening_version;
  byId("hero-date").textContent = report ? "Issue: " + formatDate(report.date) : "No reports available";
  byId("stat-screened").textContent = report && typeof report.records_unique === "number" ? fmtNumber(report.records_unique) : "—";
  byId("stat-selected").textContent = fmtNumber(articles.length);
  byId("stat-topics").textContent = fmtNumber(new Set(articles.map((a) => a.topic)).size);
  const incomplete = report?.search_status === "Search incomplete" || Boolean(report?.failed_topics?.length);
  byId("run-health").textContent = legacy ? "Older issue" : (report.search_status || (incomplete ? "Search incomplete" : "Search completed"));
  const now = new Intl.DateTimeFormat("en-US", {timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23"}).formatToParts(new Date());
  const part = type => now.find(p => p.type === type)?.value;
  const localDate = part("year") + "-" + part("month") + "-" + part("day");
  const latest = state.reports[0]?.date;
  const stale = report?.date === latest && latest < localDate && Number(part("hour")) >= 10;
  if (stale) byId("run-health").textContent = "Update overdue";
  byId("data-note").textContent = (stale ? "Today's issue has not been published yet. Last published: " + latest + ". " : "") + (report?.note || "No reports available yet.");
  renderFeatured(report);
  renderTopics(articles);
  renderArticles();
  renderSecondary();
  renderIssueArchive();
}
function init(reports) {
  state.reports = reports;
  const requestedDate = new URL(window.location.href).searchParams.get("issue");
  state.date = reports.some(r => r.date === requestedDate) ? requestedDate : (reports[0]?.date || "");
  byId("date-filter").innerHTML = reports.map((r) => '<option value="' + htmlEscape(r.date) + '">' + htmlEscape(formatDate(r.date)) + '</option>').join("");
  byId("date-filter").value = state.date;
  const topics = new Set(reports.flatMap((r) => (r.articles || []).map((a) => a.topic).filter(Boolean)));
  byId("topic-filter").innerHTML = '<option value="">All topics</option>' +
    [...topics].sort().map((t) => '<option value="' + htmlEscape(t) + '">' + htmlEscape(t) + '</option>').join("");
  render();
  // Remove the static safety-net only after the complete issue has rendered.
  // If app.js fails or the JSON request fails, readers still see real studies.
  byId("static-preview")?.remove();
}
byId("search").addEventListener("input", (ev) => { state.search = ev.target.value; state.visible = 8; renderArticles(); });
byId("date-filter").addEventListener("change", (ev) => selectIssue(ev.target.value));
byId("issue-calendar").addEventListener("change", (ev) => {
  if (!selectIssue(ev.target.value)) {
    byId("issue-calendar").value = state.date;
    window.alert("There is no published issue for that date. Choose one of the available archive cards.");
  }
});
byId("previous-issue").addEventListener("click", () => {
  const index = state.reports.findIndex(r => r.date === state.date);
  if (index >= 0 && index < state.reports.length - 1) selectIssue(state.reports[index + 1].date);
});
byId("next-issue").addEventListener("click", () => {
  const index = state.reports.findIndex(r => r.date === state.date);
  if (index > 0) selectIssue(state.reports[index - 1].date);
});
byId("topic-filter").addEventListener("change", (ev) => { state.topic = ev.target.value; state.visible = 8; renderArticles(); });
byId("load-more").addEventListener("click", () => { state.visible += 12; renderArticles(); });
byId("copy-titles").addEventListener("click", async () => {
  const text = filteredArticles().map((a, i) => (i + 1) + ". " + a.title).join("\n");
  try { await navigator.clipboard.writeText(text); byId("copy-titles").textContent = "Copied!"; }
  catch { byId("copy-titles").textContent = "Copy not available"; }
});
byId("theme-button").addEventListener("click", () => {
  document.body.classList.toggle("dark");
  try { localStorage.setItem("push-dose-theme", document.body.classList.contains("dark") ? "dark" : "light"); } catch {}
});
try { if (localStorage.getItem("push-dose-theme") === "dark") document.body.classList.add("dark"); } catch {}
fetch("./reports.json", { cache: "no-store" })
  .then((res) => { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
  .then((data) => init(Array.isArray(data.reports) ? data.reports : []))
  .catch((error) => { console.error("Literature report load/render error:", error); byId("run-health").textContent = "Data unavailable"; byId("data-note").textContent = "Could not load reports.json. Check the latest GitHub Actions run or access the published GitHub Pages website."; byId("article-list").innerHTML = '<div class="empty-state">The article database is temporarily unavailable.</div>'; });


function renderNextDose(data) {
  const studies = Array.isArray(data.studies) ? data.studies : [];
  byId("trial-summary").textContent = "Registry snapshot: " + formatDate(data.as_of) +
    " · " + studies.length + " selected trials · " + (data.successful_queries || 0) + "/" +
    (data.attempted_queries || 0) + " searches succeeded";
  byId("trial-grid").innerHTML = studies.length ? studies.map(study => {
    const status = String(study.status || "").replace(/_/g, " ").toLowerCase();
    const phase = Array.isArray(study.phase) && study.phase.length ?
      study.phase.join(" / ").replace(/PHASE/g, "Phase ").replace(/_/g, " ") : "Phase not listed";
    const meds = (study.interventions || []).slice(0, 4).map(i => htmlEscape(i.name)).join(", ");
    const complete = study.primary_completion_date ?
      htmlEscape(study.primary_completion_date) +
      (study.primary_completion_date_type === "ESTIMATED" ? " (estimated)" : " (registry date)") :
      "Not listed";
    const id = /^NCT\d{8}$/.test(study.nct_id || "") ? study.nct_id : "";
    const url = id ? "https://clinicaltrials.gov/study/" + id : "";
    return '<article class="trial-card"><div class="trial-card-top"><span class="trial-status">' +
      htmlEscape(status) + '</span><small>' + htmlEscape(id) + '</small></div>' +
      '<h3>' + htmlEscape(study.title) + '</h3>' +
      '<p class="trial-meta">' + htmlEscape(study.topic || "EM research") + ' · ' + htmlEscape(phase) + '</p>' +
      '<dl><div><dt>Investigational medications</dt><dd>' + (meds || "Not listed") + '</dd></div>' +
      '<div><dt>Primary completion</dt><dd>' + complete + '</dd></div>' +
      '<div><dt>Target enrollment</dt><dd>' + htmlEscape(study.enrollment ?? "Not listed") +
      (study.enrollment_type === "ESTIMATED" ? " (estimated)" : "") + '</dd></div></dl>' +
      (url ? '<a href="' + url + '" target="_blank" rel="noopener noreferrer">View registered trial ↗</a>' : "") +
      '</article>';
  }).join("") : '<div class="empty-state">No selected active medication trials in the current registry snapshot.</div>';
}
fetch("./briefs.json", { cache: "no-store" })
  .then(r=>{ if (!r.ok) throw new Error("HTTP "+r.status); return r.json(); })
  .then(data=>{
    sourceBriefs = data && typeof data.briefs === "object" ? data.briefs : {};
    if (state.reports.length) render();
  })
  .catch(() => { /* Use indexed abstracts already in reports.json. */ });

fetch("./visuals.json", { cache: "no-store" })
  .then(res => { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
  .then(data => {
    editorialVisuals = (data && typeof data.articles === "object" && data.articles) || {};
    if (state.reports.length) render();
  })
  .catch(() => { /* Keep the literature view functional without curated figures. */ });

fetch("./trials.json", { cache: "no-store" })
  .then(res => { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
  .then(renderNextDose)
  .catch(() => {
    byId("trial-summary").textContent = "Registry snapshot unavailable";
    byId("trial-grid").innerHTML = '<div class="empty-state">Next Dose is not yet populated. The first ClinicalTrials.gov update may still be running. <a href="https://clinicaltrials.gov/" target="_blank" rel="noopener noreferrer">Explore the source registry ↗</a></div>';
  });
