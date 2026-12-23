"use strict";
const byId = (id) => document.getElementById(id);
const htmlEscape = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clinicalTopics = [
  ["Resuscitation", "✚"], ["Toxicology", "⚗"], ["Cardiology", "♥"],
  ["Neurology", "◉"], ["Infectious disease", "◇"], ["Trauma", "✱"],
  ["Sedation & RSI", "◌"], ["Endocrine", "◈"], ["Medication safety", "✓"],
  ["Pediatrics", "✧"], ["Psychiatry", "◎"], ["Other EM pharmacotherapy", "●"]
];
const state = { reports: [], visible: 8, topic: "", search: "", date: "", priority: 0, design: "" };
const publishedPage = "https://pubmed.ncbi.nlm.nih.gov/";
let editorialVisuals = {};
let sourceBriefs = {};
let featureFigures = {};
let pdfManifest = {};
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
      (!state.design || normalizedDesign(article) === state.design) &&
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
  return publishedFigure(article, { compact: true }) || featureGraphic(article, 2) || briefPreview(article) || abstractSourceEvidence(article);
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
function normalizedDesign(article) {
  const design = String(article.study_type || article.design || "");
  const title = plainText(article.title).toLowerCase();
  if (/meta.analysis/.test(title) || /meta.analysis/i.test(design)) return "Meta-analysis";
  if (/systematic review/.test(title) || /systematic review/i.test(design)) return "Systematic review";
  if (/case report/.test(title) || /case report/i.test(design)) return "Case report";
  if (/rationale and design|study protocol|trial protocol/i.test(title)) return "Study protocol";
  if (/retrospective|observational|cohort/i.test(title)) return "Observational study";
  if (/randomi[sz]ed/i.test(design)) return "Randomized trial";
  return design || "Study type not confirmed";
}
function plainText(value) { return String(value || "").replace(/<\/?(?:i|b|em|strong|sup|sub)>/gi, ""); }
function readerControls(article) { return window.PDEReader?.controls(article) || ""; }
function readingMinutes(article) {
  const words = String(article.abstract || "").trim().split(/\s+/).filter(Boolean).length;
  return words ? Math.max(1, Math.ceil(words / 200)) + " min abstract read" : "";
}
function studyHref(article, prefix = "") {
  const id = String(article.pmid || "");
  return /^\d+$/.test(id) ? prefix + "study/?pmid=" + id : sourceLink(article);
}
function displayTitle(article) { return htmlEscape(plainText(article.title) || "Untitled study"); }
function olderEvidence(article, issueDate) {
  const date = String(article.date || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{4}-\d{2}-\d{2}$/.test(issueDate || "")) return false;
  return (Date.parse(issueDate) - Date.parse(date)) / 86400000 > 30;
}
function featureOrder(articles, date) {
  // Preserve all archived articles. On older issues prioritize recent, clearly drug-related evidence.
  const low = a => olderEvidence(a,date) || /reflexology|acupuncture|drug.coated balloon|urethral dilation|rationale and design|oxygen therapy during mechanical ventilation/i.test(a.title||"");
  return [...articles].sort((a,b)=>Number(low(a))-Number(low(b)) || (Number(b.score)||0)-(Number(a.score)||0) || String(b.date||"").localeCompare(String(a.date||"")));
}
function articleDateLabel(article) {
  if (article.date && article.date>state.date)return "Journal date "+formatDate(article.date);
  return (olderEvidence(article, state.date) ? "Earlier publication · " : "Published ") + formatDate(article.date);
}
// Signed differences and ratios share one axis per endpoint. Never infer a
// confidence level, comparator, direction of benefit or denominator.
function clinicalPlot(f, article) {
  const rows=f.rows, ratio=f.type==='interval';
  if(!Array.isArray(rows)||!rows.length || !f.title || !f.unit || !f.note ||
    !rows.every(r=>r.label && [r.low,r.value,r.high].every(Number.isFinite) &&
      r.low<=r.value && r.value<=r.high && (!ratio||r.low>0)))return "";
  const ref=ratio?1:0;
  const min=Math.min(ref,...rows.map(r=>r.low)),max=Math.max(ref,...rows.map(r=>r.high));
  if(max<=min)return "";
  const step=10**Math.floor(Math.log10((max-min)/2));
  if(!Number.isFinite(step)||step<=0)return "";
  const tick=[1,2,5,10].map(x=>x*step).find(x=>(max-min)/x<=4);
  const lo=Math.floor((min-ref)/tick),hi=Math.ceil((max-ref)/tick);
  if(!Number.isFinite(hi-lo)||hi<=lo||hi-lo>8)return "";
  const start=ratio?Math.max(0,ref+lo*tick):ref+lo*tick;
  const end=ref+hi*tick;
  const x=v=>100*(v-start)/(end-start);
  const e=htmlEscape;
  const ticks=Array.from({length:hi-lo+1},(_,i)=>i+lo).filter(i=>ref+i*tick>=start);
  const lines=ticks.map(i=>`<i class="gridline ${i===0?'null':''}" style="left:${x(ref+i*tick)}%"></i>`).join('');
  return `<figure class="feature-graphic forest"><div class="graphic-top"><span>${e(f.basis||'Study results')}</span><span>Abstract data</span></div>
    <h4>${e(f.title)}</h4><p class="measure">${e(f.measure||f.unit)} · ${e(f.interval||'95% CI')}</p>
    ${rows.map(r=>`<div class="plot-label"><span>${e(r.label)}</span><strong>${r.value} <small>(${r.low} to ${r.high})</small></strong></div>
      <div class="plot" aria-hidden="true">${lines}<b style="left:${x(r.low)}%;width:${x(r.high)-x(r.low)}%"></b><s style="left:${x(r.value)}%"></s></div>`).join('')}
    <div class="ticks" aria-hidden="true">${ticks.map(i=>`<span style="left:${x(ref+i*tick)}%">${+((ref+i*tick).toPrecision(6))}</span>`).join('')}</div>
    <figcaption>${e(f.note)} <a href="${e(sourceLink(article))}">Source ↗</a></figcaption>
    ${f.quote?'<details><summary>View source statement</summary><p>'+e(f.quote)+'</p></details>':''}</figure>`;
}

