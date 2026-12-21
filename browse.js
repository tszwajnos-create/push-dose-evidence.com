"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let studies = [];
let pageSize = 25;
let loaded = false;
let briefs = {};
const compared = new Map();
const watchKey = "pde-watchlist-v1";
let watches = [];
try { const v=JSON.parse(localStorage.getItem(watchKey)||"[]");if(Array.isArray(v))watches=v.filter(x=>typeof x==="string").slice(0,12); } catch {}
function renderWatches() {
  $("watch-terms").innerHTML=watches.map((term,i)=>'<span class="watch-term"><button type="button" data-watch="'+i+'">'+esc(term)+'</button><button type="button" data-remove-watch="'+i+'" aria-label="Remove '+esc(term)+'">×</button></span>').join("") || '<span class="source-note">No saved searches yet.</span>';
}
function saveWatches(){try{localStorage.setItem(watchKey,JSON.stringify(watches));}catch{}renderWatches();}
$("watch-add").addEventListener("click",()=>{
  const v=$("watch-term").value.trim();
  if(v&&!watches.some(t=>t.toLowerCase()===v.toLowerCase())&&watches.length<12){watches.push(v.slice(0,120));saveWatches();}
  $("watch-term").value="";
});
$("watch-terms").addEventListener("click",e=>{
  const open=e.target.closest("[data-watch]"),remove=e.target.closest("[data-remove-watch]");
  if(open){$("study-search").value=watches[Number(open.dataset.watch)]||"";pageSize=25;show();}
  if(remove){watches.splice(Number(remove.dataset.removeWatch),1);saveWatches();}
});
function renderCompare() {
  const entries=[...compared.values()]; $("compare-panel").hidden=!entries.length;
  $("compare-help").textContent=entries.length+" of 3 studies selected. Indexed metadata and excerpts only; not a comparative efficacy analysis.";
  const fields=[["Journal",a=>a.journal],["First publication",a=>a.date],["Design",normalizeType],["Topic",a=>a.topic],["Authors",a=>a.authors],["Study methods (source excerpt)",a=>(briefs[a.pmid]?.methods_quotes||[])[0]],["Reported outcomes (source excerpt)",a=>(briefs[a.pmid]?.statistical_quotes||[])[0]||(briefs[a.pmid]?.result_quotes||[])[0]],["Indexed abstract excerpt",a=>a.abstract],["Original source",a=>a.pmid]];
  if(!entries.length){$("compare-results").innerHTML="";return;}
  $("compare-results").innerHTML='<div class="compare-scroll"><table class="compare-table"><thead><tr><th>Study</th>'+entries.map(a=>'<th><a href="../study/?pmid='+esc(a.pmid)+'">'+esc(a.title)+'</a></th>').join("")+'</tr></thead><tbody>'+fields.map(([label,fn])=>'<tr><th scope="row">'+esc(label)+'</th>'+entries.map(a=>'<td>'+(label==="Original source"&&/^\d+$/.test(a.pmid)?'<a href="https://pubmed.ncbi.nlm.nih.gov/'+a.pmid+'/" target="_blank" rel="noopener noreferrer">PubMed ↗</a>':esc(fn(a)||"Not indexed"))+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
}
$("compare-clear").addEventListener("click",()=>{compared.clear();renderCompare();show();});
$("study-results").addEventListener("click",e=>{
  const btn=e.target.closest("[data-compare]");if(!btn)return;
  const id=btn.dataset.compare;
  if(compared.has(id))compared.delete(id);
  else if(compared.size<3){const article=studies.find(x=>String(x.pmid)===id)||window.PDEReader.savedStudies().find(x=>String(x.pmid)===id);if(article)compared.set(id,article);}
  else {$("compare-help").textContent="Maximum three studies. Remove one before adding another.";return;}
  renderCompare();show();
});
renderWatches();

function compare(a,b) { return String(b.date||"").localeCompare(String(a.date||"")) || String(a.title||"").localeCompare(String(b.title||"")); }
function normalizeType(a) {
  const title = String(a.title||"").toLowerCase();
  if (/rationale and design|study protocol|trial protocol/.test(title)) return "Other research";
  if (/retrospective|observational|cohort/.test(title)) return "Observational study";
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
  const pop=$("study-population").value;
  const popPatterns={adult:/\badults?\b|\baged 18\b/,pediatric:/pediatric|paediatric|children|infant|neonat|adolescen/,pregnant:/pregnan|maternal|gestation/,critical:/critically ill|critical care|intensive care|\bicu\b/};
  if(pop && !popPatterns[pop].test(haystack))return false;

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
    '<div class="paper-links"><a href="../study/?pmid='+id+'">Study summary →</a>'+(source?'<a href="'+source+'" target="_blank" rel="noopener noreferrer">Original article ↗</a>':"")+window.PDEReader.controls(a)+(id?'<button type="button" class="reading-button" data-compare="'+id+'" aria-pressed="'+compared.has(id)+'">'+(compared.has(id)?'Remove comparison':'Compare')+'</button>':'')+'</div></article>';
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
["study-type","study-topic","study-search","study-from","study-to","study-reading","study-population"].forEach(id=>$(id).addEventListener(id==="study-search"?"input":"change",()=>{pageSize=25;show();}));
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

fetch("../briefs.json",{cache:"no-store"}).then(r=>r.ok?r.json():null).then(d=>{briefs=d?.briefs||{};if(compared.size)renderCompare();}).catch(()=>{});
