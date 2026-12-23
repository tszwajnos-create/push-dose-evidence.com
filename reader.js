/* Per-device reading preferences. No account or remote tracking. */
(() => {
  const key = "pde-reading-v1";
  let prefs = {};
  let storageOK = true;
  try { prefs = JSON.parse(localStorage.getItem(key) || "{}"); if (!prefs || typeof prefs !== "object" || Array.isArray(prefs)) prefs = {}; }
  catch { prefs = {}; storageOK = false; }
  const escape = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const valid = value => /^\d+$/.test(String(value || ""));
  const entry = id => valid(id) ? prefs[String(id)] || {} : {};
  const isSaved = id => !!entry(id).saved;
  const isRead = id => !!entry(id).read;
  const savedStudies = () => Object.values(prefs).filter(x => x?.saved && x.study && valid(x.study.pmid)).map(x => x.study);
  const savedCount = () => Object.values(prefs).filter(x => x?.saved).length;
  const update = () => {
    document.querySelectorAll("[data-saved-count]").forEach(el => { el.textContent = savedCount() ? "(" + savedCount() + ")" : ""; });
    document.querySelectorAll("[data-reading-action]").forEach(btn => {
      const id = btn.closest("[data-reading-pmid]")?.dataset.readingPmid;
      const save = btn.dataset.readingAction === "save";
      const selected = save ? isSaved(id) : isRead(id);
      btn.setAttribute("aria-pressed", String(selected));
      btn.textContent = save ? (selected ? "Saved" : "Save") : (selected ? "Read" : "Mark read");
      btn.setAttribute("title", save ? (selected ? "Remove from reading list" : "Save to reading list") : (selected ? "Mark unread" : "Mark as read"));
      btn.closest("article")?.classList.toggle("has-been-read", isRead(id));
    });
  };
  const controls = study => {
    if (!valid(study?.pmid)) return "";
    const id = String(study.pmid);
    const data = {pmid:id,title:study.title || "",date:study.date || "",journal:study.journal || "",authors:study.authors || "",doi:study.doi || "",topic:study.topic || "",study_type:study.study_type || study.design || "",abstract:String(study.abstract || "").slice(0,450),source_url:"https://pubmed.ncbi.nlm.nih.gov/"+id+"/"};
    return '<span class="reading-actions" data-reading-pmid="' + id + '" data-reading-study="' + escape(JSON.stringify(data)) + '">' +
      '<button type="button" class="reading-button" data-reading-action="save" aria-pressed="' + isSaved(id) + '">' + (isSaved(id) ? "Saved" : "Save") + '</button>' +
      '<button type="button" class="reading-button" data-reading-action="read" aria-pressed="' + isRead(id) + '">' + (isRead(id) ? "Read" : "Mark read") + '</button></span>';
  };
  document.addEventListener("click", event => {
    const btn = event.target.closest("[data-reading-action]");
    if (btn) {
      const group = btn.closest("[data-reading-pmid]");
      const id = group?.dataset.readingPmid;
      if (!valid(id)) return;
      let study; try { study = JSON.parse(group.dataset.readingStudy); } catch { return; }
      const old = entry(id); const action = btn.dataset.readingAction;
      prefs[id] = {...old, study, [action === "save" ? "saved" : "read"]: !(action === "save" ? old.saved : old.read)};
      if (!prefs[id].saved && !prefs[id].read) delete prefs[id];
      try { localStorage.setItem(key, JSON.stringify(prefs)); } catch { storageOK = false; }
      update();
      document.dispatchEvent(new CustomEvent("pde-reading-change", {detail:{pmid:id,action,storageOK}}));
      if (!storageOK) { const note = document.getElementById("storage-note"); if(note) note.textContent = "Browser storage is unavailable; preferences last only for this page."; }
    }
    const theme = event.target.closest("#theme-button");
    if (theme) {
      document.body.classList.toggle("dark");
      try { localStorage.setItem("push-dose-theme", document.body.classList.contains("dark") ? "dark" : "light"); } catch {}
      theme.textContent = document.body.classList.contains("dark") ? "Light mode" : "Dark mode";
    }
  });
  const initArchive = () => {
    if (typeof window.location !== "undefined") {
      document.querySelectorAll(".main-nav a").forEach(link => {
        try {const nav=new URL(link.href);if(nav.pathname===window.location.pathname){link.classList.add("current");link.setAttribute("aria-current","page");}} catch {}
      });
    }
    document.querySelectorAll("article.archive-paper[id^='pmid-']").forEach(article => {
      const id = article.id.slice(5); if (!valid(id) || article.querySelector("[data-reading-pmid]")) return;
      const study = {pmid:id,title:article.querySelector("h2")?.textContent || "",journal:article.querySelector(".paper-citation")?.textContent || "",study_type:article.querySelector(".paper-byline")?.textContent || ""};
      const links = article.querySelector(".paper-links"); if (links) links.insertAdjacentHTML("afterbegin", (links.querySelector('a[href*="study/?pmid="]') ? '' : '<a href="../../study/?pmid='+id+'">Study summary</a>') + controls(study));
    });
    try { if(localStorage.getItem("push-dose-theme") === "dark") document.body.classList.add("dark"); } catch {}
    const theme = document.getElementById("theme-button"); if (theme) theme.textContent = document.body.classList.contains("dark") ? "Light mode" : "Dark mode";
    update();
  };
  window.addEventListener("storage", e => { if (e.key === key) { try { prefs = JSON.parse(e.newValue || "{}") || {}; } catch { prefs = {}; } update(); document.dispatchEvent(new CustomEvent("pde-reading-change", {detail:{action:"sync"}})); } });
  document.addEventListener("keydown", event => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName || "") || event.target?.isContentEditable) return;
    const search = document.getElementById("study-search") || document.getElementById("library-query") || document.getElementById("search");
    if (search && !search.disabled) { event.preventDefault(); search.focus(); }
    else {
      const library=document.querySelector('.main-nav a[href*="browse/"]');
      if (library) {event.preventDefault();window.location.href=library.href;}
    }
  });
  window.PDEReader = {controls, isSaved, isRead, savedStudies, savedCount, update};
  initArchive();
})();

