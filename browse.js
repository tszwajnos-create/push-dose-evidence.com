"use strict";
if (!window.fieldbook) {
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
  const fields=[["Journal",a=>a.journal],["Journal date",a=>a.date],["Design",normalizeType],["Topic",a=>a.topic],["Authors",a=>a.authors],["Study methods (source excerpt)",a=>(briefs[a.pmid]?.methods_quotes||[])[0]],["Reported outcomes (source excerpt)",a=>(briefs[a.pmid]?.statistical_quotes||[])[0]||(briefs[a.pmid]?.result_quotes||[])[0]],["Indexed abstract excerpt",a=>a.abstract],["Original source",a=>a.pmid]];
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

const createSelect=(id,title,options)=>{
  const label=document.createElement('label');
  label.textContent=title;
  const select=document.createElement('select');
  select.id=id;
  for(const [value,name] of options)select.add(new Option(name,value));
  label.append(select);
  $('study-reset').before(label);
  select.onchange=()=>{pageSize=25;show()};
  return select;
};
const journal=createSelect('journal','Journal',[['','All journals']]);
const rank=createSelect('rank','Screening relevance',[['','Any score'],['80','80–100'],['60','60–79'],['40','40–59'],['unknown','Unscored']]);
const sort=createSelect('sort','Sort by',[['new','Newest published'],['old','Oldest published'],['score','Screening score']]);
const ranks=new Map();
const intro=document.querySelector('.archive-intro p');
intro.textContent='Search titles, abstract excerpts, journals, DOI or PMID. Reading lists stay on this device.';
const form=$('browse-form');
const more=document.createElement('details');
more.className='more-filters';
more.innerHTML='<summary>Dates, journal, relevance &amp; reading filters</summary><div></div>';
for(const id of ['study-from','study-to','journal','rank','study-reading','study-population']){
  more.lastElementChild.append($(id).parentElement);
}
form.append(more);
const watch=document.querySelector('.watchlist');
const savedSearches=document.createElement('details');
savedSearches.innerHTML='<summary>Saved searches</summary>';
watch.before(savedSearches);
savedSearches.append(watch);
const scoreOf=a=>ranks.get(String(a.pmid));
const inBand=a=>{
  const v=scoreOf(a);
  if(!rank.value)return true;
  if(rank.value==='unknown')return v==null;
  return v>=Number(rank.value) && v<=(rank.value==='80'?100:Number(rank.value)+19);
};
const extraDesigns={
  'Cohort (title)':/\bcohort\b/i,
  'Case-control (title)':/case[ -]control/i,
  'Safety communication (title)':/safety (communication|alert|warning)/i
};
for(const title of Object.keys(extraDesigns))$('study-type').add(new Option(title,title));
function buildDirectory(view,all){
  const topics=view==='topics';
  const heading=topics?'Clinical topics':'Study designs';
  const key=topics?'topic':'type';
  const select=topics?$('study-topic'):$('study-type');
  $('library-title').textContent=heading;
  document.title=heading+' | Push Dose Evidence';
  document.querySelector('.archive-intro p').textContent=topics?'Browse the archive by clinical area. Each study is listed under its indexed topic.':'Browse indexed designs. Additional title filters identify cohort studies, case-control studies and safety notices.';
  const nav=document.createElement('nav');
  nav.setAttribute('aria-label',heading);
  nav.className='directory';
  for(const {value} of select.options){
    if(!value)continue;
    const count=all.filter(a=>topics?a.topic===value:extraDesigns[value]?.test(a.title)||normalizeType(a)===value).length;
    nav.insertAdjacentHTML('beforeend',`<a href="?view=${view}&amp;${key}=${encodeURIComponent(value)}#browse-form">${esc(value)} <small>${count}</small></a>`);
  }
  $('browse-form').before(nav);
}
// The atlas matches source text only. Keyword overlap never establishes
// treatment assignment, trial identity, or effect.
const bolus=/bolus|push[ -]?dose|push[ -]?press|intermittent dose/i;
const magnesium=/magnesium|mgso4/i;
const af=/atrial fibrillation|afib|rapid ventricular|\bAF\b|\bRVR\b/i;
const collections=[
  ['pressor','Vasopressors',/\b(?:vasopressors?|epinephrine|adrenaline|norepinephrine|noradrenaline|phenylephrine|vasopressin)\b/i],
  ['push','Bolus vasopressors',bolus,/pressors?|epinephrine|adrenaline|phenylephrine|vasopressin/i],
  ['epi','Epinephrine bolus',bolus,/\b(epinephrine|adrenaline)\b/i],
  ['norepi','Norepinephrine bolus',bolus,/norepinephrine|noradrenaline/i],
  ['phenyl','Phenylephrine bolus',bolus,/phenylephrine/i],
  ['mg','Magnesium',magnesium],['migraine','Mg + migraine',magnesium,/migraine/i],
  ['af','Mg + atrial fibrillation',magnesium,af],
  ['metoprolol','Mg + metoprolol',magnesium,/metoprolol/i],
  ['diltiazem','Mg + diltiazem',magnesium,/diltiazem/i],
  ['resus','Resuscitation',/cardiac arrest|CPR|resuscitation/i],
  ['tox','Toxicology',/toxicol|overdose|poisoning|antidote/i],
  ['critical','Critical care',/intensive care|critical care|critically ill|\bICU\b/i],
  ['ketamine','Ketamine',/ketamine/i],['txa','Tranexamic acid',/tranexamic|\bTXA\b/i]
];
let scope=null,knownDates=new Map(),withText=new Map();
function hit(group,a){
  const text=[a.title,a.abstract,a.topic,...(a.conditions||[]),...(a.interventions||[]).map(v=>v.name)].join(" ");
  return group.slice(2).every(pattern=>pattern.test(text));
}
function atlas(){
  scope=collections.find(c=>c[0]===qp.get('collection'))||collections[0];
  $('library-title').textContent='Evidence atlas';
  document.title='Evidence atlas | Push Dose Evidence';
  intro.textContent='Explore papers and registered trials by medication or clinical question. Matches reflect terms in indexed text. They do not establish that drugs were given together.';
  const nav=document.createElement('nav');
  nav.className='atlas-nav';
  nav.setAttribute('aria-label','Research collections');
  nav.innerHTML=collections.map(c=>`<a href="?view=atlas&amp;collection=${c[0]}" ${scope===c?'aria-current="page"':''}>${esc(c[1])} <small>${studies.filter(a=>hit(c,a)).length}</small></a>`).join('');
  const stage=document.createElement('section');
  stage.className='atlas-stage';
  stage.innerHTML=`<div class="tag">Collection / ${String(collections.indexOf(scope)+1).padStart(2,'0')}</div><h2>${esc(scope[1])}</h2>
  <div id="plot-months"></div><div id="trial-matches"></div><a href="?">Search all studies →</a>`;
  const panel=document.createElement('div');panel.className='atlas-wrap';
  const picker=document.createElement('label'),choice=document.createElement('select');
  picker.className='choose-collection';
  picker.textContent='Research collection';
  for(const a of nav.children)choice.add(new Option(a.textContent,a.href,false,a.hasAttribute('aria-current')));
  choice.onchange=()=>location.assign(choice.value);
  picker.append(choice);
  panel.append(nav,picker,stage);form.before(panel);
  fetch('../trials.json').then(r=>r.json()).then(d=>{

    const fits=d.studies.filter(a=>hit(scope,a)&&/^NCT\d{8}$/.test(a.nct_id));
    $('trial-matches').innerHTML=`<h3>Trial registry · ${esc(d.as_of)}</h3>`+
      (fits.length?fits.map(a=>`<a href="https://clinicaltrials.gov/study/${a.nct_id}">${esc(a.title)} ↗</a><small>${esc(a.status.replaceAll('_',' '))} · ${a.nct_id}</small>`).join(''):'<p>No keyword matches in this registry snapshot.</p>');
  }).catch(()=>{$('trial-matches').textContent='Trial snapshot unavailable.'});
}
function timeline(rows){
  const counts=new Map();
  for(const a of rows){
    const date=(a.date||'').slice(0,7);
    if(/^\d{4}-\d\d$/.test(date))counts.set(date,(counts.get(date)||0)+1);
  }
  const max=Math.max(1,...counts.values());
  const dates=[...counts.keys()].sort();
  $('plot-months').innerHTML=dates.length?`<p>Matching studies by journal month · ${rows.length} total</p>
   <div class="spark">${dates.map(m=>`<button type="button" data-month="${m}" aria-label="Filter to ${m}, ${counts.get(m)} studies"><b>${counts.get(m)}</b><i style="height:${counts.get(m)/max*75}px"></i><small>${new Date(m+'-01T00:00:00').toLocaleString('en-US',{month:'short'})+' '+m.slice(2,4)}</small></button>`).join('')}</div>
   <small>Only months with matches are shown. Journal dates may follow online publication. Select a bar to narrow the list.</small>`:
   '<p>No matches in this selection. Try a broader collection or clear study filters.</p>';
  $('plot-months').onclick=e=>{
    const m=e.target.closest('button')?.dataset.month;
    if(!m)return;
    const [y,n]=m.split('-').map(Number);
    $('study-from').value=m+'-01';$('study-to').value=m+'-'+new Date(y,n,0).getDate();
    more.open=true;pageSize=25;show();form.scrollIntoView();
  };
}
const availability=createSelect('access','Access',[['','Any access'],['open','Open or linked full text'],['stored','Stored PDF']]);
more.lastElementChild.append(availability.parentElement);
function indexDates(results){
  const issues=results.flatMap(r=>r.value?.reports||r.value?.days||[]).sort((a,b)=>b.date.localeCompare(a.date));
  for(const issue of issues)for(const a of [...issue.articles||[],...issue.secondary_articles||[]]){
    const id=String(a.pmid);
    if(!knownDates.has(id))knownDates.set(id,issue.date);
    if(a.full_text_url||a.pdf_url||a.is_open_access)withText.set(id,'open');
  }
  for(const [id,a] of Object.entries(results[2]?.value?.articles||{})){
    if(a.status==='stored')withText.set(id,'stored');
    else if(a.status==='retracted')withText.delete(id);
    else if(a.source_pdf)withText.set(id,'open');
  }
}

function compare(a,b) {
  if(sort.value==='score')return (scoreOf(b)??-1)-(scoreOf(a)??-1)||byDate(a,b);
  return sort.value==='old'?byDate(b,a):byDate(a,b);
}
function byDate(a,b) { return String(b.date||"").localeCompare(String(a.date||"")) || String(a.title||"").localeCompare(String(b.title||"")); }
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
  if(scope&&!hit(scope,a))return false;
  const access=withText.get(String(a.pmid));
  if(availability.value && (!access || (availability.value==='stored'&&access!=='stored')))return false;
  const kind = $("study-type").value, topic = $("study-topic").value;
  const terms = $("study-search").value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const from = $("study-from").value, to = $("study-to").value, read = $("study-reading").value;
  const haystack = [a.title,a.abstract,a.journal,a.topic,a.doi,a.pmid,normalizeType(a)].join(" ").toLocaleLowerCase();
  const pop=$("study-population").value;
  const popPatterns={adult:/\badults?\b|\baged 18\b/,pediatric:/pediatric|paediatric|children|infant|neonat|adolescen/,pregnant:/pregnan|maternal|gestation/,critical:/critically ill|critical care|intensive care|\bicu\b/};
  if(pop && !popPatterns[pop].test(haystack))return false;

  return (!journal.value||a.journal===journal.value) && inBand(a) && (!kind || normalizeType(a) === kind || extraDesigns[kind]?.test(a.title)) && (!topic || a.topic === topic) && (!from || a.date >= from) && (!to || a.date <= to) &&
    terms.every(q=>haystack.includes(q)) && (read!=="saved" || window.PDEReader.isSaved(a.pmid)) &&
    (read!=="unread" || !window.PDEReader.isRead(a.pmid)) && (read!=="read" || window.PDEReader.isRead(a.pmid));
}
function row(a) {
  const id = /^\d+$/.test(String(a.pmid||"")) ? String(a.pmid) : "";
  const date=knownDates.get(id);
  const edition=date&&/^\d{4}-\d{2}-\d{2}$/.test(date)?'<a href="../issues/'+date+'/">Issue '+date+'</a>':'';
  const pdf=withText.get(id)==='stored'?'<a href="../pdfs/files/'+id+'.pdf">PDF ↗</a>':'';
  const source = id ? "https://pubmed.ncbi.nlm.nih.gov/"+id+"/" : "";
  const title = String(a.title||"").replace(/<\/?(?:i|em|b|sup|sub)>/gi,"");
  return '<article class="browse-item'+(window.PDEReader.isRead(id)?' has-been-read':'')+'"><div class="paper-byline">'+esc(normalizeType(a))+' · '+esc(a.topic)+(scoreOf(a)!=null?" · Relevance "+scoreOf(a)+"/100":"")+'</div>'+
    '<h2><a href="../study/?pmid='+id+'">'+esc(title)+'</a></h2><p>'+esc(a.date)+' · '+esc(a.journal)+'</p>'+
    '<div class="paper-links"><a href="../study/?pmid='+id+'">Study summary →</a>'+(source?'<a href="'+source+'" target="_blank" rel="noopener noreferrer">Original article ↗</a>':"")+pdf+edition+window.PDEReader.controls(a)+(id?'<button type="button" class="reading-button" data-compare="'+id+'" aria-pressed="'+compared.has(id)+'">'+(compared.has(id)?'Remove comparison':'Compare')+'</button>':'')+'</div></article>';
}
function show() {
  const all = new Map(window.PDEReader.savedStudies().map(a=>[String(a.pmid),a]));
  studies.forEach(a=>all.set(String(a.pmid),a));
  const filtered=[...all.values()].filter(matches).sort(compare);
  if(scope)timeline(filtered);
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
document.querySelector('.archive-intro').insertAdjacentHTML('afterend',
  '<nav class="index-links" aria-label="Study views"><a href="?">All studies</a><a href="?view=topics">Clinical topics</a><a href="?view=designs">Study designs</a><a href="?view=atlas">Evidence atlas</a><a href="?saved=1">Saved</a></nav>');
$("study-search").value=qp.get("q")||"";
if(qp.get("saved")==="1"){ $("study-reading").value="saved"; $("library-title").textContent="Your reading list"; }
fetch("../catalog.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{
  studies=Array.isArray(data.studies)?data.studies:[];loaded=true;
  const all=[...studies,...window.PDEReader.savedStudies()];
  const topics=[...new Set(all.map(a=>a.topic).filter(Boolean))].sort();
  $("study-topic").innerHTML='<option value="">All topics</option>'+topics.map(t=>'<option value="'+esc(t)+'">'+esc(t)+'</option>').join("");
  const counts={};all.forEach(a=>{const k=normalizeType(a);counts[k]=(counts[k]||0)+1;});
  [...$("study-type").options].forEach(o=>{if(o.value)o.textContent=o.value;});
  for(const title of [...new Set(studies.map(a=>a.journal).filter(Boolean))].sort())journal.add(new Option(title,title));
  if(topics.includes(qp.get('topic')))$("study-topic").value=qp.get('topic');
  const view=qp.get("view");
  if(view==="atlas")atlas();
  if(["topics","designs"].includes(view))buildDirectory(view,studies);
  if(qp.get("search"))$("study-search").focus();
  if(location.hash==="#browse-form")form.scrollIntoView();
  const type=qp.get("type");if(type&&[...$("study-type").options].some(o=>o.value===type))$("study-type").value=type;
  show();
}).catch(err=>{console.warn("Study index fetch failed",err);if(qp.get("saved")==="1" || window.PDEReader.savedCount())show();else $("study-result-count").textContent="Search index unavailable; recently indexed studies are listed below.";});

fetch("../briefs.json",{cache:"no-store"}).then(r=>r.ok?r.json():null).then(d=>{briefs=d?.briefs||{};if(compared.size)renderCompare();}).catch(()=>{});

// Keep score metadata separate from the historical catalog. Missing scores
// stay unscored and never become zero.
Promise.allSettled(["reports.json","data/historical.json","data/pdf_manifest.json"].map(path=>fetch("../"+path).then(r=>r.ok?r.json():null))).then(results=>{
  indexDates(results);
  for(const {value} of results){
    for(const issue of value?.reports||value?.days||[]){
      for(const a of [...issue.articles||[],...issue.secondary_articles||[]]){
        if(Number.isFinite(a.score)&&!ranks.has(String(a.pmid)))ranks.set(String(a.pmid),a.score);
      }
    }
  }
  if(loaded)show();
});

}
