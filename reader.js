window.fieldbook=true;
(async function journalReader(){
'use strict';
const root=new URL('./',document.currentScript.src), path=location.pathname.slice(root.pathname.length), url=s=>new URL(s,root).href;
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
const e=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const enc=encodeURIComponent, params=new URLSearchParams(location.search);
const themeKey='pde-interval-theme';
let themeChoice=null;
try{const v=localStorage.getItem(themeKey);if(v==='light'||v==='dark')themeChoice=v}catch{}
const themeMedia=typeof matchMedia==='function'?matchMedia('(prefers-color-scheme: dark)'):null;
function applyTheme(){
 const dark=(themeChoice||(themeMedia?.matches?'dark':'light'))==='dark';
 if(document.documentElement)document.documentElement.dataset.theme=dark?'dark':'light';
 const toggle=$('#theme-button');
 if(toggle?.setAttribute){toggle.setAttribute('aria-pressed',String(dark));toggle.title=dark?'Switch to light mode':'Switch to dark mode'}
}
applyTheme();
themeMedia?.addEventListener?.('change',applyTheme);
if(!$('link[rel=icon]')){
 const icon=document.createElement('link');icon.rel='icon';icon.href=url('journal/mark.svg');document.head.append(icon)
}
const css=document.createElement('link');css.rel='stylesheet';css.href=url('journal/print.css?v=visual2');css.media='print';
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
const firstSeen=new Map();
for(const r of [...issues].reverse())for(const a of [...r.articles,...(r.secondary_articles||[])]){
 const keys=['pmid:'+a.pmid,...(a.doi?['doi:'+a.doi.toLowerCase()]:[])];
 const prior=keys.map(k=>firstSeen.get(k)).find(Boolean);
 if(prior&&prior<r.date)a.earlier=prior;
 keys.forEach(k=>firstSeen.set(k,prior||r.date));
}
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
const design=a=>String(a.pmid)==='43009305'?'Observational study':a.design||a.study_type||'Study';
const journalDate=a=>a.date&&a.date>a.issue?'Journal date '+date(a.date):date(a.date);
const issue=issues.find(r=>r.date===(path.split('/')[1]||params.get('issue')||location.hash.slice(6)))||latest;
const id=params.get('pmid')||location.hash.match(/^#pmid-(\d+)$/)?.[1], view=params.get('view');
const page=id?'study':path.startsWith('trials')?'trials':path.startsWith('editorial')?'methods':path.startsWith('archive')?'calendar':path.startsWith('pdfs')?'files':params.has('saved')?'saved':view==='atlas'?'watch':view==='week'?'week':view==='notices'?'notices':path.startsWith('browse')?'find':'inbox';
const paths={inbox:'',week:'?view=week',watch:'browse/?view=atlas',find:'browse/',calendar:'archive/',saved:'browse/?saved=1',files:'pdfs/',trials:'trials/',methods:'editorial/',notices:'?view=notices'};
const icon=k=>'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+icons[k]+'"/></svg>';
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
 return '<div class="links"><a href="'+pub(a)+'">PubMed ↗</a>'+(a.doi?'<a href="https://doi.org/'+e(encodeURI(a.doi))+'">DOI ↗</a>':'')+(blocked(a)?'':stored(a)?'<a href="'+url('https://push-dose-evidence.com/pdfs/files/'+a.pmid+'.pdf')+'">PDF ↗</a>':full?'<a href="'+full+'">'+(f.source_pdf||a.pdf_url?'Source PDF':'Full text')+' ↗</a>':'')+'</div>';
}
const warning=a=>(a.earlier?'<a class="warning" href="'+issueURL(a.earlier)+'">Previously covered · '+date(a.earlier)+'</a>':'')+((flags[a.pmid]||[]).map(([kind,key])=>'<a class="warning" href="https://pubmed.ncbi.nlm.nih.gov/'+enc(key)+'/">'+e(kind)+' · See PubMed notice ↗</a>').join('')||(blocked(a)?'<strong class="warning">Retracted</strong>':''));
const state=a=>saved[a.pmid]||{};
const actions=a=>'<div class="actions"><button data-save="'+a.pmid+'" aria-pressed="'+!!state(a).saved+'">'+icon('saved')+(state(a).saved?'Saved':'Save')+'</button><button data-read="'+a.pmid+'">'+(state(a).read?'✓ Read':'Mark read')+'</button></div>';
const failed=health?.outcome==='failure'&&(health.attempt||'').slice(0,10)>=latest.date;
const match=(a,q)=>q.toLowerCase().trim().split(/\s+/).every(w=>[a.title,a.abstract,a.topic,a.journal,a.authors,a.pmid,a.doi,design(a)].join(' ').toLowerCase().includes(w));

const icons={saved:'M6 3h12v18l-6-4-6 4z',find:'M10 18a8 8 0 1 0 0-16 8 8 0 1 0 0 16M16 16l6 6'};
const names={inbox:'Daily edition',calendar:'Archive',week:'This week',find:'Research',watch:'Following',saved:'Saved',trials:'Clinical trials',files:'Full text',methods:'Methods',notices:'Safety & updates'};
const nav=k=>`<a href="${url(paths[k])}" ${page===k?'aria-current="page"':''}>${names[k]}</a>`;
const long=d=>date(d,{month:'long',day:'numeric',year:'numeric'});
const coverage=r=>r.issue_type?'Retrospective selection':r===latest&&failed?'Search failed':r.failed_topics?.length||r.capped_searches?.length||r.searches_attempted>r.searches_succeeded?'Partial search':r.search_status||'Coverage unconfirmed';
const stroke='43051983',stent='43009305';
const custom={
 [stroke]:{headline:'Thrombolysis beyond 4.5 hours in acute stroke',deck:'In eight randomized trials, patients given late thrombolysis had higher odds of an excellent functional outcome at 90 days. Symptomatic intracranial hemorrhage was more frequent.',figure:{type:'interval',title:'Thrombolysis versus control',unit:'OR',rows:[['Excellent outcome at 90 days (mRS 0–1)',1.45,1.23,1.72],['Good outcome at 90 days (mRS 0–2)',1.27,.96,1.67],['Symptomatic intracranial hemorrhage',2.2,1.17,4.13],['Mortality at 90 days',1.01,.77,1.32]].map(([label,value,low,high])=>({label,value,low,high})),note:'Eight trials, 2,548 participants. Only the first row is the primary outcome. Higher odds favor treatment for functional outcomes and indicate harm for bleeding or death.'}},
 [stent]:{headline:'Dual antiplatelet therapy after emergent carotid stenting',deck:'In a population-based study in Catalonia, emergent dual antiplatelet therapy was associated with better 90-day functional outcomes. Residual confounding could explain part of the association.'}
};
const feature=a=>blocked(a)?{}:custom[a.pmid]||figures?.[a.pmid]||{};
const category=a=>a.pmid==stent?'Observational study':design(a);
const label=a=>`<div class="eyebrow"><a href="${url('browse/?topic='+enc(a.topic||''))}">${e(a.topic||'Research')}</a>　/　${e(category(a))}</div>`;
const source=a=>`<div class="cite">${e(a.journal)} · ${e(journalDate(a))}</div>`;
const row=(a,i=0)=>`<article class="row"><div class="index">${String(i+1).padStart(2,'0')}</div><div>${label(a)}${warning(a)}<h3><a href="${pmid(a)}">${e(a.title)}</a></h3>${source(a)}
${!blocked(a)&&(feature(a).deck||result(a))?`<details><summary>${feature(a).deck?'Read summary':'Results excerpt'}</summary><p>${e(feature(a).deck||result(a))}</p></details>`:''}</div>
<div class="access">${actions(a)}${links(a)}</div></article>`;
const art=a=>a.pmid==stroke&&!blocked(a)?`<figure class="art"><a href="${pmid(a)}"><img width="1536" height="1024" fetchpriority="high" src="${url('journal/window.webp')}" alt="Conceptual illustration of a medication vial casting a shadow across a clock dial"></a><figcaption>AI-generated editorial illustration</figcaption></figure>`:'';

function plot(a,f){
 if(!f?.rows?.length||blocked(a))return '';
 const bars=f.type==='bars',ratio=f.type==='interval',ref=ratio?1:0;
 const nums=f.rows.flatMap(r=>bars?[r.value]:[r.low,r.high,r.value]);
 if(!nums.every(Number.isFinite)||ratio&&Math.min(...nums)<=0)return '';
 const transform=x=>ratio?Math.log(x):x;
 const span=Math.max(...[ref,...nums].map(v=>Math.abs(transform(v))))||1;
 const x=v=>bars?100*v/Math.max(f.max||1,...nums,1):50+47*transform(v)/span;
 return `<figure class="plot"><div class="eyebrow">${e(f.basis||'Reported outcomes')}</div><h3>${e(f.title)}</h3>
 <p>${bars?e(f.unit||'Reported values'):e(f.measure||f.unit)+' · '+e(f.interval||'95% CI')+' · '+(ratio?'log scale, null = 1':'null = 0')}</p>
 ${f.rows.map(r=>`<div class="metric"><span>${e(r.label)}</span><div class="track ${bars?'bar':''}" aria-hidden="true"><i style="left:${bars?0:x(r.low)}%;width:${bars?x(r.value):x(r.high)-x(r.low)}%"></i>${bars?'':`<b style="left:${x(r.value)}%"></b>`}</div><strong>${r.value}${bars?e(f.unit):` (${r.low} to ${r.high})`}</strong></div>`).join('')}
 <figcaption>${e(f.note)} <a href="${pub(a)}">Source · PMID ${e(a.pmid)}</a></figcaption></figure>`
}

// Conceptual line illustrations, never patient traces or measured results.
function editorialArt(a){
 const topic=String(a?.topic||'Daily literature'), key=topic.toLowerCase();
 const motifs=[
 [/sedat|rsi|airway|intubat/,'Airway and sedation','<path d="M150 45C112 45 90 72 90 110c0 24 14 40 33 52v42h49v-45c22-11 35-32 35-58 0-32-22-56-57-56Z"/><path d="M108 112h37q25 0 25 26v83m-13-83h26m-26 13h26m-26 13h26"/><path d="M62 105h65q29 0 29 32v84" stroke-width="5"/><path d="M45 94v22m0-11h17"/>'],
 [/card|arrhythm|resusc|shock|hemodyn/,'Cardiovascular medicine','<path d="M150 210C110 179 65 143 65 99c0-51 61-63 85-18 24-45 85-33 85 18 0 44-45 80-85 111Z"/><path d="M42 130h63l14-23 20 52 22-76 17 47h80"/>'],
 [/neuro|stroke|migraine|seiz/,'Neurologic medicine','<path d="M150 57c-31-29-67-4-67 24-34 8-41 51-17 69-8 36 35 60 61 40 10 22 23 18 23 18V57Zm0 0c31-29 67-4 67 24 34 8 41 51 17 69 8 36-35 60-61 40-10 22-23 18-23 18"/><path d="M83 81q35-8 43 23m-60 46q24-24 56-7m95-62q-35-8-43 23m60 46q-24-24-56-7"/>'],
 [/infect|sepsis|antibiot/,'Infectious disease','<g transform="rotate(-35 150 130)"><rect x="75" y="90" width="150" height="80" rx="40"/><path d="M150 90v80"/><path d="M90 130h45m-22-22v44"/></g><circle cx="230" cy="62" r="15"/><circle cx="65" cy="202" r="11"/>'],
 [/toxic|overdose|poison/,'Toxicology','<path d="M125 45h50m-40 0v65l-65 90q-8 14 10 14h140q18 0 10-14l-65-90V45"/><path d="M100 165h100"/><circle cx="139" cy="184" r="7"/><circle cx="166" cy="197" r="4"/>'],
 [/pulm|respir|asthma/,'Respiratory medicine','<path d="M150 45v68m0-20-35 35m35-35 35 35M130 80C95 55 50 120 50 177q0 36 40 25l40-20Zm40 0c35-25 80 40 80 97q0 36-40 25l-40-20Z"/>']
 ];
 const match=motifs.find(([re])=>re.test(key));
 const drawing=match?.[2]||'<rect x="111" y="49" width="78" height="26" rx="3"/><path d="M120 75v24l-22 24v83q0 12 12 12h80q12 0 12-12v-83l-22-24V75M98 145h104M98 187h104"/><path d="M137 166h26m-13-13v26"/>';
 return `<figure class="editorial-art"><svg viewBox="0 0 480 320" role="img" aria-label="${e(match?.[1]||'Pharmacotherapy')} conceptual illustration"><g fill="none" stroke="currentColor" opacity=".16" stroke-width=".7"><circle cx="240" cy="150" r="118"/><circle cx="240" cy="150" r="105"/><path d="M30 150h420M240 22v256"/><path d="M35 35h30m-30 0v30m410-30h-30m30 0v30M35 270h30m-30 0v-30m410 30h-30m30 0v-30"/></g><g transform="translate(90 20)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">${drawing}</g><text x="35" y="300" fill="currentColor" font-size="9" letter-spacing="2">PUSH DOSE EVIDENCE / EDITORIAL STUDIES</text></svg><figcaption>${e(match?.[1]||topic)} · Conceptual illustration, not study data</figcaption></figure>`;
}

function home(){
 const r=issue,[a,...rest]=r.articles.filter(a=>!a.earlier&&!blocked(a)),f=a&&feature(a);
 const other=[...r.articles.filter(a=>a.earlier||blocked(a)),...(r.secondary_articles||[])];
 const h=coverage(r),older=issues[issues.indexOf(r)+1], newer=issues[issues.indexOf(r)-1];
 const image=a&&art(a);
 const chart=a&&plot(a,f.figure);
 const illustration=!image&&!chart?editorialArt(a):'';
 const edition=(t,l,arrow)=>t?`<a href="${issueURL(t.date)}" aria-label="${l} edition" title="${long(t.date)}">${arrow}</a>`:'';
 return `${!path&&!params.has("issue")?`<section class="publication-intro" aria-label="About Push Dose Evidence"><div><p class="intro-kicker">Independent medical literature surveillance</p><h2>From emerging research to informed practice.</h2></div><div><p>Daily literature updates in emergency medicine, critical care, toxicology and pharmacotherapy, for healthcare professionals.</p><a href="/editorial/#about">About the publication</a> <span aria-hidden="true">·</span> <a href="/editorial/">Our methodology →</a></div></section>`:""}<div class="dateline"><div class="dates">${edition(older,'Previous','←')}<a href="${url(paths.calendar)}">${date(r.date,{weekday:'short',month:'long',day:'numeric',year:'numeric'})}</a>${edition(newer,'Next','→')}</div><a href="${url('editorial/?issue='+r.date)}">${e(h)} ↗</a></div>
 ${a?`<section class="lead ${image?'cover':chart?'quant':'illustrated'}">
 <div class="story">${image?label(a).replace("Systematic review / meta-analysis","Meta-analysis"):label(a)}${warning(a)}
 <h1><a href="${pmid(a)}">${image?'Can thrombolysis help after 4.5&nbsp;hours?':e(f.headline||a.title)}</a></h1>
 <p>${image?'Across eight trials in selected patients with ischemic stroke, late thrombolysis improved the odds of an excellent 90-day outcome but increased symptomatic intracranial bleeding.':e(f.deck||result(a))}</p>
 <div class="tools"><a class="read" href="${pmid(a)}">Read study　↗</a>${actions(a)}</div></div>
 ${image||chart||illustration}</section><div class="credit">${source(a)}${links(a)}</div>
 ${image&&chart?`<details class="evidence"><summary>View outcomes and confidence intervals</summary>${chart}</details>`:''}`:
 `<section class="lead illustrated"><div><h1>${h==='Search completed'&&!other.length?'No eligible studies identified':h==='Partial search'?'Search incomplete':other.length?'Other studies in this edition':'No featured studies available'}</h1><p class="reading">${e(r.note)}</p></div>${illustration}</section>`}
 <div class="issueHead"><h2>Research index</h2><div><button data-set="all" aria-pressed="true">All (${rest.length+other.length})</button><button data-set="treatment" aria-pressed="false">Treatment (${rest.length})</button><button data-set="more" aria-pressed="false">Broader research (${other.length})</button></div></div>
 <section id="treatment">${rest.map(row).join('')||'<p>No further treatment studies.</p>'}</section><section id="moreResearch">${other.map((s,i)=>row(s,i+rest.length)).join('')||'<p>No additional studies listed.</p>'}</section>
 <div class="dates end">${older?`<a href="${issueURL(older.date)}">← ${long(older.date)}</a>`:''}${nav('calendar')}${nav('week')}</div>`;
}
function paper(a){
 if(!a){$('#screen').innerHTML='<h1>Study unavailable</h1>'+nav('find');return}
 const f=feature(a),key='pde-notes-v1:'+id,notes=get(key,[]),brief=quick(a);
 const related=library.filter(b=>b.pmid!==id&&b.topic===a.topic&&!blocked(b)).slice(0,4);
 const sections=(a.abstract||'').split(/\s+(?=[A-Z][A-Z ]{3,40}: )/g);
 const text=sections.map(s=>'<p>'+e(s).replace(/^([A-Z][A-Z ]{3,40}): /,(_,k)=>'<strong>'+k[0]+k.slice(1).toLowerCase()+'. </strong>')+'</p>').join('');
 const findings=result(a), excerpt=findings.match(/^.{1,490}?[.!?](?=\s|$)/)?.[0];
 $('#screen').innerHTML=`<article class="paper"><div class="dateline"><a href="${a.issue?issueURL(a.issue):url('browse/')}">← ${a.issue?long(a.issue):'Research'}</a>${actions(a)}</div>
 ${label(a)}${warning(a)}<h1>${e(a.title)}</h1>${source(a)}
 <details><summary>Authors & identifiers</summary>${e(a.authors||'See source')}<p>PMID ${e(id)} · ${e(a.doi)}</p></details>
 ${links(a)}<div class="columns"><section id="overview">${blocked(a)?'<p>Retracted. Review the notice before citing.</p>':`
 <div class="eyebrow">Automated summary · Abstract level</div>
 ${f.deck||excerpt?`<p class="deck">${f.deck?e(f.deck):'Results excerpt · “'+e(excerpt)+'”'}</p>`:''}
 ${id===stroke?'<p><strong>Selection matters.</strong> Seven of eight trials used tissue mismatch imaging. Symptomatic intracranial hemorrhage occurred in 3% versus 1.2% of participants. Subgroup analyses were underpowered.</p>':''}
 ${plot(a,f.figure)}${plot(a,f.safety)}
 <h2 id="abstract">Indexed abstract</h2>${text||'<p>Full abstract unavailable here. Consult the original publication.</p>'}
 ${a.abstract_truncated?'Excerpt only · '+links(a):''}
 ${brief.limitations_quotes?.length?'<h3>Limitations excerpt</h3>'+e(brief.limitations_quotes.join(' ')):''}
 <details id="club"><summary>Journal club notes</summary><small>Stored in this browser only. Exclude patient information.</small>
 ${['Population and setting','Intervention and comparison','Outcomes, uncertainty and harms','Limitations and applicability'].map((t,i)=>`<label>${t}<textarea rows="3">${e(notes[i])}</textarea></label>`).join('')}
 <button id="export">Export notes</button></details>`}</section>
 <aside>${!blocked(a)?'<div class="jump"><a href="#overview">01 Overview</a><a href="#abstract">02 Abstract</a><a href="#club">03 Journal club</a></div>':''}<button id="ris">Export citation (RIS)</button><h2>Related research</h2>${related.map(b=>`<a href="${pmid(b)}">${e(b.title)}</a>`).join('')||nav('find')}</aside></div></article>`;

 const download=(name,txt)=>{
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/plain'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
 };
 $('#ris').onclick=()=>download(id+'.ris',['TY  - JOUR','TI  - '+a.title,'JO  - '+a.journal,'PY  - '+String(a.date).slice(0,4),...String(a.authors||'').split(', ').map(n=>'AU  - '+n),'DO  - '+(a.doi||''),'UR  - '+pub(a),'ER  - '].join('\r\n'));
 if($('#club')){
  $('#club').oninput=()=>put(key,all('textarea').map(n=>n.value));
  $('#export').onclick=()=>download(id+'.txt',[a.title,pub(a),...all('textarea').map(n=>n.parentElement.firstChild.textContent+'\n'+n.value)].join('\n\n'));
 }
}

function search(){
 const fields={topic:'Clinical topic',type:'Study design',journal:'Journal',issue:'Edition'};
 const getVal=(a,k)=>k==='type'?category(a):a[k];
 const subset=library.filter(a=>page==='saved'?state(a).saved:page==='files'?stored(a):page==='week'?live.reports.slice(0,7).some(r=>r.date===a.issue):true);
 const filters=Object.entries(fields).map(([k,title])=>`<label>${title}<select name="${k}"><option value="">All</option>${[...new Set(subset.map(a=>getVal(a,k)).filter(Boolean))].sort().map(x=>`<option ${x===params.get(k)?'selected':''}>${e(x)}</option>`).join('')}</select></label>`).join('');
 $('#screen').innerHTML=`<h1>${page==='files'?'Full-text library':page==='find'?'Research index':names[page]}</h1><div class="links">${nav('calendar')}${nav('watch')}${nav('saved')}${nav('week')}</div>
 ${page==='files'?'<p>Archived PDFs available for redistribution. Additional publisher links appear on study pages.</p>':''}
 <form id="filter"><input name="q" aria-label="Search research" type="search" placeholder="Title, medication, author, PMID or DOI" value="${e(params.get('q'))}"><div class="filters">${filters}<label>Order<select name="sort"><option>Issue date</option><option>Publication date</option><option>Oldest first</option></select></label></div></form>
 <div id="terms"></div><div id="results"></div>`;
 const form=$('#filter'),q=form.elements.q;
 if(params.has('sort'))form.elements.sort.value=params.get('sort');
 if(location.hash.startsWith('#date-'))form.elements.issue.value=location.hash.slice(6);
 function refresh(){
 const t=q.value.trim().toLowerCase(),idx=follows.indexOf(t);
 const selected=Object.fromEntries(new FormData(form));
 const u=new URL(location.href);u.hash='';
 for(const [k,v] of Object.entries(selected))v?u.searchParams.set(k,v):u.searchParams.delete(k);
 history.replaceState(null,'',u);
 const found=subset.filter(a=>(t?match(a,t):page!=='watch'||!follows.length||follows.some(v=>match(a,v)))&&Object.keys(fields).every(k=>!selected[k]||getVal(a,k)===selected[k]));
 if(selected.sort==='Publication date')found.sort((a,b)=>(b.date||'').localeCompare(a.date||''));
 if(selected.sort==='Oldest first')found.sort((a,b)=>(a.date||'').localeCompare(b.date||''));
 $('#terms').innerHTML=(t?`<button id="toggle">${idx<0?'Follow':'Unfollow'} “${e(t)}”</button>`:'')+(page==='watch'?follows.map(v=>` <a href="?view=atlas&q=${enc(v)}">${e(v)}</a> `).join('')||'Enter a search to follow it on this device.':'');
 if(t)$('#toggle').onclick=()=>{if(idx<0)follows.push(t);else follows.splice(idx,1);put('field-follows',follows);refresh()};
 let count=0;$('#results').innerHTML=`<h2 aria-live="polite">${found.length} ${found.length===1?'study':'studies'}</h2><div id="list"></div><button id="more">Show more</button>`;
 const more=$('#more');more.onclick=()=>{$('#list').insertAdjacentHTML('beforeend',found.slice(count,count+20).map((a,i)=>row(a,count+i)).join(''));count+=20;more.hidden=count>=found.length};more.click();
 }
 form.onsubmit=ev=>ev.preventDefault();form.oninput=refresh;refresh();
}
function directory(){
 if(page==='calendar'){
 const months=[...new Set(issues.map(r=>r.date.slice(0,7)))];
 const years=[...new Set(months.map(m=>m.slice(0,4)))];
 const palette=['#303b34','#51342e','#303e4b','#625744','#393b39','#45483a'];
 return `<section class="room-intro"><div class="eyebrow">The permanent collection</div><h1>The Reading Room</h1><p>A record of discovery. A resource for practice.</p><p>Explore past editions of emergency medicine, critical care, toxicology and pharmacotherapy literature.</p></section><p class="room-note">Issues through ${date(historyData?.end)} are retrospective selections. Counts below refer to treatment studies.</p>${years.map(y=>`<section class="room-year"><h2>${y}</h2><div class="room-grid">${months.filter(m=>m.startsWith(y)).map((m,i)=>`<a class="room-volume" href="#volume-${m}" data-volume="${m}"><span class="room-cover" style="--cover:${palette[i%palette.length]}"><span class="room-imprint">Push Dose<br>Evidence</span><svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-linecap="round"><path d="M16 10H32C54 10 54 36 32 36H27" stroke-width="3.5"/><path d="M23 10V18 M14 18H32 M19 18V45H27V18 M23 45V59 M12 10H23" stroke-width="1.5"/><path d="M19 26H23 M19 33H23 M19 40H23" stroke-width=".8"/></g></svg><span class="room-month">${date(m+'-01',{month:'long'})}</span><span class="room-imprint">${y}</span><span class="room-number">Monthly collection · ${m.slice(5)}</span></span><span>${date(m+'-01',{month:'long',year:'numeric'})}</span><small>Explore collection ↗</small></a>`).join('')}</div></section>`).join('')}<div class="room-editions">${months.map((m,i)=>`<section id="volume-${m}" class="room-edition" ${i?'hidden':''}><h2>${date(m+'-01',{month:'long',year:'numeric'})}</h2>${issues.filter(r=>r.date.startsWith(m)).map(r=>`<a href="${issueURL(r.date)}"><span>${long(r.date)}</span><small>${r.articles.length} treatment studies ↗</small></a>`).join('')}</section>`).join('')}</div>`;

 }
 if(page==='trials')return `<h1>Clinical trials</h1><p>Registrations from ClinicalTrials.gov · ${date(watch?.as_of)} · ${watch?.successful_queries||0} of ${watch?.attempted_queries||0} queries successful. Registry entries do not establish efficacy.</p>
 ${watch?.studies?.map(t=>`<article class="second"><div class="eyebrow">${e(t.status.replaceAll('_',' '))}　/　${e(t.nct_id)}</div><h3><a href="https://clinicaltrials.gov/study/${enc(t.nct_id)}">${e(t.title)} ↗</a></h3><p>${e(t.interventions?.map(i=>i.name).join(' · '))}</p><small>Enrollment ${e(t.enrollment||'unspecified')} ${e(t.enrollment_type?.toLowerCase())} · Primary completion ${e(t.primary_completion_date)} ${e(t.primary_completion_date_type?.toLowerCase())}</small></article>`).join('')||'No records available.'}`;
 if(page==='notices')return '<h1>Safety & updates</h1><p>Source monitoring · '+e(health?.attempt)+'</p>'+Object.entries(sources).map(([name,s])=>`<h2>${e(name)}</h2>${e(s.error)}${(s.items||[]).map(t=>`<article class="second"><small>${e(t.date)} ${e(t.code)}</small><h3><a href="${cleanLink(t.url)}">${e(t.title)} ↗</a></h3></article>`).join('')}${s.flags?Object.keys(s.flags).map(k=>byID.has(k)?row(byID.get(k)):'').join('')||'No flagged records in this snapshot.':''}`).join('');
 const r=issue;
 return `<h1>About &amp; methods</h1><section id="about" class="reading"><h2>About the publication</h2><p>Push Dose Evidence is an independent medical literature surveillance publication dedicated to making emerging acute care research more accessible to healthcare professionals.</p><h3>Our mission</h3><p>To help emergency medicine pharmacists, physicians, critical care clinicians, residents, educators and researchers stay informed through daily literature updates, scientific figures, source-linked evidence summaries and a searchable archive.</p><h3>Editorial transparency</h3><p>Automated searches monitor indexed medical literature, selected publisher feeds, clinical trial registrations and regulatory notices. Coverage is selective, not exhaustive. Automation and artificial intelligence assist with discovery, organization and presentation. Automated content has not undergone independent human peer review and is not a substitute for critical appraisal or clinical judgment.</p></section><section class="reading"><p class="deck">Push Dose Evidence tracks emergency medicine and acute care pharmacotherapy. Automated screening prioritizes medication studies for daily reading.</p>
 <p>Selection is based on titles and abstracts. Summaries are automated, without independent peer review. Check the linked publication for eligibility criteria, outcomes and corrections before applying a finding. PDF availability does not indicate full-text appraisal.</p>
 <h2>${long(r.date)} · ${e(coverage(r))}</h2><p class="reading">${e(r.note)}</p><p>${r.searches_attempted?`${r.searches_succeeded} of ${r.searches_attempted} searches completed. `:''}${r.records_unique??'Unknown'} unique records.</p>
 <details><summary>Source counts and limitations</summary>${Object.entries(r.source_counts||{}).map(([k,v])=>`<p>${e(k)} · ${e(v)}</p>`).join('')}<p>${e(historyData?.search_note)}</p></details>
 <h2>Other sources</h2><p>Trial registrations, journal contents and FDA recall records are monitored separately. Follow source links for current status. Notice checks are limited to monitored records.</p>${nav('notices')} · ${nav('trials')} · <a href="https://github.com/tszwajnos-create/push-dose-evidence.com/blob/main/update.py">Search code ↗</a></section>`;
}


const brand=`<a class="word" href="${root}"><img width="39" height="39" src="${url('journal/mark.svg')}" alt="">Push Dose Evidence</a>`;
const old=all('link[rel=stylesheet]').filter(l=>l!==css);
document.querySelector('link[rel=icon]').href=url('journal/mark.svg');
document.body.className=page;
document.body.innerHTML=`<a href="#screen" class="skip">Skip to content</a><header>${brand}
 <nav id="nav">${['inbox','calendar','trials','files','methods','find','week','watch','notices','saved'].map(nav).join('')}</nav>
 <div class="utility"><a aria-label="Search" href="${url(paths.find)}">${icon('find')}</a><a aria-label="Saved" href="${url(paths.saved)}">${icon('saved')}</a>
 <button type="button" id="theme-button" aria-label="Dark mode" aria-pressed="false" title="Switch to dark mode"><svg class="moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 14A9 9 0 0 1 10 3.2 9.2 9.2 0 1 0 20.8 14Z"/></svg><svg class="sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"/></svg></button>
 <button id="menu" aria-label="All sections" aria-expanded="false" aria-controls="nav"><svg width="22" height="18" viewBox="0 0 22 18" aria-hidden="true"><path d="M0 4h22M0 13h22" stroke="currentColor" stroke-width="2"/></svg></button></div></header>
 <main id="screen" tabindex="-1"></main><footer><div>${brand}<p>Emergency medicine and pharmacotherapy<br>Independent literature surveillance</p></div><div>${nav('find')}${nav('saved')}${nav('watch')}</div><div>${nav('methods')}${nav('notices')}${nav('calendar')}</div></footer>`;
const main=$('#screen');
if(path.startsWith('issues/')&&path.split('/')[1]!==issue.date)main.innerHTML='<h1>Edition unavailable</h1>'+nav('calendar');
else if(page==='study')paper(byID.get(id));
else if(['saved','files','find','watch','week'].includes(page))search();
else main.innerHTML=page==='inbox'?home():directory();
main.insertAdjacentHTML('beforebegin',`<div id="notice" role="status">${failed?'Latest search failed. Showing previously available records. ':latest.date<today?'Latest available edition · '+long(latest.date)+' ':''}${!historyData||!health||!files||!watch?'Some data unavailable. Check original sources.':''}</div>`);
document.title=page==='inbox'&&!path&&!params.has('issue')?'Push Dose Evidence | Emergency Medicine Pharmacotherapy':main.querySelector('h1').textContent+' | Push Dose Evidence';
if(page==='methods'&&location.hash==='#about')document.getElementById('about')?.scrollIntoView();
old.forEach(l=>l.remove());css.media='all';
if(page==='study'&&$('.jump')&&matchMedia('(max-width:800px)').matches)$('#overview').prepend($('.jump'));
const clubLink=$('a[href="#club"]');
if(clubLink)clubLink.onclick=()=>{$('#club').open=true};
applyTheme();
$('#theme-button').onclick=()=>{
 themeChoice=document.documentElement.dataset.theme==='dark'?'light':'dark';
 try{localStorage.setItem(themeKey,themeChoice)}catch{}
 applyTheme();
};
$('#menu').onclick=()=>$('#menu').setAttribute('aria-expanded',$('#nav').classList.toggle('open'));
document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&$('#nav').classList.contains('open')){$('#menu').click();$('#menu').focus()}});
if(page==='calendar'){
 const showVolume=(m,scroll)=>{const target=document.getElementById('volume-'+m);if(!target)return;all('.room-edition').forEach(el=>el.hidden=el!==target);all('[data-volume]').forEach(el=>{if(el.dataset.volume===m)el.setAttribute('aria-current','true');else el.removeAttribute('aria-current')});if(scroll)target.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})};
 showVolume(location.hash.startsWith('#volume-')?location.hash.slice(8):$('[data-volume]')?.dataset.volume,false);
 main.addEventListener('click',ev=>{const a=ev.target.closest('[data-volume]');if(a){ev.preventDefault();history.replaceState(null,'',a.hash);showVolume(a.dataset.volume,true)}});
}
const mobile=typeof matchMedia==='function'?matchMedia('(max-width:800px)'):null;
const filters=$('#filter .filters');
if(mobile&&filters?.before){const d=document.createElement('details');d.className='mobile-filters';d.open=!mobile.matches;d.innerHTML='<summary>Research filters</summary>';filters.before(d);d.append(filters);mobile.addEventListener?.('change',ev=>{d.open=!ev.matches});}
document.addEventListener('click',ev=>{if(!ev.target.closest('header')&&$('#nav').classList.contains('open'))$('#menu').click()});
main.addEventListener('click',ev=>{
 if(ev.target.dataset.set){
  const type=ev.target.dataset.set;
  all('[data-set]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.set===type));
  $('#treatment').hidden=type==='more';$('#moreResearch').hidden=type==='treatment';return;
 }
 const b=ev.target.closest('[data-save],[data-read]');if(!b)return;
 const k=b.dataset.save||b.dataset.read,field=b.dataset.save?'saved':'read';
 saved[k]={...saved[k],[field]:!saved[k]?.[field]};put('pde-reading-v1',saved);
 if(page==='saved'&&field==='saved'){$('#filter').oninput();return}
 if(field==='saved'){b.setAttribute('aria-pressed',saved[k].saved);b.innerHTML=icon('saved')+(saved[k].saved?'Saved':'Save')}
 else b.textContent=saved[k].read?'✓ Read':'Mark read';
});
})().catch(err=>{console.error(err);document.body.insertAdjacentHTML('afterbegin','<p role="alert">The edition could not be loaded. Check your connection and reload. Search status is unavailable.</p>')});