// For source-reported longitudinal outcomes and NNT/NNH, display only
// explicitly supplied timepoints and estimates. Do not interpolate or
// derive a treatment threshold from rounded percentages.
function observedSeries(f,article) {
  const e=htmlEscape;
  if(!f.title||!f.note||!f.unit||!f.basis||!f.rows?.length||!sourceLink(article))return "";
  const counts=f.type==="number-needed";
  if(!counts && f.type!=="timepoints")return "";
  if(counts && !["NNT","NNH"].includes(f.unit))return "";
  if(f.rows.some(r=>!r.label||!r.period||!Number.isFinite(r.value)||(counts&&r.value<1)))return "";
  const low=Math.min(0,...f.rows.map(r=>r.value)),high=Math.max(0,...f.rows.map(r=>r.value));
  if(high===low)return "";
  const pos=v=>100*(v-low)/(high-low);
  const rows=f.rows.map(r=>`<div class="series-row">
    <span>${e(r.period)} · ${e(r.label)}${Number.isInteger(r.n)&&r.n>0?' (n = '+r.n+')':''}</span>
    <strong>${r.value} ${e(f.unit)}</strong>
    ${counts?'':`<div class="series-scale" aria-hidden="true"><b style="left:${Math.min(pos(0),pos(r.value))}%;width:${Math.abs(pos(0)-pos(r.value))}%"></b></div>`}
    </div>`).join('');
  return `<figure class="feature-graphic"><div class="graphic-top">${e(f.basis)}</div><h4>${e(f.title)}</h4>
    ${rows}${counts?'':`<div class="feature-axis"><span>${low}</span><span>${high}</span></div>`}
    <figcaption>${e(f.note)} <a href="${e(sourceLink(article))}">Source ↗</a></figcaption></figure>`;
}

