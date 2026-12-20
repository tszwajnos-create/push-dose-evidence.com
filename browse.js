"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let studies = [];
let pageSize = 25;
let loaded = false;
function compare(a,b) { return String(b.date||"").localeCompare(String(a.date||"")) || String(a.title||"").localeCompare(String(b.title||"")); }
function normalizeType(a) {
  const title = String(a.title||"").toLowerCase();
  if (/meta.analysis/.test(title)) return "Meta-analysis";
  if (/systematic review/.test(title)) return "Systematic review";
  if (/case report/.test(title)) return "Case report";
  return a.study_type;
}
function matches(a) {
  const kind = $("study-type").value, topic = $("study-topic").value;
  const terms = $("study-search").value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const from = $("study-from").value, to = $("study-to").value, read = $("study-reading").value;
  const haystack = [a.title,a.abstract,a.journal,a.topic,normalizeType(a)].join(" ").toLocaleLowerCase();
  return (!kind || normalizeType(a) === kind) && (!topic || a.topic === topic) && (!from || a.date >= from) && (!to || a.date <= to) &&
    terms.every(q=>haystack.includes(q)) && (read!=="saved" || window.PDEReader.isSaved(a.pmid)) &&
    (read!=="unread" || !window.PDEReader.isRead(a.pmid)) && (read!=="read" || window.PDEReader.isRead(a.pmid));
}
function row(a) {
  const id = /^\d+$/.test(String(a.pmid||"")) ? String(a.pmid) : "";
  const source = id ? "https://pubmed.ncbi.nlm.nih.gov/"+id+"/" : "";
  const title = String(a.title||"").replace(/<\/?(?:i|em|b|sup|sub)>/gi,"");
  return '<article class="browse-item'+(window.PDEReader.isRead(id)?' has-been-read':'')+'"><div class="paper-byline">'+esc(normalizeType(a))+' · '+esc(a.topic)+'</div>'+
    '<h2><a href="../study/?pmid='+id+'">'+esc(title)+'</a></h2><p>'+esc(a.date)+' · '+esc(a.journal)+'</p>'+
    '<div class="paper-links"><a href="../study/?pmid='+id+'">Study summary →</a>'+(source?'<a href="'+source+'" target="_blank" rel="noopener noreferrer">Original article ↗</a>':"")+window.PDEReader.controls(a)+'</div></article>';
}
function show() {
  const all = new Map(window.PDEReader.savedStudies().map(a=>[String(a.pmid),a]));
  studies.forEach(a=>all.set(String(a.pmid),a));
  const filtered=[...all.values()].filter(matches).sort(compare);
  $("study-result-count").textContent=filtered.length+" matching studies"+(!loaded?" · archive index unavailable":"");
  $("study-results").innerHTML=filtered.slice(0,pageSize).map(row).join("")||'<div class="empty-issue"><h2>No matching studies</h2><p>Clear the filters or search for another medication. Saved studies are stored on this device.</p></div>';
  $("study-more").hidden=filtered.length<=pageSize;
  window.PDEReader.update();
}
$("browse-form").addEventListener("submit",e=>{e.preventDefault();pageSize=25;show();});
["study-type","study-topic","study-search","study-from","study-to","study-reading"].forEach(id=>$(id).addEventListener(id==="study-search"?"input":"change",()=>{pageSize=25;show();}));
$("study-more").addEventListener("click",()=>{pageSize+=25;show();});
$("study-reset").addEventListener("click",()=>{pageSize=25;setTimeout(show,0);});
document.addEventListener("pde-reading-change",()=>{if($("study-reading").value)show();});
const qp=new URLSearchParams(location.search);
$("study-search").value=qp.get("q")||"";
if(qp.get("saved")==="1"){ $("study-reading").value="saved"; $("library-title").textContent="Your reading list"; }
fetch("../catalog.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{
  studies=Array.isArray(data.studies)?data.studies:[];loaded=true;
  const all=[...studies,...window.PDEReader.savedStudies()];
  const topics=[...new Set(all.map(a=>a.topic).filter(Boolean))].sort();
  $("study-topic").innerHTML='<option value="">All topics</option>'+topics.map(t=>'<option value="'+esc(t)+'">'+esc(t)+'</option>').join("");
  const counts={};all.forEach(a=>{const k=normalizeType(a);counts[k]=(counts[k]||0)+1;});
  [...$("study-type").options].forEach(o=>{if(o.value)o.textContent=o.value;});
  const type=qp.get("type");if(type&&[...$("study-type").options].some(o=>o.value===type))$("study-type").value=type;
  show();
}).catch(err=>{console.warn("Study index fetch failed",err);if(qp.get("saved")==="1" || window.PDEReader.savedCount())show();else $("study-result-count").textContent="Search index unavailable; recently indexed studies are listed below.";});
