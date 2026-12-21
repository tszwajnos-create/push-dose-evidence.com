"use strict";
(() => {
  const root=document.getElementById("pdf-days"),date=document.getElementById("pdf-date"),
        query=document.getElementById("pdf-search"), availability=document.getElementById("pdf-availability"),
        result=document.getElementById("pdf-results"), form=document.getElementById("pdf-filters");
  if(!root||!date||!query||!availability||!result||!form)return;
  const days=[...root.querySelectorAll(".pdf-day")];
  function apply() {
    const q=query.value.trim().toLowerCase(), status=availability.value, selected=date.value;
    let count=0, issues=0;
    for(const day of days) {
      let matches=0;
      for(const card of day.querySelectorAll(".pdf-entry")) {
        const yes=(!q||card.dataset.pdfSearch.includes(q))&&(!status||card.dataset.pdfState===status);
        card.hidden=!yes;
        if(yes)matches++;
      }
      const show=(!selected||day.dataset.date===selected)&&(!(q||status)||matches>0);
      day.hidden=!show;
      if(show) {
        count+=matches;issues++;
        if(selected||q||status)day.open=true;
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
  window.addEventListener("hashchange",syncHash);
  syncHash();
})();