function featureGraphic(article, position, additional) {
  const feature = featureFigures[String(article.pmid || "")];
  let figure = additional || feature?.figure;
  if (additional && (!Array.isArray(additional.rows)||!additional.rows.length))return "";
  if (!figure || !Array.isArray(figure.rows) || !figure.rows.length) {
    const evidence = editorialVisuals[String(article.pmid || "")];
    const brief = sourceBriefs[String(article.pmid || "")];
    const curated = (evidence?.figures || []).find(f=>f.type==="bars" && f.groups?.length && f.groups.every(g=>Number.isFinite(g.value)&&g.value>=0));
    const interval = (brief?.ratio_intervals || []).find(m=>[m.lower,m.estimate,m.upper].every(x=>Number.isFinite(x)&&x>0)&&m.lower<=m.estimate&&m.estimate<=m.upper&&m.upper<100);
    if (curated) {
      figure = {type:"bars",title:curated.title,unit:curated.unit && curated.unit!=="%"?" "+curated.unit:curated.unit,max:Math.max(1,...curated.groups.map(g=>g.value)),rows:curated.groups,basis:"Source-traced results",note:(curated.primary?"Primary endpoint. ":"Secondary endpoint. ")+(curated.p_value?"Reported p = "+curated.p_value+". ":"")+(curated.note||"")};
    } else if (interval) {
      figure = {type:"interval",title:"Reported effect estimate",unit:interval.kind,rows:[{label:"Abstract estimate",value:interval.estimate,low:interval.lower,high:interval.upper}],note:"Automated extraction of a reported ratio and 95% CI. Confirm the endpoint and interpretation in the source.",quote:interval.source_sentence};
    } else {
      const quote = position < 2 && (brief?.statistical_quotes || []).find(q=>q.length>=25&&q.length<=380);
      return quote ? '<figure class="feature-graphic feature-light feature-quotation"><div class="graphic-top"><span>From the abstract</span><span>Source excerpt</span></div><blockquote>'+htmlEscape(quote)+'</blockquote><figcaption>Exact source statement. Verify endpoint and methods in the publication. <a href="'+htmlEscape(sourceLink(article))+'" target="_blank" rel="noopener noreferrer">Source ↗</a></figcaption></figure>' : "";
    }
  }
  if (["interval","difference"].includes(figure.type)) return clinicalPlot(figure,article);
  if(["number-needed","timepoints"].includes(figure.type))return observedSeries(figure,article);
  const rows = figure.rows;
  const metric = htmlEscape(figure.unit || "");
  const format = value => htmlEscape(String(value));
  let body = "";
  if (figure.type === "bars" && Number(figure.max)>0 && rows.every(r=>Number.isFinite(r.value)&&r.value>=0&&r.value<=figure.max)) {
    body = '<div class="feature-bars">'+rows.map((r,i)=>'<div class="feature-row"><div class="feature-row-label"><span>'+htmlEscape(r.label)+(Number.isInteger(r.n)&&r.n>0?' (n = '+r.n+')':'')+'</span><strong>'+format(r.value)+metric+'</strong></div><div class="feature-track"><i style="width:'+((r.value/figure.max)*100).toFixed(2)+'%"></i></div></div>').join("")+'</div><div class="feature-axis"><span>0'+metric+'</span><span>'+format(figure.max)+metric+'</span></div>';
  } else return "";
  return '<figure class="feature-graphic '+(position===0?'feature-dark':'feature-light')+'"><div class="graphic-top"><span>Study results</span><span>'+htmlEscape(figure.basis || "Abstract data")+'</span></div><h4>'+htmlEscape(figure.title)+'</h4>'+body+'<figcaption>'+htmlEscape(figure.note)+' <a href="'+htmlEscape(sourceLink(article))+'" target="_blank" rel="noopener noreferrer">Source ↗</a></figcaption>'+(figure.quote?'<details class="feature-source-quote"><summary>Quoted abstract statement</summary><p>'+htmlEscape(figure.quote)+'</p></details>':"")+'</figure>';
}
function articlePDFLinks(article, prefix = "") {
  const id=String(article.pmid || "");
  const entry=pdfManifest[id] || {};
  const safeURL=value=>{try{const u=new URL(value);return u.protocol==="https:"&&!u.username&&!u.password?u.href:"";}catch{return "";}};
  if(entry.status==="retracted")return "";
  if(/^\d+$/.test(id)&&entry.status==="stored"&&/^[0-9a-f]{64}$/.test(entry.sha256||"")&&entry.bytes>0) {
    return '<a class="article-pdf-link" href="'+prefix+'pdfs/files/'+id+'.pdf" target="_blank" rel="noopener noreferrer" title="Open stored original article PDF">PDF ↗</a>';
  }
  const pdf=safeURL(entry.source_pdf)||safeURL(article.pdf_url);
  if(pdf)return '<a class="article-pdf-link" href="'+htmlEscape(pdf)+'" target="_blank" rel="noopener noreferrer" title="Open the indexed PDF at its source">PDF ↗</a>';
  const full=safeURL(article.full_text_url);
  return full?'<a class="article-fulltext-link" href="'+htmlEscape(full)+'" target="_blank" rel="noopener noreferrer">Full text ↗</a>':"";
}
function makeArticleCard(article, position, secondary = false) {
  const source = sourceLink(article);
  const study = studyHref(article);
  const excerpt = plainText(article.abstract).trim();
  const featured = position === 0 && !secondary;

  const feature = featureFigures[String(article.pmid || "")];
  const conclusion=excerpt.match(/\bCONCLUSIONS?(?: AND RELEVANCE)?:\s*([^]+?)(?: (?:TRIAL REGISTRATION|PROSPERO REGISTRATION NUMBER|FUNDING):|$)/)?.[1];
  const limit=featured ? 320 : 190;
  const cut = excerpt.length > limit ? excerpt.slice(0, limit).replace(/\s+\S*$/, "") + "…" : excerpt;
  const minutes=readingMinutes(article);
  const figure = featured ? featureGraphic(article, position) : "";
  const extra = !secondary && !figure ? '<details class="outcome-disclosure"><summary>Reported results &amp; figures</summary>' + dailyVisual(article) + '</details>' : "";
  const older = olderEvidence(article,state.date);
  const byline = [article.journal?.replace(/^JAMA pediatrics$/i,"JAMA Pediatrics") || "Journal not supplied",articleDateLabel(article),minutes].filter(Boolean).map(htmlEscape).join(" · ");
  return '<article class="article-card' + (featured ? ' lead-study first-story' : ' compact-study') +
    (position === 1 && !secondary ? ' second-story' : '') + (figure ? ' has-feature-graphic' : '') + (window.PDEReader?.isRead(article.pmid) ? ' has-been-read' : '') + '">' +
    '<div class="story-copy"><div class="article-meta"><span class="story-topic">' + htmlEscape(older ? "Second Look" : article.topic || "Acute care") + '</span><span class="meta-dot"></span><span>' + htmlEscape(normalizedDesign(article)) + '</span></div>' +
    '<h3>' + (study ? '<a href="' + htmlEscape(study) + '" title="' + displayTitle(article) + '">' + htmlEscape(plainText(article.title)) + '</a>' : htmlEscape(plainText(article.title))) + '</h3>' +
    '<p class="journal">' + byline + '</p>' +
    ((feature?.deck || cut) ? '<p class="abstract-preview">' + htmlEscape(feature?.deck || (conclusion?.length<=360 ? conclusion : cut)) + '</p>' : '<p class="abstract-preview">Abstract unavailable. Consult the original publication.</p>') +
    (feature?.implication?'<p class="context"><strong>ED perspective</strong> '+htmlEscape(feature.implication)+'</p>':'') +
    '<div class="article-actions">' + (study ? '<a class="study-link" href="' + htmlEscape(study) + '">Study summary →</a>' : "") +
    (source ? '<a href="' + htmlEscape(source) + '" target="_blank" rel="noopener noreferrer">Original article ↗</a>' : "") + articlePDFLinks(article) + readerControls(article) + '</div></div>' +
    figure + extra + '</article>';
}
function selectIssue(date) {
  if (!state.reports.some(report => report.date === date)) return false;
  state.date = date; state.visible = 8; state.topic = ""; state.search = ""; state.design = "";
  byId("search").value = ""; byId("topic-filter").value = ""; byId("design-filter").value = "";
  byId("date-filter").value = date;
  render();
  const url = new URL(window.location.href); url.searchParams.set("issue", date);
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
  byId("issue-strip").innerHTML = sorted.slice(0,5).map(report =>
    '<button type="button" class="issue-tile' + (report.date === state.date ? ' active' : '') + '" data-date="' + htmlEscape(report.date) +
    '" aria-current="' + (report.date === state.date ? "date" : "false") + '"><span>' + htmlEscape(formatDate(report.date)) +
    '</span><small>' + (report.articles || []).length + ' studies</small></button>').join("");
  byId("issue-strip").querySelectorAll("button[data-date]").forEach(btn => btn.addEventListener("click", () => selectIssue(btn.getAttribute("data-date"))));
}
function renderSecondary() {
  const items = secondaryArticles();
  byId("secondary-count").textContent = items.length + " additional papers";
  byId("secondary-counter").textContent = "(" + items.length + ")";
  byId("secondary-list").innerHTML = items.length ? items.map((a,i) => makeArticleCard(a,i,true)).join("") : '<p class="empty-state">No additional studies selected.</p>';
}
// Edition engraving. Draw a closed braid of projected elliptical sections,
// ordered by depth. Geometry is ornamental and independent of clinical data.
function engraving(seed) {
  const paths=[];
  const tau=2*Math.PI;
  const n=320;
  const phase=(Number(seed.slice(-2))%8)*.13;
  const curve=t=>[Math.sin(t)+1.9*Math.sin(2*t+phase),Math.cos(t)-1.9*Math.cos(2*t+phase),-Math.sin(3*t+phase)];
  for(let i=0;i<n;i++){
    const t=i*tau/n,[x,y,z]=curve(t),[a,b,c]=curve(t+.001);
    const angle=Math.atan2(b-y,a-x)*180/Math.PI;
    const depth=Math.abs(c-z)/Math.hypot(a-x,b-y,c-z);
    const radius=57+12*Math.sin(3*t+.4);
    paths.push({z,svg:`<ellipse transform="translate(${(310+x*82).toFixed(1)} ${(283+y*78).toFixed(1)}) rotate(${angle.toFixed(1)})" rx="${Math.max(1,radius*depth).toFixed(1)}" ry="${radius.toFixed(1)}" stroke="hsl(${18+Math.round(z*5)} 100% ${Math.round(64+z*13)}%)"/>`});
  }
  return `<svg aria-hidden="true" class="engraving" viewBox="0 0 620 560"><g transform="rotate(-23 310 280)" fill="#0d2936" stroke-width="1.45">${paths.sort((a,b)=>a.z-b.z).map(p=>p.svg).join('')}</g></svg>`;
}
function arrangeEdition(){
  const one=s=>document.querySelector(s);
  const lead=one('#article-list .lead-study');
  const report=selectedReport();
  if(!report)return;
  const stamp=report.date;
  one('#hero-date').textContent=new Date(stamp+'T12:00:00Z').toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric',year:'numeric',timeZone:'UTC'});
  const first=lead?.querySelector('h3 a');
  const copy=lead?.querySelector('.story-copy');
  if(!copy||!first)return;
  const id=new URL(first.href).searchParams.get('pmid');
  const title=first.textContent;
  const question={
    '43222190':'Can vitamin C and hydrocortisone reverse pediatric septic shock faster?',
    '42901749':'Does dispensing medication in the ED reduce return visits?',
    '43219946':'Early antibiotics and cardiac dysfunction in sepsis',
    '43223534':'How do medications affect trauma drug screens?',
    '43219942':'Comparing postoperative analgesia after cesarean delivery',
    '43225125':'Two approaches to treating acute hyperkalemia'
  }[id]||featureFigures[id]?.headline;
  if(question)first.textContent=question;
  if(first.textContent.length>110)first.classList.add('long-title');
  const fig=lead.querySelector('figure');
  const extra=lead.querySelector('.outcome-disclosure');
  const plate=document.createElement('div');
  plate.className='plate';
  plate.innerHTML=engraving(stamp);
  lead.prepend(plate);
  const notes=document.createElement('section');
  notes.className='findings';
  notes.innerHTML='<div class="tag">Study record</div>';
  const citation=document.createElement('a');
  citation.href=first.href;
  citation.textContent=title;
  notes.append(citation,copy.querySelector('.journal'));
  const context=copy.querySelector('.context');
  if(context)notes.append(context);
  if(fig){
    notes.append(fig);
    const toggle=document.createElement('div');
    toggle.className='plate-switch';
    toggle.innerHTML='<button type="button" aria-pressed="true">Cover</button><button type="button" aria-pressed="false">Study figure</button>';
    const figureCopy=fig.cloneNode(true);
    figureCopy.hidden=true;
    plate.append(figureCopy,toggle);
    const switchTo=active=>{
      plate.querySelector('svg').style.display=active?'none':'block';
      figureCopy.hidden=!active;
      Array.from(toggle.children).forEach((button,i)=>button.setAttribute('aria-pressed',String(i===Number(active))));
    };
    toggle.onclick=e=>{if(e.target.tagName==='BUTTON')switchTo(e.target===toggle.lastElementChild)};
    const small=matchMedia('(max-width:940px)');
    small.onchange=()=>{if(small.matches)switchTo(false)};
  }
  if(extra)notes.append(extra);
  const panel=document.createElement('div');
  panel.className='edition-body';
  const rest=one('#article-list .following');
  lead.after(panel);
  panel.append(notes,rest);
  if(!rest.children.length)panel.classList.add('solo');
  const actions=copy.querySelector('.article-actions');
  const read=actions.querySelector('.study-link');
  if(read)read.textContent='Read study →';
  const jump=document.createElement('a');
  jump.href='#evidence';
  notes.id='evidence';
  jump.textContent=fig?'View results ↓':'Study record ↓';
  if(read)read.after(jump);
  for(const link of actions.querySelectorAll('a[target]'))notes.append(link);
  const h=rest.querySelector('.continued');
  if(h)h.textContent='In this edition';
}

