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
    const labels = /(?:^|\s)((?:BACKGROUND|OBJECTIVE[S]?|METHODS|RESULTS|CONCLUSION[S]?|DESIGN|SETTING|PARTICIPANTS|INTERVENTION[S]?|MAIN OUTCOME[S] AND MEASURES|IMPORTANCE|LIMITATIONS|SAFETY|DISCUSSION)):\s*/g;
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
  function renderStudy(article, catalogOnly, issue) {
    document.title = plainText(article.title) + " | Push Dose Evidence";
    const source = sourceLink(article);
    const full = typeof article.full_text_url === "string" && /^https:\/\//.test(article.full_text_url) ? article.full_text_url : "";
    const pdf = typeof article.pdf_url === "string" && /^https:\/\//.test(article.pdf_url) ? article.pdf_url : "";
    const summary = article.journal_club?.review_status ? journalClub(article) : '<p>Independent clinical appraisal is not available. The source abstract and reported outcomes are provided above; confirm population, intervention, comparator, limitations, safety and applicability in the original article.</p>';
    let score = "";
    if (typeof article.score === "number") score = '<details class="method-details"><summary>Screening relevance score: '+htmlEscape(article.score)+' / 100</summary><p>Automated prioritization, not a quality grade or verified clinical recommendation.</p></details>';
    content.innerHTML = '<div class="article-meta"><span>'+htmlEscape(article.topic || "Emergency medicine")+'</span><span class="meta-dot"></span><span>'+htmlEscape(normalizedDesign(article))+'</span></div>' +
      '<h1>'+displayTitle(article)+'</h1><p class="source-citation">'+htmlEscape(article.journal || "Journal unavailable")+' · '+htmlEscape(formatDate(article.date))+(readingMinutes(article)?" · "+readingMinutes(article):"")+'</p>'+
      '<div class="article-actions">'+(source?'<a href="'+htmlEscape(source)+'" target="_blank" rel="noopener noreferrer">Original PubMed record ↗</a>':"")+
      (full?'<a href="'+htmlEscape(full)+'" target="_blank" rel="noopener noreferrer">Full text ↗</a>':"")+
      (pdf?'<a href="'+htmlEscape(pdf)+'" target="_blank" rel="noopener noreferrer">PDF ↗</a>':"")+
      (issue?'<a href="../issues/'+htmlEscape(issue)+'/">Dated issue</a>':"")+readerControls(article)+'</div>'+
      '<section class="reader-section"><h2>Study overview</h2><p class="source-note">'+(catalogOnly?"Partial indexed abstract from the study library.":article.abstract_truncated?"Indexed abstract excerpt (truncated).":"Indexed source abstract.")+' Automated source presentation; not independently pharmacist-reviewed.</p>'+paragraphAbstract(article)+'</section>'+
      '<section class="reader-section"><h2>Reported outcomes</h2>'+dailyVisual(article)+'</section>'+
      '<section class="reader-section"><h2>Journal club and clinical applicability</h2>'+summary+score+'</section>';
    status.hidden=true; content.hidden=false; window.PDEReader?.update();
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
    renderStudy(article,catalogOnly,issue);
  }).catch(()=>{status.textContent="Unable to load the study. Use the study library or PubMed.";});
})();
