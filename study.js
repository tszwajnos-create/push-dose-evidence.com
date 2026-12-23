"use strict";
if (!window.fieldbook) {
/* Dedicated, bookmarkable study view. Uses stored source records, never invented findings. */
(() => {
  const id = new URLSearchParams(location.search).get("pmid");
  const status = byId("reader-status");
  const content = byId("study-content");
  const reading = byId("reading-mode");
  reading.addEventListener("click", () => {
    const active = document.body.classList.toggle("reading-mode");
    reading.setAttribute("aria-pressed", String(active));
    reading.textContent = active ? "Exit reading mode" : "Reading mode";
  });
  const get = path => fetchJSON("../"+path).catch(()=>null);
  const paragraphAbstract = article => {
    if (!article.abstract) return '<p>Indexed abstract unavailable. Read the original publication.</p>';
    const excerpt = plainText(article.abstract);
    const labels = /(?:^|\s)((?:BACKGROUND|OBJECTIVE[S]?|METHODS|RESULTS|CONCLUSION[S]?|DESIGN, SETTING, AND PARTICIPANTS|CONCLUSIONS AND RELEVANCE|TRIAL REGISTRATION|DESIGN|SETTING|PARTICIPANTS|INTERVENTION[S]?|MAIN OUTCOME[S] AND MEASURES|IMPORTANCE|LIMITATIONS|SAFETY|DISCUSSION)):\s*/g;
    const matches = [...excerpt.matchAll(labels)];
    if (matches.length < 2) return '<p class="source-abstract">' + htmlEscape(excerpt) + '</p>';
    const fields = matches.map((m,i) => {
      const start=m.index+m[0].length; const end=i+1<matches.length?matches[i+1].index:excerpt.length;
      const label=m[1].slice(0,1)+m[1].slice(1).toLowerCase();
      return '<section class="abstract-field"><h3>'+htmlEscape(label)+'</h3><p class="source-abstract">'+htmlEscape(excerpt.slice(start,end).trim())+'</p></section>';
    });
    if (matches[0].index>0) fields.unshift('<p class="source-abstract">'+htmlEscape(excerpt.slice(0,matches[0].index).trim())+'</p>');
    return fields.join("");
  };
  const citationText = a => {
    const authors = typeof a.authors === "string" ? a.authors.trim().split(/,\s*/).filter(Boolean) : [];
    const names = authors.length > 6 ? authors.slice(0,3).join(", ") + ", et al." : authors.join(", ");
    const title=plainText(a.title).trim().replace(/\.$/, "")+".";
    const doi = String(a.doi || "");
    return [names ? names.replace(/\.$/, "")+"." : "", title, a.journal ? a.journal.replace(/\.$/, "")+"." : "", a.date ? a.date+"." : "", doi ? "doi:"+doi : "PMID: "+a.pmid].filter(Boolean).join(" ");
  };
  const risText = a => {
    const one = v => String(v||"").replace(/[\r\n]+/g," ").trim();
    const authors = String(a.authors||"").split(/,\s*/).filter(Boolean);
    return ["TY  - JOUR", ...authors.map(x=>"AU  - "+one(x)), "TI  - "+one(plainText(a.title)), "JO  - "+one(a.journal), "PY  - "+one(a.date).slice(0,4), "DA  - "+one(a.date), "DO  - "+one(a.doi), "AN  - "+one(a.pmid), "UR  - "+sourceLink(a), "ER  - ", ""].join("\r\n");
  };
  function activateCitationTools(a) {
    const note = byId("citation-status");
    byId("copy-citation").addEventListener("click",async()=>{
      const citation=citationText(a);
      try{await navigator.clipboard.writeText(citation);note.textContent="Citation copied. Check author order, journal abbreviation, and issue/page details in the source.";}
      catch{note.textContent=citation;}
    });
    byId("export-ris").addEventListener("click",()=>{
      const url=URL.createObjectURL(new Blob([risText(a)],{type:"application/x-research-info-systems"}));
      const link=document.createElement("a");link.href=url;link.download="pde-"+a.pmid+".ris";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      note.textContent="RIS citation exported from indexed metadata; verify missing fields in the original.";
    });
    byId("print-study").addEventListener("click",()=>window.print());
  }
  function readingDesk(article, feature) {
    const body=content.querySelector('.research-body');
    const overview=byId('overview'),outcomes=byId('outcomes'),appraisal=byId('appraisal');
    const abstract=overview.querySelector('.abstract-panel');
    const take=overview.querySelector('.take');
    const provenance=abstract.querySelector('.source-note');
    const related=body.querySelector('.related');
    const desk=document.createElement('section');
    desk.className='desk';
    desk.id='brief';
    desk.innerHTML='<div class="tag">Briefing</div>';
    if(take)desk.append(take);
    else{
      const extract=sourceBriefs[id]?.result_quotes?.[0];
      const p=document.createElement('p');
      p.textContent=extract?'From the abstract: '+extract:'A concise conclusion is unavailable. Check the indexed text and original publication.';
      desk.append(p);
    }
    desk.append(provenance);
    const context=appraisal.querySelector('.context');
    if(context)desk.append(context);
    body.prepend(desk);
    overview.querySelector('h2').textContent='Source abstract';
    body.insertBefore(outcomes,overview);
    const nav=content.querySelector('.article-contents');
    nav.innerHTML='<h2>Read</h2><a href="#brief">Briefing</a><a href="#outcomes">Results</a><a href="#overview">Abstract</a><a href="#appraisal">Appraisal</a><a href="#club">Journal club</a>';
    const notes=document.createElement('section');
    notes.className='reader-section';notes.id='club';
    notes.innerHTML=`<h2>Journal club</h2><p class="source-note">Prompts for discussion. Notes stay in this browser. Do not enter patient identifiers.</p>
     <form id="worksheet">${['Which patients in your ED resemble the study population?', 'Was the comparison appropriate for your usual practice?', 'What effect size, uncertainty and safety findings matter here?', 'What limits applicability, and would you change practice?'].map((q,i)=>`<label>${q}<textarea rows="3" maxlength="4000" name="answer${i}"></textarea></label>`).join('')}
      <button type="submit">Export notes</button> <span role="status"></span></form>`;
    appraisal.after(notes);
    if(related){related.id='related';nav.insertAdjacentHTML('beforeend','<a href="#related">Same topic</a>');related.querySelector('h2').textContent='More in '+(article.topic||'this topic');}
    const sheet=notes.querySelector('form'),fields=[...sheet.querySelectorAll('textarea')];
    const key='pde-notes-v1:'+id,signal=sheet.querySelector('span');
    try{
      const prior=JSON.parse(localStorage.getItem(key)||'[]');
      fields.forEach((f,i)=>f.value=prior[i]||'');
    }catch{signal.textContent='Local notes unavailable.'}
    sheet.oninput=()=>{
      try{
        const data=fields.map(f=>f.value);
        if(data.some(Boolean))localStorage.setItem(key,JSON.stringify(data));else localStorage.removeItem(key);
        signal.textContent=data.some(Boolean)?'Saved on this device.':'Notes cleared.';
      }catch{signal.textContent='Unable to save locally. Export before leaving.'}
    };
    sheet.onsubmit=e=>{
      e.preventDefault();
      const data=[citationText(article),sourceLink(article),'Personal discussion notes',...fields.map(f=>f.parentNode.firstChild.textContent+'\n'+f.value)].join('\n\n');
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([data],{type:'text/plain'}));
      a.download='journal-club-'+id+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    // Table cells share the structured source rows used by the plotted figures.
    for(const [i,fig] of [...outcomes.querySelectorAll('figure.feature-graphic')].entries()){
      const data=i===0?feature?.figure:feature?.safety;
      if(!data?.rows||fig.querySelector('h4')?.textContent!==data.title)continue;
      const hasCI=data.rows.every(r=>Number.isFinite(r.low)&&Number.isFinite(r.high));
      const table=document.createElement('table');
      table.className='values';table.hidden=true;
      table.innerHTML=`<caption>${htmlEscape(data.measure||data.title)}</caption><thead><tr><th>Group</th><th>${htmlEscape(data.unit||'Value')}</th>${hasCI?'<th>'+htmlEscape(data.interval||'95% CI')+'</th>':''}</tr></thead>
       <tbody>${data.rows.map(r=>`<tr><th scope="row">${htmlEscape(r.label)}</th><td>${htmlEscape(r.value)}</td>${hasCI?'<td>'+htmlEscape(r.low)+' to '+htmlEscape(r.high)+'</td>':''}</tr>`).join('')}</tbody>`;
      const switcher=document.createElement('button');
      switcher.className='table-switch';switcher.textContent='View table';
      const marks=[...fig.querySelectorAll('.plot,.ticks,.plot-label,.feature-bars,.feature-axis')];
      if(!marks.length)continue;
      switcher.onclick=()=>{
        table.hidden=!table.hidden;
        marks.forEach(el=>el.hidden=!table.hidden);
        switcher.textContent=table.hidden?'View table':'View plot';
      };
      fig.querySelector('figcaption').before(table);
      fig.querySelector('.graphic-top').append(switcher);
    }
    if(location.hash){
      const target=document.getElementById(location.hash.slice(1));
      if(target)requestAnimationFrame(()=>target.scrollIntoView());
    }
  }

  function renderStudy(article, catalogOnly, issue, records) {
    document.title = plainText(article.title) + " | Push Dose Evidence";
    const source = sourceLink(article);
    document.querySelector(".reader-toolbar a").textContent="Study library";
    const summary = article.journal_club?.review_status ? journalClub(article) : '<p>Independent clinical appraisal is not available. Confirm population, intervention, comparator, limitations and safety in the original publication.</p>';
    let score = "";
    if (typeof article.score === "number") score = '<details class="method-details"><summary>Screening relevance score: '+htmlEscape(article.score)+' / 100</summary><p>Automated prioritization, not a quality grade or verified clinical recommendation.</p></details>';
    const links=(source?'<a href="'+htmlEscape(source)+'" target="_blank" rel="noopener noreferrer">Original PubMed record ↗</a>':"")+
      articlePDFLinks(article,"../")+
      (issue?'<a href="../issues/'+htmlEscape(issue)+'/">Dated issue</a>':"");
    const evidenceNote=(catalogOnly?"Partial indexed abstract from the study library.":article.abstract_truncated?"Indexed abstract excerpt (truncated).":"Indexed source abstract.")+' Automated source presentation; not independently pharmacist-reviewed.';
    const feature=featureFigures[id];
    const related=records.filter(a=>a.topic===article.topic && String(a.pmid)!==id && /^\d+$/.test(a.pmid)).slice(0,3);
    const take=feature?.deck||plainText(article.abstract).match(/\bCONCLUSIONS?(?: AND RELEVANCE)?:\s*([^]+?)(?: (?:TRIAL REGISTRATION|PROSPERO REGISTRATION NUMBER|FUNDING):|$)/)?.[1];
    const lead=take && take.length<500?'<section class="take"><h2>'+(feature?.deck?'Study summary':'Authors’ conclusion')+'</h2><p>'+htmlEscape(take)+'</p></section>':'';
    const implications=feature?.implication?'<p class="context"><strong>ED perspective</strong> '+htmlEscape(feature.implication)+'</p>':'';
    const indexed=article.indexed_date||article.entry_date||article.indexing_date;
    const meta=document.createElement("meta");
    meta.name="description";
    meta.content=plainText(take||article.title).slice(0,180);
    document.head.append(meta);
    document.querySelector('.reader-toolbar a').insertAdjacentHTML('beforebegin','<a href="../">Latest issue</a><span aria-hidden="true">/</span>');
    content.innerHTML = '<header class="research-header"><div class="article-meta"><span>'+htmlEscape(article.topic || "Emergency medicine")+'</span><span class="meta-dot"></span><span>'+htmlEscape(normalizedDesign(article))+'</span></div>' +
      '<h1>'+displayTitle(article)+'</h1>'+(article.authors?(article.authors.length>110 && article.authors.split(',').length>3?'<details class="authors"><summary>'+htmlEscape(article.authors.split(',').slice(0,3).join(', '))+' et al. · All authors</summary><p class="source-authors">'+htmlEscape(article.authors)+'</p></details>':'<p class="source-authors">'+htmlEscape(article.authors)+'</p>'):'')+'<p class="source-citation">'+htmlEscape(article.journal?.replace(/^JAMA pediatrics$/i,'JAMA Pediatrics') || "Journal unavailable")+' · '+htmlEscape(formatDate(article.date))+(readingMinutes(article)?" · "+readingMinutes(article):"")+'</p>'+
       '<div class="article-actions">'+links+readerControls(article)+'</div><div class="citation-tools"><button id="copy-citation" type="button">Copy AMA-style citation</button><button id="export-ris" type="button">Export RIS</button><button id="print-study" type="button">Print article</button></div><p class="citation-status" id="citation-status" role="status"></p></header>'+
      '<div class="research-layout"><nav class="article-contents" aria-label="In this article"><h2>Article contents</h2><a href="#overview">Study overview</a><a href="#outcomes">Reported outcomes</a><a href="#appraisal">Clinical appraisal</a></nav>'+
      '<div class="research-body"><section class="reader-section" id="overview"><h2>Study overview</h2>'+lead+'<div class="abstract-panel"><p class="source-note">'+htmlEscape(evidenceNote)+'</p>'+paragraphAbstract(article)+'</div></section>'+
      '<section class="reader-section" id="outcomes"><h2>Reported outcomes</h2>'+dailyVisual(article)+(feature?.safety?featureGraphic(article,2,feature.safety):'')+'</section>'+
      '<section class="reader-section" id="appraisal"><h2>Clinical appraisal</h2>'+implications+summary+'</section></div>'+
      '<aside class="publication-sidebar"><section><h2>Publication details</h2>'+score+'<dl>'+(indexed?'<dt>Indexed</dt><dd>'+htmlEscape(indexed)+'</dd>':'')+'<dt>Journal</dt><dd>'+htmlEscape(article.journal || "Not supplied")+'</dd><dt>Journal date</dt><dd>'+htmlEscape(formatDate(article.date))+'</dd><dt>Study design</dt><dd>'+htmlEscape(normalizedDesign(article))+'</dd>'+(article.pmid?'<dt>PMID</dt><dd>'+htmlEscape(article.pmid)+'</dd>':"")+(article.doi?'<dt>DOI</dt><dd><a href="https://doi.org/'+htmlEscape(encodeURIComponent(article.doi).replace('%2F','/'))+'" target="_blank" rel="noopener noreferrer">'+htmlEscape(article.doi)+'</a></dd>':'')+'</dl></section><section><h2>Read the source</h2><div class="source-links">'+links+'</div></section><section><h2>Evidence note</h2><p>Study summaries support literature discovery. Verify outcomes, methods and safety in the source before clinical application.</p></section></aside></div>';
    if(related.length)content.querySelector('.research-body').insertAdjacentHTML('beforeend',
      '<section class="reader-section related"><h2>Related research</h2>'+related.map(a=>'<a href="?pmid='+a.pmid+'">'+displayTitle(a)+'</a>').join('')+'</section>');
    readingDesk(article,feature);
    status.hidden=true; content.hidden=false; activateCitationTools(article); window.PDEReader?.update();
  }
  if (!/^\d+$/.test(id || "")) { status.textContent="Select a study from the study library."; return; }
  Promise.all([get("reports.json"),get("catalog.json"),loadPresentation("../")]).then(async ([reports,catalog])=>{
    let article, issue;
    for (const report of reports?.reports || []) {
      article = [...(report.articles||[]),...(report.secondary_articles||[])].find(a=>String(a.pmid)===id);
      if (article) {issue=report.date;break;}
    }
    let catalogOnly = false;
    if (!article) {
      const history = await get("data/historical.json");
      for (const report of history?.days || []) {
        article = [...(report.articles||[]),...(report.secondary_articles||[])].find(a=>String(a.pmid)===id);
        if (article) {issue=report.date;break;}
      }
    }
    if (!article) {article = catalog?.studies?.find(a=>String(a.pmid)===id) || window.PDEReader?.savedStudies().find(a=>String(a.pmid)===id);catalogOnly=true;}
    if (!article) { status.innerHTML='Study not found in the current archive. <a href="https://pubmed.ncbi.nlm.nih.gov/'+id+'/">Open PubMed record ↗</a>'; return; }
    renderStudy(article,catalogOnly,issue,catalog?.studies||[]);
  }).catch(()=>{status.textContent="Unable to load the study. Use the study library or PubMed.";});
})();

}