function renderArticles() {
  const list = featureOrder(filteredArticles(), state.date);
  byId("results-label").textContent = list.length===allArticles().length?"":fmtNumber(list.length)+" matching";
  byId("article-list").innerHTML = list.length ? makeArticleCard(list[0],0) +
    '<div class="following">'+(list.length>1?'<h2 class="continued">Also in this issue</h2>':'')+
    list.slice(1,state.visible).map((a,i)=>makeArticleCard(a,i+1)).join("")+'</div>'  :
    '<p class="empty-state">' + (allArticles().length ? 'No studies match these filters. Try another topic or search the full archive.' : 'No treatment studies were selected for this issue. Check search coverage and additional research below.') + '</p>';
  if(document.querySelector)arrangeEdition();
  byId("load-more").hidden = list.length <= state.visible;
  window.PDEReader?.update();
}
function render() {
  const report = selectedReport(); const articles = report?.articles || [];
  const pdfLink=byId("issue-pdf-link"); if (pdfLink && report?.date) pdfLink.href="pdfs/#date-"+report.date;
  byId("hero-date").textContent = report ? "Issue: " + formatDate(report.date) : "No reports available";
  byId("stat-screened").textContent = typeof report?.records_unique === "number" ? fmtNumber(report.records_unique) : "Not recorded";
  byId("stat-selected").textContent = fmtNumber(articles.length);
  byId("stat-topics").textContent = fmtNumber(new Set(articles.map(a => a.topic).filter(Boolean)).size);
  const status = report?.search_status || (report?.failed_topics?.length ? "Search incomplete" : "Older issue");
  const now = new Intl.DateTimeFormat("en-US",{timeZone:"America/Chicago",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"}).formatToParts(new Date());
  const part = t => now.find(p => p.type === t)?.value;
  const localDate = part("year")+"-"+part("month")+"-"+part("day");
  const latest = state.reports[0]?.date;
  const stale = report?.date === latest && latest < localDate && Number(part("hour")) >= 10;
  byId("run-health").textContent = stale ? "Update overdue" : status;
  byId("data-note").textContent = (stale ? "Today's issue has not been published yet. Last published: "+latest+". " : "") + (report?.note || "Search coverage not recorded.");
  const topics = [...new Set(articles.map(a=>a.topic).filter(Boolean))].sort();
  const designs = [...new Set(articles.map(normalizedDesign))].sort();
  byId("topic-filter").innerHTML = '<option value="">All topics</option>'+topics.map(v=>'<option value="'+htmlEscape(v)+'">'+htmlEscape(v)+'</option>').join("");
  byId("design-filter").innerHTML = '<option value="">All study types</option>'+designs.map(v=>'<option value="'+htmlEscape(v)+'">'+htmlEscape(v)+'</option>').join("");
  byId("topic-filter").value=state.topic; byId("design-filter").value=state.design;
  renderArticles(); renderSecondary(); renderIssueArchive();
  window.PDEReader?.update();
}
function init(reports) {
  if (!reports.length) throw new Error("No published reports");
  state.reports=[...reports].sort((a,b)=>b.date.localeCompare(a.date));
  const requested = new URL(window.location.href).searchParams.get("issue");
  state.date = reports.some(r=>r.date===requested) ? requested : state.reports[0].date;
  byId("date-filter").innerHTML = state.reports.map(r=>'<option value="'+htmlEscape(r.date)+'">'+htmlEscape(formatDate(r.date))+'</option>').join("");
  byId("date-filter").value=state.date;
  render();
  byId("archive").hidden=false; byId("issue-controls").hidden=false;
  byId("static-preview")?.remove();
}
async function fetchJSON(url) {
  const response=await fetch(url,{cache:"no-store"}); if(!response.ok) throw new Error("HTTP "+response.status); return response.json();
}
function loadPresentation(prefix="./") {
  return Promise.allSettled([fetchJSON(prefix+"briefs.json").then(data=>{sourceBriefs=data?.briefs || {};}),fetchJSON(prefix+"visuals.json").then(data=>{editorialVisuals=data?.articles || {};}),fetchJSON(prefix+"feature_figures.json").then(data=>{featureFigures=data || {};}),fetchJSON(prefix+"data/pdf_manifest.json").then(data=>{pdfManifest=data?.articles || {};})]);
}
if (!globalThis.fieldbook && byId("article-list")) {
  byId("search").addEventListener("input",ev=>{state.search=ev.target.value;state.visible=8;renderArticles();});
  byId("topic-filter").addEventListener("change",ev=>{state.topic=ev.target.value;state.visible=8;renderArticles();});
  byId("design-filter").addEventListener("change",ev=>{state.design=ev.target.value;state.visible=8;renderArticles();});
  byId("date-filter").addEventListener("change",ev=>selectIssue(ev.target.value));
  byId("issue-calendar").addEventListener("change",ev=>{if(!selectIssue(ev.target.value)) window.location.href="archive/";});
  byId("previous-issue").addEventListener("click",()=>{const i=state.reports.findIndex(r=>r.date===state.date);if(i>=0&&i<state.reports.length-1)selectIssue(state.reports[i+1].date);});
  byId("next-issue").addEventListener("click",()=>{const i=state.reports.findIndex(r=>r.date===state.date);if(i>0)selectIssue(state.reports[i-1].date);});
  byId("load-more").addEventListener("click",()=>{state.visible+=12;renderArticles();});
  Promise.all([fetchJSON("./reports.json"),loadPresentation()]).then(([data])=>init(Array.isArray(data.reports)?data.reports:[])).catch(error=>{
    console.error("Literature report load/render error:",error);
    byId("run-health").textContent="Interactive data unavailable";
    byId("data-note").textContent="The last published static issue is shown. Use the archive for previous editions.";
  });
}
function renderNextDose(data) {
  const studies = Array.isArray(data.studies) ? data.studies : [];
  byId("trial-summary").textContent = "Registry snapshot: " + formatDate(data.as_of) +
    " · " + studies.length + " selected trials · " + (data.successful_queries || 0) + "/" +
    (data.attempted_queries || 0) + " searches succeeded";
  byId("trial-grid").innerHTML = studies.length ? studies.map(study => {
    const status = String(study.status || "").replace(/_/g, " ").toLowerCase();
    const phase = Array.isArray(study.phase) && study.phase.length ?
      study.phase.join(" / ").replace(/PHASE/g, "Phase ").replace(/_/g, " ") : "Phase not listed";
    const meds = (study.interventions || []).map(i => htmlEscape(i.name)).join(", ");
    const complete = study.primary_completion_date ?
      htmlEscape(study.primary_completion_date) +
      (study.primary_completion_date_type === "ESTIMATED" ? " (estimated)" : " (registry date)") :
      "Not listed";
    const id = /^NCT\d{8}$/.test(study.nct_id || "") ? study.nct_id : "";
    const url = id ? "https://clinicaltrials.gov/study/" + id : "";
    return '<article class="trial-card"><div class="trial-card-top"><span class="trial-status">' +
      htmlEscape(status) + '</span><small>' + htmlEscape(id) + '</small></div>' +
      '<h3>' + htmlEscape(study.title) + '</h3>' +
      '<p class="trial-meta">' + htmlEscape(study.topic || "EM research") + ' · ' + htmlEscape(phase) + htmlEscape([study.allocation,study.masking && study.masking+' masking'].filter(Boolean).map(s=>' · '+s.toLowerCase().replaceAll('_',' ')).join('')) + '</p>' +
      '<dl><div><dt>Investigational medications</dt><dd>' + (meds || "Not listed") + '</dd></div>' +
      '<div><dt>Primary completion</dt><dd>' + complete + '</dd></div>' +
      '<div><dt>Target enrollment</dt><dd>' + htmlEscape(study.enrollment ?? "Not listed") +
      (study.enrollment_type === "ESTIMATED" ? " (estimated)" : "") + '</dd></div></dl>' +
      (url ? '<a href="' + url + '" target="_blank" rel="noopener noreferrer">View registered trial ↗</a>' : "") +
      '</article>';
  }).join("") : '<div class="empty-state">No selected active medication trials in the current registry snapshot.</div>';
  if(!studies.length)return;
  const grid=byId('trial-grid'), rows=[...grid.children];
  const filters=document.createElement('div');
  filters.className='registry-tools';
  filters.innerHTML='<label>Find a trial<input type="search" placeholder="Drug, title or NCT number"></label><label>Recruitment<select><option value="">All statuses</option></select></label><label>Order<select><option>Registry selection</option><option>Primary completion date</option></select></label><output aria-live="polite"></output>';
  grid.before(filters);
  const [status,order]=filters.querySelectorAll('select'),term=filters.querySelector('input');
  for(const v of new Set(studies.map(s=>s.status).filter(Boolean)))status.add(new Option(v.toLowerCase().replaceAll('_',' '),v));
  function filterTrials(){
    const indexes=studies.map((_,i)=>i);
    if(order.selectedIndex)indexes.sort((a,b)=>(studies[a].primary_completion_date||'9999').localeCompare(studies[b].primary_completion_date||'9999'));
    let count=0;
    for(const i of indexes){
      rows[i].hidden=!!((status.value&&studies[i].status!==status.value)||!rows[i].textContent.toLowerCase().includes(term.value.trim().toLowerCase()));
      if(!rows[i].hidden)count++;
      grid.append(rows[i]);
    }
    filters.querySelector('output').textContent=count+' of '+rows.length+' trials';
  }
  filters.oninput=filterTrials;
  filterTrials();
}
if (!globalThis.fieldbook && byId("trial-grid")) fetchJSON("../trials.json").then(renderNextDose).catch(()=>{
  byId("trial-summary").textContent="Registry snapshot unavailable";
  byId("trial-grid").innerHTML='<p class="empty-state">Unable to load the trial index. <a href="https://clinicaltrials.gov/">Search ClinicalTrials.gov</a>.</p>';
});
