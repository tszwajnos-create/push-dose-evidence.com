window.fieldbook=true;
(async function journalReader(){
'use strict';
const root=new URL('./',document.currentScript.src), path=location.pathname.slice(root.pathname.length), url=s=>new URL(s,root).href;
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s));
const e=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const enc=encodeURIComponent, params=new URLSearchParams(location.search);
if(!$('link[rel=icon]')){
 const icon=document.createElement('link');icon.rel='icon';icon.href=url('journal/mark.svg');document.head.append(icon)
}
const css=document.createElement('link');css.rel='stylesheet';css.href=url('journal/print.css?v=1');css.media='print';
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
const names={inbox:'Latest',calendar:'Past issues',week:'This week',find:'Research',watch:'Following',saved:'Saved',trials:'Clinical trials',files:'Full text',methods:'Methods',notices:'Safety & updates'};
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
const row=a=>`<article class="row"><div>${label(a)}${warning(a)}<h3><a href="${pmid(a)}">${e(a.title)}</a></h3>${source(a)}</div><div>${actions(a)}${links(a)}</div></article>`;
const art=a=>a.pmid==stroke&&!blocked(a)?`<figure class="art"><a href="${pmid(a)}"><img width="1536" height="1024" fetchpriority="high" src="${url('journal/cerebral.webp')}" alt="Illustrated profile of the brain and cerebral vessels"></a><figcaption>Editorial illustration · AI-generated, schematic</figcaption></figure>`:'';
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
function home(){
 const r=issue, [a,...rest]=r.articles.filter(a=>!a.earlier&&!blocked(a)), f=a&&feature(a), image=a&&art(a);
 const other=[...r.articles.filter(a=>a.earlier||blocked(a)),...(r.secondary_articles||[])];
 const h=coverage(r);
 const older=issues[issues.indexOf(r)+1], newer=issues[issues.indexOf(r)-1];
 return `<div class="dateline"><span>${date(r.date,{weekday:'long'})}, ${long(r.date)}</span><a href="${url('editorial/?issue='+r.date)}">${e(h)} ↗</a></div>
 ${a?`<section class="lead ${image?'':'type'}">${image||''}<div>${label(a)}${warning(a)}
 <h1><a href="${pmid(a)}">${e(f.headline||a.title)}</a></h1>
 ${f.deck?`<p>${e(f.deck)}</p>`:''}${source(a)}
 <div class="tools"><a href="${pmid(a)}">Read study　→</a>${actions(a)}</div>${links(a)}</div>
 ${image?'':plot(a,f.figure)||`<aside><h2>In this issue</h2>${[...rest,...other].slice(0,3).map(s=>`<a href="${pmid(s)}">${e(s.title)}</a>`).join('')||nav('calendar')}</aside>`}</section>`:
 `<h1>${h==='Search completed'&&!other.length?'No eligible studies identified':h==='Partial search'?'Search incomplete':other.length?'Other studies in this edition':'No featured studies available'}</h1><p class="reading">${e(r.note)}</p>`}
 <div class="columns issue"><section><h2>${rest.length?'More in this issue':'Additional research'}</h2>
 ${rest.map(s=>`<article class="second">${label(s)}${warning(s)}<h3><a href="${pmid(s)}">${e(feature(s).headline||s.title)}</a></h3><p>${e(feature(s).deck)}</p>${source(s)}${links(s)}</article>`).join('')}
 ${rest.length&&other.length?'<h2>Additional research</h2>':''}${other.map(row).join('')||(!rest.length?nav('calendar'):'')}</section>
 <aside>${a&&image&&f.figure?`<h2>Study results</h2>${plot(a,f.figure)}`:''}<div class="editions"><h2>Browse editions</h2>
 ${[newer,older].filter(Boolean).map(t=>`<a href="${issueURL(t.date)}">${long(t.date)}　→</a>`).join('')}${nav('calendar')}${nav('week')}</div></aside></div>`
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
 ${links(a)}<div class="columns"><section>${blocked(a)?'<p>Retracted. Review the notice before citing.</p>':`
 <div class="eyebrow">Automated selection · Abstract level</div>
 ${f.deck||excerpt?`<p class="deck">${f.deck?e(f.deck):'Results excerpt · “'+e(excerpt)+'”'}</p>`:''}
 ${id===stroke?'<p><strong>Selection matters.</strong> Seven of eight trials used tissue mismatch imaging. Symptomatic intracranial hemorrhage occurred in 3% versus 1.2% of participants. Subgroup analyses were underpowered.</p>':''}
 ${plot(a,f.figure)}${plot(a,f.safety)}
 <h2>Indexed abstract</h2>${text||'<p>Full abstract unavailable here. Consult the original publication.</p>'}
 ${a.abstract_truncated?'Excerpt only · '+links(a):''}
 ${brief.limitations_quotes?.length?'<h3>Limitations excerpt</h3>'+e(brief.limitations_quotes.join(' ')):''}
 <details id="club"><summary>Journal club notes</summary><small>Stored in this browser only. Exclude patient information.</small>
 ${['Population and setting','Intervention and comparison','Outcomes, uncertainty and harms','Limitations and applicability'].map((t,i)=>`<label>${t}<textarea rows="3">${e(notes[i])}</textarea></label>`).join('')}
 <button id="export">Export notes</button></details>`}</section>
 <aside>${art(a)}<button id="ris">Export citation (RIS)</button><h2>Related research</h2>${related.map(b=>`<a href="${pmid(b)}">${e(b.title)}</a>`).join('')||nav('find')}</aside></div></article>`;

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
 const more=$('#more');more.onclick=()=>{$('#list').insertAdjacentHTML('beforeend',found.slice(count,count+20).map(row).join(''));count+=20;more.hidden=count>=found.length};more.click();
 }
 form.onsubmit=ev=>ev.preventDefault();form.oninput=refresh;refresh();
}
function directory(){
 if(page==='calendar'){
 const months=[...new Set(issues.map(r=>r.date.slice(0,7)))];
 return `<h1>Past issues</h1><p>Browse by edition date. Figures count treatment studies. Issues through ${date(historyData?.end)} are retrospective selections.</p>
 ${months.map(m=>`<h2>${date(m+'-01',{month:'long',year:'numeric'})}</h2><div class="month">${issues.filter(r=>r.date.startsWith(m)).reverse().map(r=>`<a href="${issueURL(r.date)}">${short(r.date)} <small>${r.articles.length}</small></a>`).join('')}</div>`).join('')}`
 }
 if(page==='trials')return `<h1>Clinical trials</h1><p>Registrations from ClinicalTrials.gov · ${date(watch?.as_of)} · ${watch?.successful_queries||0} of ${watch?.attempted_queries||0} queries successful. Registry entries do not establish efficacy.</p>
 ${watch?.studies?.map(t=>`<article class="second"><div class="eyebrow">${e(t.status.replaceAll('_',' '))}　/　${e(t.nct_id)}</div><h3><a href="https://clinicaltrials.gov/study/${enc(t.nct_id)}">${e(t.title)} ↗</a></h3><p>${e(t.interventions?.map(i=>i.name).join(' · '))}</p><small>Enrollment ${e(t.enrollment||'unspecified')} ${e(t.enrollment_type?.toLowerCase())} · Primary completion ${e(t.primary_completion_date)} ${e(t.primary_completion_date_type?.toLowerCase())}</small></article>`).join('')||'No records available.'}`;
 if(page==='notices')return '<h1>Safety & updates</h1><p>Source monitoring · '+e(health?.attempt)+'</p>'+Object.entries(sources).map(([name,s])=>`<h2>${e(name)}</h2>${e(s.error)}${(s.items||[]).map(t=>`<article class="second"><small>${e(t.date)} ${e(t.code)}</small><h3><a href="${cleanLink(t.url)}">${e(t.title)} ↗</a></h3></article>`).join('')}${s.flags?Object.keys(s.flags).map(k=>byID.has(k)?row(byID.get(k)):'').join('')||'No flagged records in this snapshot.':''}`).join('');
 const r=issue;
 return `<h1>Methods</h1><section class="reading"><p class="deck">Push Dose Evidence tracks emergency medicine and acute care pharmacotherapy. Automated screening prioritizes medication studies for daily reading.</p>
 <p>Selection is based on titles and abstracts. Summaries are automated, without independent peer review. Check the linked publication for eligibility criteria, outcomes and corrections before applying a finding. PDF availability does not indicate full-text appraisal.</p>
 <h2>${long(r.date)} · ${e(coverage(r))}</h2><p class="reading">${e(r.note)}</p><p>${r.searches_attempted?`${r.searches_succeeded} of ${r.searches_attempted} searches completed. `:''}${r.records_unique??'Unknown'} unique records.</p>
 <details><summary>Source counts and limitations</summary>${Object.entries(r.source_counts||{}).map(([k,v])=>`<p>${e(k)} · ${e(v)}</p>`).join('')}<p>${e(historyData?.search_note)}</p></details>
 <h2>Other sources</h2><p>Trial registrations, journal contents and FDA recall records are monitored separately. Follow source links for current status. Notice checks are limited to monitored records.</p>${nav('notices')} · ${nav('trials')} · <a href="https://github.com/tszwajnos-create/push-dose-evidence.com/blob/main/update.py">Search code ↗</a></section>`;
}


const brand=`<a class="word" href="${root}">Push Dose <em>Evidence</em></a>`;
const old=all('link[rel=stylesheet]').filter(l=>l!==css);
document.querySelector('link[rel=icon]').href=url('journal/mark.svg');
document.body.className='';
document.body.innerHTML=`<a href="#screen" class="skip">Skip to content</a><header><div class="mast"><button id="menu" aria-expanded="false" aria-controls="nav"><svg width="22" height="18" viewBox="0 0 22 18" aria-hidden="true"><path d="M0 2h22M0 9h22M0 16h22" stroke="currentColor" stroke-width="2"/></svg><span>Sections</span></button>${brand}<div><a href="${url(paths.saved)}" aria-label="Saved">${icon('saved')}</a><a href="${url(paths.find)}" aria-label="Search">${icon('find')}<span>Search</span></a></div></div>
 <nav id="nav">${['inbox','find','calendar','trials','files','notices','methods','saved','watch','week'].map(nav).join('')}</nav></header>
 <main id="screen" tabindex="-1"></main><footer>${brand}<p>Independent literature surveillance for emergency medicine and pharmacotherapy</p>${nav('methods')} · ${nav('calendar')} · ${nav('find')}</footer>`;
const main=$('#screen');
if(path.startsWith('issues/')&&path.split('/')[1]!==issue.date)main.innerHTML='<h1>Edition unavailable</h1>'+nav('calendar');
else if(page==='study')paper(byID.get(id));
else if(['saved','files','find','watch','week'].includes(page))search();
else main.innerHTML=page==='inbox'?home():directory();
main.insertAdjacentHTML('beforebegin',`<div id="notice" role="status">${failed?'Latest search failed. Showing previously available records. ':latest.date<today?'Latest available edition · '+long(latest.date)+' ':''}${!historyData||!health||!files||!watch?'Some data unavailable. Check original sources.':''}</div>`);
document.title=main.querySelector('h1').textContent+' | Push Dose Evidence';
old.forEach(l=>l.remove());css.media='all';
$('#menu').onclick=()=>$('#menu').setAttribute('aria-expanded',$('#nav').classList.toggle('open'));
document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&$('#nav').classList.contains('open')){$('#menu').click();$('#menu').focus()}});
main.addEventListener('click',ev=>{
 const b=ev.target.closest('[data-save],[data-read]');if(!b)return;
 const k=b.dataset.save||b.dataset.read,field=b.dataset.save?'saved':'read';
 saved[k]={...saved[k],[field]:!saved[k]?.[field]};put('pde-reading-v1',saved);
 if(page==='saved'&&field==='saved'){$('#filter').oninput();return}
 if(field==='saved'){b.setAttribute('aria-pressed',saved[k].saved);b.innerHTML=icon('saved')+(saved[k].saved?'Saved':'Save')}
 else b.textContent=saved[k].read?'✓ Read':'Mark read';
});
})().catch(err=>{console.error(err);document.body.insertAdjacentHTML('afterbegin','<p role="alert">The edition could not be loaded. Check your connection and reload. Search status is unavailable.</p>')});

