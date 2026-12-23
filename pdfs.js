"use strict";
if (!window.fieldbook) {
"use strict";
(() => {
  const root=document.getElementById("pdf-days"),date=document.getElementById("pdf-date"),
        query=document.getElementById("pdf-search"), availability=document.getElementById("pdf-availability"),
        result=document.getElementById("pdf-results"), form=document.getElementById("pdf-filters");
  if(!root||!date||!query||!availability||!result||!form)return;
  const days=[...root.querySelectorAll(".pdf-day")];
  for(const card of root.querySelectorAll('.pdf-entry[data-pdf-state="record"]')){
    const label=card.querySelector('.pdf-state');
    if(label && label.textContent.includes("Publisher"))label.textContent="Publisher / PubMed · Access unverified";
  }
  const fields=['journal','topic','study_type'];
  const filters=new Map();
  const records=new Map();
  fetch('../catalog.json').then(r=>r.json()).then(({studies})=>{
    studies.forEach(a=>records.set(String(a.pmid),a));
    fields.forEach((key,i)=>{
      const label=document.createElement('label'),select=document.createElement('select');
      label.textContent=['Journal','Clinical topic','Study design'][i];
      select.add(new Option('All',''));
      for(const value of [...new Set(studies.map(a=>a[key]).filter(Boolean))].sort())select.add(new Option(value,value));
      select.onchange=apply;
      filters.set(key,select);
      label.append(select); form.append(label);
    });
    apply();
  }).catch(()=>{result.textContent+=' Additional catalog filters unavailable.'});
  function apply() {
    const q=query.value.trim().toLowerCase(), status=availability.value, selected=date.value;
    const chosen=[...filters].filter(([,s])=>s.value);
    let count=0, issues=0;
    for(const day of days) {
      let matches=0;
      for(const card of day.querySelectorAll(".pdf-entry")) {
        const id=card.querySelector('a[href*="study/?pmid="]')?.href.split('pmid=')[1];
        const yes=chosen.every(([key,select])=>records.get(id)?.[key]===select.value)&&(!q||card.dataset.pdfSearch.includes(q))&&(!status||card.dataset.pdfState===status);
        card.hidden=!yes;
        if(yes)matches++;
      }
      const show=(!selected||day.dataset.date===selected)&&(!(q||status||chosen.length)||matches>0);
      day.hidden=!show;
      if(show) {
        count+=matches;issues++;
        if(selected||q||status||chosen.length)day.open=true;
      }
    }
    result.textContent=count+" article records in "+issues+" issue"+(issues===1?"":"s")+(count===0?". Try another date or availability filter.":".");
  }
  function syncHash(){
    const match=location.hash.match(/^#date-(\d{4}-\d{2}-\d{2})$/);
    if(match&&days.some(d=>d.dataset.date===match[1])) date.value=match[1];
    else if(days.length&&!date.value) date.value=days[0].dataset.date;
    apply();
  }
  form.addEventListener("submit",e=>e.preventDefault());
  query.addEventListener("input",apply);availability.addEventListener("change",apply);
  date.addEventListener("change",()=>{const url=new URL(location.href);url.hash=date.value?"date-"+date.value:"";history.replaceState({}, "",url);apply();});
  const reset=document.createElement('button');
  reset.type='button';reset.textContent='Clear filters and show all dates';
  reset.onclick=()=>{
    for(const el of form.querySelectorAll('select,input'))el.value='';
    date.dispatchEvent(new Event('change'));
  };
  result.after(reset);
  window.addEventListener("hashchange",syncHash);
  syncHash();
})();

}