/* Shared publication furniture for generated issues and permanent routes. */
(() => {
  const one = selector => document.querySelector(selector);
  const header = one('.site-header');
  if (!header) return;
  const root = one('.brand').href;
  const url = path => new URL(path,root).href;
  const page = location.pathname.slice(new URL(root).pathname.length).split('/')[0];
  const icon = document.createElement('link');
  icon.rel = 'icon';
  icon.href = url('folio.svg');
  if(!one('link[rel="icon"]'))document.head.append(icon);
  const links = [
    ['', 'Latest issue'], ['archive/', 'Archive'], ['browse/', 'Study library'],
    ['browse/?view=topics','Clinical topics'], ['browse/?view=designs','Study designs'],
    ['trials/','Trial watch'], ['pdfs/','PDF library'], ['editorial/','Methods']
  ];
  const view = new URLSearchParams(location.search).get('view');
  const active = page==='issues' ? 1 : page==='study' ? 2 :
    page==='browse' && view==='topics' ? 3 : page==='browse' && view==='designs' ? 4 :
    links.findIndex(([path])=>path.split('/')[0]===page);
  const tools = one('.header-tools');
  header.innerHTML = `<div class="shell masthead">
    <a class="brand" href="${root}"><img src="${icon.href}" width="46" height="52" alt="">Push Dose <em>Evidence</em></a>
    <span class="discipline">Emergency medicine<br> &amp; clinical pharmacotherapy</span>
    <button class="menu" aria-expanded="false" aria-controls="sections">Menu</button></div>
    <nav class="shell main-nav" id="sections" aria-label="Publication">${links.map(([path,name],i)=>
      `<a href="${url(path)}" ${active===i?'aria-current="page"':''}>${name}</a>`).join('')}
      <a class="lookup" href="${url('browse/?search=1')}"><svg width="19" height="19" viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="8" cy="8" r="6"/><path d="M12.5 12.5L18 18"/></svg>Search</a></nav>`;
  if(tools) one('.masthead').append(tools);
  const menu=one('.menu');
  function toggle(open) {
    header.classList.toggle('expanded',open);
    menu.setAttribute('aria-expanded',String(open));
    menu.textContent=open?'Close':'Menu';
  }
  menu.onclick=()=>toggle(!header.classList.contains('expanded'));
  header.onkeydown=e=>{if(e.key==='Escape'){toggle(false);menu.focus();}};
  if(!one('.skip-link')){
    one('main').id ||= 'main';
    header.insertAdjacentHTML('beforebegin','<a class="skip-link" href="#'+one('main').id+'">Skip to content</a>');
  }
  if(one('.issue-sidebar')){
    const watch=document.createElement('section');
    watch.className='sidebar-section focus';
    watch.innerHTML='<h2>Research watch</h2><h3>Push-dose vasopressors</h3>';
    for(const drug of ['epinephrine','norepinephrine','phenylephrine']){
      watch.insertAdjacentHTML('beforeend',`<a href="${url('browse/?q=push+dose+'+drug)}">${drug[0].toUpperCase()+drug.slice(1)} ↗</a>`);
    }
    watch.insertAdjacentHTML('beforeend','<h3>Magnesium</h3>');
    for(const [q,label] of [['migraine','Acute migraine'],['atrial+fibrillation','AF with rapid ventricular response'],['metoprolol','With metoprolol'],['diltiazem','With diltiazem']]){
      watch.insertAdjacentHTML('beforeend',`<a href="${url('browse/?q=magnesium+'+q)}">${label} ↗</a>`);
    }
    watch.insertAdjacentHTML('beforeend',`<a href="${url('trials/')}">Ongoing clinical trials →</a>`);
    one('.issue-sidebar').prepend(watch);
  }
  if(one('#trials-heading')) one('#trials-heading').textContent='Trial watch';
})();
(() => {
  const feed=document.querySelector('.static-feed');
  document.querySelectorAll('.static-study h3 a[title]').forEach(a=>{if(a.title)a.textContent=a.title;});
  const important=document.querySelector('.issue-sidebar .method-details')?.closest('.sidebar-section');
  const rail=document.querySelector('.issue-sidebar');
  if(important && rail)rail.insertBefore(important,rail.children[1]||null);
  if(feed){
    const following=document.createElement('div');
    following.className='following';
    if(feed.querySelector('.compact-study'))following.innerHTML='<h2 class="continued">Also in this issue</h2>';
    following.append(...feed.querySelectorAll(':scope > .compact-study'));
    feed.append(following);
  }
})();
