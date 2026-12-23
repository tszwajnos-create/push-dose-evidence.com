/* Every permanent URL boots this reader. Keep the static edition until data and styles load. */
window.fieldbook=true;
(async function fieldbook(){
'use strict';
const root=new URL('./',document.currentScript.src), path=location.pathname.slice(root.pathname.length), url=s=>new URL(s,root).href;
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
const e=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const enc=encodeURIComponent, params=new URLSearchParams(location.search);
if(!$('link[rel=icon]')){
 const icon=document.createElement('link');icon.rel='icon';icon.href=url('folio.svg');document.head.append(icon)
}
const css=document.createElement('link');css.rel='stylesheet';css.href=url('field.css?v=1');css.media='print';
const ready=new Promise((ok,no)=>{css.onload=ok;css.onerror=no});
document.head.append(css);
async function json(name){
 const r=await fetch(url(name+'.json'),{cache:'no-cache'});
 if(!r.ok)throw Error(name);
 return r.json();
}
const optional=name=>json(name).catch(()=>null);
const [live,historyData,catalog,files,quotes,watch,health,figures]=await Promise.all([
 json('reports'),optional('data/historical'),json('catalog'),optional('data/pdf_manifest'),optional('briefs'),optional('trials'),optional('surveillance'),optional('feature_figures'),ready
]);
const issues=[...live.reports,...(historyData?.days||[])].sort((a,b)=>b.date.localeCompare(a.date));
const latest=live.reports[0], byID=new Map(catalog.studies.map(a=>[String(a.pmid),{...a}]));
const items=r=>[...r.articles,...(r.secondary_articles||[])];
for(const r of [...issues].reverse())for(const a of items(r)){
 const k=String(a.pmid); byID.set(k,{...byID.get(k),...a,pmid:k,issue:r.date});
}
const library=[...byID.values()].sort((a,b)=>(b.issue||'').localeCompare(a.issue||'')||(b.date||'').localeCompare(a.date||'')), sources=health?.sources||{}, flags=sources['PubMed notices']?.flags||{};
const file=a=>files?.articles?.[a.pmid]||{};
const blocked=a=>file(a).status==='retracted'||flags[a.pmid]?.some(([s])=>s==='Retracted');
const stored=a=>!blocked(a)&&file(a).status==='stored'&&file(a).bytes>0&&/^\d+$/.test(a.pmid);
const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Chicago'}).format(new Date());
const date=(d,opt={month:'short',day:'numeric',year:'numeric'})=>/^\d{4}-\d\d-\d\d$/.test(d)?new Date(d+'T12:00').toLocaleDateString('en-US',opt):d||'Date unavailable';
const day=d=>date(d,{weekday:'short'}), short=d=>date(d,{month:'short',day:'numeric'});
const design=a=>a.design||a.study_type||'Study';
const journalDate=a=>a.date&&a.date>a.issue?'Journal date '+date(a.date):date(a.date);
const issue=issues.find(r=>r.date===(path.split('/')[1]||params.get('issue')||location.hash.slice(6)))||latest;
const id=params.get('pmid'), view=params.get('view');
const page=id?'study':path.startsWith('trials')?'trials':path.startsWith('editorial')?'methods':path.startsWith('archive')?'calendar':path.startsWith('pdfs')?'files':params.has('saved')?'saved':view==='atlas'?'watch':view==='week'?'week':view==='notices'?'notices':path.startsWith('browse')?'find':'inbox';
const paths={inbox:'',week:'?view=week',watch:'browse/?view=atlas',find:'browse/',calendar:'archive/',saved:'browse/?saved=1',files:'pdfs/',trials:'trials/',methods:'editorial/',notices:'?view=notices'};
const names={inbox:'Daily inbox',week:'Catch up',watch:'Following',find:'All research',calendar:'Past issues',saved:'Saved',files:'PDF shelf',trials:'Trial register',methods:'Search log',notices:'Source updates'};
const icons={inbox:'M3 13l3-9h12l3 9v7H3z M3 13h5l2 3h4l2-3h5',week:'M3 6h12M3 12h10M3 18h12M17 9l4 3-4 3',watch:'M4 19v-3m5 3v-8m5 8V6m5 13V2',find:'M10 18a8 8 0 1 0 0-16 8 8 0 1 0 0 16m6-2 6 6',calendar:'M3 5h18v16H3z M3 10h18M8 2v6m8-6v6',saved:'M6 3h12v18l-6-4-6 4z',files:'M3 4h6l3 3h9v13H3z M3 11h18',trials:'M8 3h8m-6 0v7l-6 10h16l-6-10V3 M8 14h8',methods:'M12 21a9 9 0 1 0 0-18 9 9 0 1 0 0 18M12 10v6m0-9v1',notices:'M3 5h18v14H3z M4 6l8 7 8-7'};
const icon=k=>'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+icons[k]+'"/></svg>';
const link=(p,label=names[p])=>'<a href="'+url(paths[p])+'" '+(p===page?'aria-current="page"':'')+'>'+icon(p)+label+'</a>';
function get(k,fallback){try{return JSON.parse(localStorage.getItem(k))??fallback}catch{return fallback}}
function put(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true}catch{$('#notice').textContent='Storage unavailable. Changes are temporary.';return false}}
const saved=get('pde-reading-v1',{}), follows=get('field-follows',[]), previous=get('field-reviewed','');
const pmid=a=>url('study/?pmid='+enc(a.pmid)), pub=a=>'https://pubmed.ncbi.nlm.nih.gov/'+enc(a.pmid)+'/';
const issueURL=d=>url('issues/'+d+'/');
const quick=a=>quotes?.briefs?.[a.pmid]||{};
// Only an explicitly headed results section is automatically labeled as results.
const result=a=>{
 const text=a.abstract||'';
 const section=text.match(/(?:^|\s)(?:RESULTS?|FINDINGS):?\s+([\s\S]+?)(?=\s+(?:CONCLUSIONS?(?: AND RELEVANCE)?|INTERPRETATION|DISCUSSION|LIMITATIONS|FUNDING|TRIAL REGISTRATION):?\s|$)/);
 if(section)return section[1].trim();
 return '';
};
const cleanLink=x=>/^https:\/\//i.test(x||'')?e(x):'';
function links(a){
 const f=file(a),full=cleanLink(f.source_pdf||a.pdf_url||a.full_text_url);
 return '<div class="links"><a href="'+pub(a)+'">PubMed ↗</a>'+(a.doi?'<a href="https://doi.org/'+e(encodeURI(a.doi))+'">DOI ↗</a>':'')+(blocked(a)?'':stored(a)?'<a href="'+url('pdfs/files/'+a.pmid+'.pdf')+'">PDF ↗</a>':full?'<a href="'+full+'">Source text ↗</a>':'')+'</div>';
}
const warning=a=>(flags[a.pmid]||[]).map(([kind,key])=>'<a class="warning" href="https://pubmed.ncbi.nlm.nih.gov/'+enc(key)+'/">'+e(kind)+' · See PubMed notice ↗</a>').join('')||(blocked(a)?'<strong class="warning">Retracted</strong>':'');
const state=a=>saved[a.pmid]||{};
const actions=a=>'<div class="actions"><button data-save="'+a.pmid+'" aria-pressed="'+!!state(a).saved+'">'+icon('saved')+(state(a).saved?'Saved':'Save')+'</button><button data-read="'+a.pmid+'">'+(state(a).read?'✓ Read':'Mark read')+'</button></div>';
const partial=!!(latest.failed_topics?.length||/incomplete/i.test(latest.search_status));
const failed=health?.outcome==='failure'&&(health.attempt||'').slice(0,10)>=latest.date;
const status=failed?'Search failed':partial?'Partial coverage':latest.date!==today?'Last search':'Search complete';
const header=()=>`<a class="skip" href="#content">Skip to content</a><aside class="rail">
<a class="logo" href="${root}"><img width="43" height="43" alt="" src="${url('folio.svg')}"><span>Push Dose<br>Evidence</span></a>
<button id="menu" aria-expanded="false" aria-controls="nav">Menu ☰</button>
<nav id="nav">${['inbox','week','watch','saved'].map(p=>link(p)).join('')}<h2>Library</h2>${['find','calendar','files','trials','notices'].map(p=>link(p)).join('')}<div class="health">${link('methods')}<small>${status} · ${short(latest.date)}</small></div></nav></aside>
<div class="work"><header><form action="${url('browse/')}" role="search">${icon('find')}<input type="search" name="q" aria-label="Search all studies" placeholder="Study, drug, PMID or DOI" value="${e(params.get('q'))}"><button>Search</button></form><span>Emergency medicine<br> &amp; pharmacotherapy</span></header>
<main id="content" tabindex="-1"><div id="notice" role="status"></div>${failed?'<p class="alert">Search failed on '+date(health.attempt.slice(0,10))+'. Showing the last available records. <a href="'+url('editorial/')+'">Search log</a></p>':''}${!historyData||!files||!health?'<p class="alert">Some sources are unavailable. Check the <a href="'+url('editorial/')+'">search log</a>.</p>':''}<div id="screen"></div></main></div>`;
const match=(a,q)=>q.toLowerCase().trim().split(/\s+/).every(w=>[a.title,a.abstract,a.topic,a.journal,a.authors,a.pmid,a.doi,design(a)].join(' ').toLowerCase().includes(w));
const display=a=>byID.get(String(a.pmid))||a;
function excerpt(a){
 if(blocked(a))return '';
 const quote=result(a),text=quote||a.abstract||'';
 if(!text)return '<p>No indexed abstract in this record.</p>';
 const sentences=text.split(/(?<=[.!?])\s+(?=[A-Z])/);
 let part=sentences[0];
 for(let i=1;i<sentences.length&&part.length+sentences[i].length<680;i++)part+=' '+sentences[i];
 if(part!==text)part+=' …';
 return '<h3>'+(quote?'Results excerpt':'Abstract excerpt')+'</h3><p class="extract">'+e(part)+'</p>';
}
function plot(a){
 const f=figures?.[a.pmid]?.figure;
 if(blocked(a)||!f?.rows?.length||!f.rows.every(r=>Number.isFinite(r.value)))return '';
 const bars=f.type==='bars';
 if(bars?!f.rows.every(r=>r.value>=0&&r.value<=f.max):!f.rows.every(r=>r.low<=r.value&&r.high>=r.value&&Number.isFinite(r.low)&&Number.isFinite(r.high)))return '';
 const base=bars||f.type==='difference'?0:1;
 const min=bars?0:Math.min(base,...f.rows.map(r=>r.low)),max=bars?f.max:Math.max(base,...f.rows.map(r=>r.high));
 if(max<=min)return '';
 const pc=v=>100*(v-min)/(max-min);
 return `<figure><b>${e(f.title)}</b><small>${e(f.measure||f.unit)} ${e(f.interval)}</small>${f.rows.map(r=>`<div class="value">${e(r.label)}<strong>${r.value}${bars?e(f.unit):' ('+r.low+' to '+r.high+')'}</strong></div><div class="scale" aria-hidden="true"><i style="left:${pc(base)}%"></i><b style="left:${bars?0:pc(r.low)}%;width:${bars?pc(r.value):pc(r.high)-pc(r.low)}%"></b>${bars?'':'<em style="left:'+pc(r.value)+'%"></em>'}</div>`).join('')}<div class="value">${min}<span>${max}</span></div><figcaption>${e(f.note)}</figcaption></figure>`;
}
function preview(a){
 return `<div class="label">Quick read <span>PMID ${e(a.pmid)}</span></div>${warning(a)}<h2><a href="${pmid(a)}">${e(figures?.[a.pmid]?.headline||a.title)}</a></h2><small>${e(a.journal)} · ${e(journalDate(a))}</small>${plot(a)||excerpt(a)}<a class="primary" href="${pmid(a)}">Read record →</a>${actions(a)}${links(a)}`;
}
function row(a,i){
 const extra=(stored(a)?' · PDF':'')+(a.previously_secondary?' · Previously listed':'')+(a.late_indexed?' · Late indexed':'');
 return `<article class="row" data-key="${a.pmid}"><a class="pick" href="${pmid(a)}"><span class="number">${String(i+1).padStart(2,'0')}</span><span><span class="subject">${e(a.topic)} <span> / ${e(design(a))}</span></span><strong>${e(a.title)}</strong><small>${e(a.journal)} · ${e(journalDate(a))}${page!=='inbox'&&a.issue?' · Found '+short(a.issue):''}${extra}${state(a).read?' · Read':''}</small></span></a><button aria-label="Save study ${i+1}" title="Save" aria-pressed="${!!state(a).saved}" data-save="${a.pmid}">${icon('saved')}</button>${warning(a)}</article>`;
}
let rows=[],current,limit=30;
function populate(list,empty='No matches. Try a different date or search.'){
 rows=list;current=rows.find(x=>x.pmid===current?.pmid)||rows[0];
 $('#total').textContent=rows.length+' '+(rows.length===1?'record':'records');
 $('#rows').innerHTML=rows.slice(0,limit).map(row).join('')+(rows.length>limit?'<button id="more">Show more ↓</button>':'')||'<p class="blank">'+e(empty)+'</p>';
 if($('#more'))$('#more').onclick=()=>{limit+=30;populate(rows)};
 select(current);
}
function select(a){
 current=a;
 for(const node of all('.row'))node.classList.toggle('active',node.dataset.key===a?.pmid);
 $('#peek').innerHTML=a?preview(a):'<h2>Keep exploring</h2><p>Check the previous week or follow a treatment across the archive.</p>'+link('week')+link('watch');
}
const split='<div class="split"><section><div id="bar"><span id="total" aria-live="polite"></span><span id="filters"></span></div><div id="rows"></div></section><aside id="peek" aria-label="Study preview" aria-live="polite"></aside></div>';
const title=(s,k='')=>'<div class="title"><div><div class="label">'+e(k)+'</div><h1>'+e(s)+'</h1></div></div>';
const when=d=>date(d,{weekday:'long',month:'long',day:'numeric'});
function inbox(){
 const index=issues.indexOf(issue),start=Math.max(0,Math.min(index-3,issues.length-7));
 const days=issues.slice(start,start+7).reverse();
 const backfill=issue.issue_type==='missed_run_recovery'||issue.date<=historyData?.end;
 $('#screen').innerHTML=title(when(issue.date), (issue===latest?'Latest inbox':backfill?'Reconstructed issue':'Past inbox')+'  /  '+issue.date.slice(0,4))+
 '<nav class="strip" aria-label="Issue dates">'+days.map(d=>`<a href="${issueURL(d.date)}" ${issue.date===d.date?'aria-current="date"':''}>${day(d.date)} <b>${+d.date.slice(8)}</b></a>`).join('')+'</nav>'+
 `<div class="summary">${issue.articles.length} treatment studies · ${issue.secondary_articles?.length||0} broader <a href="${url('editorial/?issue='+issue.date)}">${e(issue.search_status||'Coverage')} ↗</a></div>`+split;
 $('#filters').innerHTML='<button data-lane="articles" aria-pressed="true">Treatment</button><button data-lane="secondary_articles" aria-pressed="false">Broader</button>';
 function show(k){
  all('[data-lane]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.lane===k));
  populate((issue[k]||[]).map(display),k!=='articles'?'No additional records here.':issue.failed_topics?.length||/incomplete/i.test(issue.search_status||issue.note)?'Search incomplete. No treatment studies verified.':'No eligible treatment studies in this issue.');
 }
 all('[data-lane]').forEach(b=>b.onclick=()=>show(b.dataset.lane));
 show('articles');
 if(!issue.articles.length&&issue.secondary_articles?.length){ const note=document.createElement('p');note.className='note';note.textContent=issue.secondary_articles.length+' broader records are available in the Broader tab.';$('#rows').append(note); }
}
function discovery(){
 const term=params.get('q')||'';
 const week=issues.filter(r=>(Date.parse(latest.date)-Date.parse(r.date))<604800000);
 const since=previous?issues.filter(r=>r.date>previous):week;
 const options=(label,list,key)=>'<select aria-label="'+label+'" id="'+key+'"><option value="">'+label+'</option>'+[...new Set(list.filter(Boolean))].sort().map(t=>'<option>'+e(t)+'</option>').join('')+'</select>';
 const hint={week:'Review missed issues, then mark the latest date as covered on this device.',watch:'Follow a drug or clinical term. Matches use indexed text, not verified treatment relationships.',saved:'Saved on this browser.',files:'Stored PDFs with verified archive entries. Other full-text links appear in study records.'};
 const suggestions=['push dose','epinephrine','norepinephrine','phenylephrine','magnesium migraine','magnesium atrial fibrillation','magnesium metoprolol','magnesium diltiazem','ketamine','toxicology'];
 const chips=[...new Set([...follows,...suggestions])].map(v=>'<button data-term="'+e(v)+'">'+e(v)+'</button>').join('');
 $('#screen').innerHTML=title(names[page],'Research library')+(hint[page]?'<p>'+hint[page]+'</p>':'')+
 (page==='watch'?'<div class="chips">'+chips+'</div>':'')+
 (page==='week'?'<div class="tools"><select id="period" aria-label="Period"><option>Latest seven days</option><option '+(previous?'selected':'disabled')+'>Since '+e(previous||'last review')+'</option></select><button id="done">Reviewed through '+short(latest.date)+' ✓</button></div>':'')+
 '<div class="tools"><input type="search" aria-label="Filter these results" id="term" placeholder="Filter these results" value="'+e(term)+'">'+options('Topic',library.map(a=>a.topic),'topic')+options('Study design',library.map(design),'type')+options('Journal',library.map(a=>a.journal),'journal')+'<input type="date" aria-label="Issue date" id="issued"><button id="reset">Reset</button></div><div id="follow"></div>'+split;
 const q=$('#term'),topic=$('#topic'),type=$('#type'),issued=$('#issued'),journal=$('#journal');
 const presets={pressor:'vasopressor',push:'push dose',epi:'epinephrine bolus',norepi:'norepinephrine bolus',phenyl:'phenylephrine bolus',mg:'magnesium',migraine:'magnesium migraine',af:'magnesium atrial fibrillation',metoprolol:'magnesium metoprolol',diltiazem:'magnesium diltiazem',resus:'resuscitation',tox:'toxicology',critical:'critical care',ketamine:'ketamine',txa:'tranexamic acid'};
 if(page==='watch'&&params.has('collection'))q.value=presets[params.get('collection')]||'';
 if(params.get('topic'))topic.value=params.get('topic');
 if(params.get('type')){
  const filter=params.get('type');type.value=filter;
  if(!type.value)type.value=[...type.options].find(o=>o.value.toLowerCase().includes(filter.toLowerCase()))?.value||'';
 }
 if(page==='files'&&location.hash.startsWith('#date-'))issued.value=issue.date;
 $('#filters').innerHTML='<button id="unread" aria-pressed="false">Unread only</button>';
 let unread=false;
 function refresh(){
  const t=q.value.trim().toLowerCase(),idx=follows.indexOf(t);
  const feed=page==='week'?($('#period').selectedIndex?since:week).flatMap(items).map(display):library;
  const termOK=a=>t?match(a,t):page!=='watch'||!follows.length||follows.some(v=>match(a,v));
  const filtered=feed.filter(a=>(page!=='files'||stored(a))&&(page!=='saved'||state(a).saved)&&(!topic.value||topic.value===a.topic)&&(!type.value||type.value===design(a))&&(!journal.value||a.journal===journal.value)&&(!issued.value||issued.value===a.issue)&&(!unread||!state(a).read)&&termOK(a));
  $('#follow').innerHTML=t?'<button id="toggle">'+(idx<0?'+ Follow ':'Unfollow ')+e(t)+'</button>':page==='watch'?'<p>'+e(follows.length?'Following '+follows.join(', '):'Choose a term above to start following it. Showing all studies.')+'</p>':'';
  if(t)$('#toggle').onclick=()=>{if(idx<0)follows.push(t);else follows.splice(idx,1);put('field-follows',follows);refresh()};
  limit=30;populate([...new Map(filtered.map(a=>[a.pmid,a])).values()],page==='week'?'No matching records for this period.':page==='saved'?'Use the bookmark beside a title to keep it here.':undefined);
 }
 all('.tools input,.tools select').forEach(el=>el.oninput=refresh);
 $('#unread').onclick=()=>{unread=!unread;$('#unread').setAttribute('aria-pressed',unread);refresh()};
 $('#reset').onclick=()=>{q.value=topic.value=type.value=issued.value=journal.value='';unread=false;$('#unread').setAttribute('aria-pressed','false');refresh()};
 all('[data-term]').forEach(b=>b.onclick=()=>{q.value=b.dataset.term;refresh()});
 if($('#done'))$('#done').onclick=()=>{if(put('field-reviewed',latest.date))location.reload()};
 refresh();
}
function study(){
 const a=byID.get(id);
 if(!a){$('#screen').innerHTML=title('Record unavailable')+link('find');return}
 document.title=a.title+' | Push Dose Evidence';
 const key='pde-notes-v1:'+id,notes=get(key,[]);
 const related=library.filter(b=>b.pmid!==a.pmid&&b.topic===a.topic&&!blocked(b)).slice(0,4);
 const brief=quick(a);
 const abstract=(a.abstract||'').split(/\s+(?=[A-Z][A-Z ]{3,40}: )/g).map(p=>'<p>'+e(p)+'</p>').join('');
 $('#screen').innerHTML=`<div class="paper"><section><a href="${a.issue?issueURL(a.issue):url('browse/')}">← ${a.issue?date(a.issue)+' inbox':'All research'}</a>
 <div class="label">${e(a.topic)} / ${e(design(a))}</div>${warning(a)}
 <h1>${e(a.title)}</h1><p>${e(a.journal)} · ${e(journalDate(a))}</p><details><summary>Authors &amp; identifiers</summary>${e(a.authors)}<p>PMID ${e(id)} · ${e(a.doi)}</p></details>
 ${actions(a)}${links(a)}
 ${blocked(a)?'<p>This record is preserved for reference. Read the retraction before citing it.</p>':`
 <p class="note">Automated screening of indexed text. Check the original study for limitations, safety and applicability. PDF availability does not imply full-text review.</p>
 ${result(a)?excerpt(a):''}${plot(a)}
 ${brief.limitations_quotes?.length?'<h3>Limitations excerpt</h3><p>'+e(brief.limitations_quotes.join(' '))+'</p>':''}
 <h2>Indexed abstract</h2>${abstract||'No abstract available here.'}
 ${a.abstract_truncated?'<p>Excerpt only. See PubMed for the complete record.</p>':''}
 <section id="club"><h2>Journal club</h2><small>Notes stay in this browser. Do not include patient information.</small>
 ${['Population and setting','Intervention and comparison','Outcomes, uncertainty and harms','Limitations and relevance to your ED'].map((t,i)=>'<label>'+t+'<textarea rows="2">'+e(notes[i])+'</textarea></label>').join('')}
 <button id="export">Export notes</button></section>`}
 </section><aside><h3>Sources</h3>${links(a)}<button id="ris">Export citation (RIS)</button><h3>In ${e(a.topic)}</h3>${related.map(b=>'<a href="'+pmid(b)+'">'+e(b.title)+'</a>').join('')}</aside></div>`;
 const download=(name,txt)=>{
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/plain'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
 };
 $('#ris').onclick=()=>download(id+'.ris',['TY  - JOUR','TI  - '+a.title,'JO  - '+a.journal,'PY  - '+String(a.date).slice(0,4),...String(a.authors||'').split(', ').map(n=>'AU  - '+n),'DO  - '+(a.doi||''),'UR  - '+pub(a),'ER  - '].join('\r\n'));
 if($('#club')){
  $('#club').oninput=()=>put(key,all('textarea').map(n=>n.value));
  $('#export').onclick=()=>download(id+'.txt',[a.title,pub(a),...all('textarea').map(n=>n.parentElement.firstChild.textContent+'\n'+n.value)].join('\n\n'));
 }
}
function calendar(){
 const months=[...new Set(issues.map(r=>r.date.slice(0,7)))];
 $('#screen').innerHTML=title('Past issues','Archive')+'<p>Counts show selected treatment studies. Earlier issues through '+date(historyData?.end)+' are retrospective selections.</p><div class="months">'+months.map(m=>'<section><h2>'+date(m+'-01',{month:'long',year:'numeric'})+'</h2><div>'+issues.filter(r=>r.date.startsWith(m)).reverse().map(r=>'<a href="'+issueURL(r.date)+'">'+short(r.date)+' <b>'+r.articles.length+'</b></a>').join('')+'</div></section>').join('')+'</div>';
}
function trials(){
 $('#screen').innerHTML=title('Trial register','ClinicalTrials.gov')+'<p>Registry snapshot · '+date(watch?.as_of)+' · '+(watch?.successful_queries??0)+' of '+(watch?.attempted_queries??0)+' searches. Registrations are not outcomes.</p><div class="tools"><input aria-label="Find trial" placeholder="Drug, NCT or recruitment status" id="trial"></div><div id="list"></div>';
 function show(){
  const matches=watch?.studies.filter(t=>JSON.stringify(t).replaceAll('_',' ').toLowerCase().includes($('#trial').value.toLowerCase()));
  $('#list').innerHTML=matches?.map(t=>`<section class="entry"><small>${e(t.nct_id)} · ${e(t.status.replaceAll('_',' '))}</small><h2><a href="https://clinicaltrials.gov/study/${e(t.nct_id)}">${e(t.title)} ↗</a></h2>${e(t.interventions.map(i=>i.name).join(' · '))}<p>Enrollment ${e(t.enrollment??'unknown')} · Primary completion ${e(t.primary_completion_date||'unknown')} ${e(t.primary_completion_date_type)}</p></section>`).join('')||(watch?'No matching trials.':'Registry unavailable.');
 }
 $('#trial').oninput=show;show();
}
function notices(){
 const seen=new Set(library.map(a=>a.doi?.toLowerCase()));
 $('#screen').innerHTML=title('Source updates','Independent checks')+'<p>Separate from the screened inbox. Feed dates can reflect a later journal issue or enforcement report.</p>'+
 Object.entries(sources).reverse().map(([name,s])=>'<section class="entry"><h2>'+e(name)+'</h2><small>'+e(s.status)+' · '+e(s.asof?.slice(0,10))+' · '+(s.checked??'Unknown')+' records checked'+(s.available?' of '+s.available+' over 14 days':'')+'</small>'+
 (name.startsWith('FDA')?'<p>Drug enforcement reports. Confirm affected products and lots with the FDA.</p>':name.startsWith('NEJM')?'<p>Selected titles from the current feed. Previously indexed DOIs are omitted.</p>':'')+
 (s.flags?Object.keys(s.flags).map(k=>byID.has(k)?'<article>'+warning(byID.get(k))+'<a href="'+pmid(byID.get(k))+'">'+e(byID.get(k).title)+'</a></article>':'').join(''):
 s.items?.filter(a=>!a.doi||!seen.has(a.doi)).map(a=>'<article><small>'+e(a.date)+' '+e(a.code)+'</small><a href="'+cleanLink(a.url)+'">'+e(a.title)+' ↗</a></article>').join(''))+'</section>').join('');
}
function methods(){
 const r=issue;
 $('#screen').innerHTML=title('Search log',date(r.date))+`<div class="log"><h2>${e(r.search_status||'Historical selection')}</h2><p>${e(r.note)}</p>
 <p>${e(r.completed_at||'')}</p><h2>Other sources</h2>${Object.entries(sources).map(([n,s])=>'<p>'+e(n)+' · '+e(s.status)+' · Last verified '+e(s.asof||'unknown')+'</p>').join('')}
 <p>History ${historyData?'available':'unavailable'} · PDFs ${files?'indexed':'unavailable'} · Publication updates ${health?'loaded':'unavailable'}</p>
 <h2>How to interpret the inbox</h2><p>Automated title and abstract screening separates acute medication studies from broader research. Selection is limited. Ordering reflects relevance rules, not certainty of evidence. Issue dates show discovery, which can differ from publication. An empty inbox does not exclude new studies.</p><p>Updates use PubMed and Europe PMC. PubMed notices cover the local index. NEJM feed matches, FDA recalls and ClinicalTrials.gov registrations are independent checks. Coverage is selective. This service is not a substitute for reviewing original evidence.</p>
 <details><summary>Queries and retrieval counts</summary>${Object.entries(r.search_details||{}).map(([k,v])=>'<p>'+e(k)+' · '+v.retrieved+' / '+(v.matched??'?')+' · '+e(v.status)+'</p>').join('')||'Query details unavailable.'}</details></div>`;
}
function render(){
 if(page==='study')study();
 else if(page==='calendar')calendar();
 else if(page==='inbox')inbox();
 else if(page==='trials')trials();
 else if(page==='methods')methods();
 else if(page==='notices')notices();
 else discovery();
}
const backup=document.body;
const body=document.createElement('body');
body.innerHTML=header();
backup.replaceWith(body);
try{
 document.title=(names[page]||'Study')+' | Push Dose Evidence';
 render();
}catch(error){body.replaceWith(backup);throw error}
all('link[rel=stylesheet]').forEach(el=>{if(el!==css)el.disabled=true});
css.media='all';
$('#menu').onclick=()=>$('#menu').setAttribute('aria-expanded',$('#nav').classList.toggle('open'));
document.addEventListener('keydown',ev=>{
 if(ev.key==='Escape'){$('#nav').classList.remove('open');$('#menu').setAttribute('aria-expanded','false')}
 if(ev.key==='/'&&!ev.ctrlKey&&!ev.metaKey&&!/INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)){ev.preventDefault();$('header input').focus()}
});
body.addEventListener('click',ev=>{
 const pick=ev.target.closest('.pick');
 if(pick&&ev.detail!==0&&matchMedia('(min-width:1080px)').matches&&!ev.ctrlKey&&!ev.metaKey&&!ev.shiftKey){
  const a=byID.get(pick.parentElement.dataset.key);
  if(a===current)return;
  ev.preventDefault();select(a);$('#peek').scrollTop=0;return;
 }
 const btn=ev.target.closest('[data-save],[data-read]');
 if(!btn)return;
 const k=btn.dataset.save||btn.dataset.read,a=byID.get(k),field=btn.dataset.save?'saved':'read';
 saved[k]={...state(a),[field]:!state(a)[field]};
 if(!saved[k].read&&!saved[k].saved)delete saved[k];
 put('pde-reading-v1',saved);
 if(page==='study'){$('.actions').outerHTML=actions(a)}
 else if(page==='saved'||$('#unread')?.getAttribute('aria-pressed')==='true')$('#term').dispatchEvent(new Event('input'));
 else populate(rows);
 const focus=btn.dataset.save?'data-save':'data-read';
 document.querySelector('['+focus+'="'+k+'"]')?.focus({preventScroll:true});
});
})().catch(error=>{
 console.warn('Fieldbook unavailable',error);
 const p=document.createElement('p');p.textContent='Interactive reader unavailable. Showing the static site. Reload to try again.';document.body.prepend(p)
});
