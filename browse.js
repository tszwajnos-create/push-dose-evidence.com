"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let studies = [];
let pageSize = 25;
let loaded = false;

function compare(a,b) { return b.date.localeCompare(a.date) || a.title.localeCompare(b.title); }

function matches(a) {
  const kind = $("study-type").value;
  const topic = $("study-topic").value;
  const q = $("study-search").value.trim().toLocaleLowerCase();
  const from = $("study-from").value, to = $("study-to").value;
  return (!kind || a.study_type === kind) &&
    (!topic || a.topic === topic) &&
    (!from || a.date >= from) &&
    (!to || a.date <= to) &&
    (!q || [a.title,a.abstract,a.journal,a.topic,a.study_type].join(" ").toLocaleLowerCase().includes(q));
}

function row(a) {
  const url = /^https:\/\/pubmed\.ncbi\.nlm\.nih\.gov\/\d+\/$/.test(a.source_url || "")
    ? a.source_url : "#";
  const issue = /^\d{4}-\d{2}-\d{2}$/.test(a.date || "") ? "../issues/" + a.date + "/" : "";
  return '<article class="browse-item"><div class="paper-byline">' + esc(a.study_type) + ' · ' + esc(a.topic) + '</div>' +
    '<h2><a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">' + esc(a.title) + '</a></h2>' +
    '<p>' + esc(a.date) + ' · ' + esc(a.journal) + '</p>' +
    (issue ? '<a href="' + issue + '">Open date issue →</a>' : '') + '</article>';
}

function show() {
  const filtered = studies.filter(matches).sort(compare);
  $("study-result-count").textContent = filtered.length + " matching studies" +
    (loaded ? " · Select any study type to narrow your results" : "");
  $("study-results").innerHTML = filtered.slice(0,pageSize).map(row).join("") ||
    '<div class="empty-issue"><h2>No matching studies</h2><p>Adjust the filters. This database is selective and not exhaustive.</p></div>';
  $("study-more").hidden = filtered.length <= pageSize;
}

$("browse-form").addEventListener("submit", e => e.preventDefault());
["study-type","study-topic","study-search","study-from","study-to"].forEach(id=>{
  $(id).addEventListener(id==="study-search" ? "input" : "change", () => { pageSize=25; show(); });
});
$("study-more").addEventListener("click", () => { pageSize += 25; show(); });
$("study-reset").addEventListener("click", () => {
  $("browse-form").reset();
  pageSize=25;
  setTimeout(show,0);
});
fetch("../catalog.json", {cache:"no-store"})
  .then(r=>{if(!r.ok) throw new Error("HTTP "+r.status);return r.json();})
  .then(data=>{
    studies = Array.isArray(data.studies) ? data.studies : [];
    loaded = true;
    const topics = [...new Set(studies.map(a=>a.topic).filter(Boolean))].sort();
    $("study-topic").innerHTML = '<option value="">All topics</option>' +
      topics.map(t=>'<option value="'+esc(t)+'">'+esc(t)+'</option>').join("");
    const qp = new URLSearchParams(location.search);
    const type = qp.get("type");
    if (type && [...$("study-type").options].some(o=>o.value===type)) $("study-type").value=type;
    show();
  })
  .catch(err=>{
    $("study-result-count").textContent = "Search index unavailable; recently indexed studies are listed below.";
    console.warn("Study index fetch failed",err);
  });
