"use strict";
if (!window.fieldbook) {
"use strict";
const archiveDate = document.getElementById("archive-date");
const archiveOpen = document.getElementById("archive-open");
const archiveNote = document.getElementById("archive-note");
const available = new Set(
  [...document.querySelectorAll(".calendar-day")]
    .map(a => a.getAttribute("href")?.match(/issues\/(\d{4}-\d{2}-\d{2})\//)?.[1])
    .filter(Boolean)
);
function go() {
  const date = archiveDate.value;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    archiveNote.textContent = "Choose a date.";
    return;
  }
  if (!available.has(date)) {
    archiveNote.textContent = "This date is not in the archived coverage.";
    return;
  }
  window.location.assign("../issues/" + date + "/");
}
archiveOpen.addEventListener("click", go);
archiveDate.addEventListener("change", () => {
  archiveNote.textContent = available.has(archiveDate.value)
    ? "Click Open issue to see the paper summaries and figures."
    : "This date is not in the archived coverage.";
});

const months=[...document.querySelectorAll('.archive-month')];
const years=new Set();
for (const month of months){
  const key=month.id.slice(6);
  years.add(key.slice(0,4));
  const first=month.querySelector('.calendar-day');
  if(!first)continue;
  const date=new Date(first.getAttribute('href').split('/')[2]+'T12:00:00');
  month.querySelector('h2').textContent=date.toLocaleDateString('en-US',{month:'long',year:'numeric'});
  first.style.gridColumnStart=date.getDay()+1;
  month.querySelector('.calendar-days').insertAdjacentHTML('afterbegin',
    ['Su','Mo','Tu','We','Th','Fr','Sa'].map(s=>'<span class="weekday">'+s+'</span>').join(''));
  for(const a of month.querySelectorAll('.calendar-day'))a.setAttribute('aria-label',a.title);
}
const picker=document.querySelector('.archive-picker');
const yearSelect=document.createElement('select');
yearSelect.setAttribute('aria-label','Issue year');
yearSelect.add(new Option('All years',''));
years.forEach(y=>yearSelect.add(new Option(y,y)));
yearSelect.onchange=()=>months.forEach(m=>m.hidden=!m.id.startsWith('month-'+yearSelect.value));
picker.prepend(yearSelect);
picker.insertAdjacentHTML('afterend','<p class="calendar-help">Superscripts show selected studies. Open a date for coverage notes and additional research. <a href="../browse/">Search by publication date →</a></p>');

const overview=document.createElement('section');
overview.innerHTML='<div class="tag">Selected studies per issue month</div><nav aria-label="Jump to month" class="month-map"></nav>';
const links=overview.querySelector('nav');
const counts=months.map(m=>[...m.querySelectorAll('.calendar-day small')].reduce((sum,s)=>sum+Number(s.textContent),0));
months.forEach((m,i)=>{
  const link=document.createElement('a');
  link.href='#'+m.id;
  link.textContent=m.querySelector('h2').textContent.slice(0,3)+' · '+counts[i];
  link.title=m.querySelector('h2').textContent+' · '+counts[i]+' studies';
  const bar=document.createElement('i');
  bar.style.height=3+counts[i]*65/Math.max(1,...counts)+'px';
  link.prepend(bar);
  links.prepend(link);
});
yearSelect.addEventListener('change',()=>[...links.children].forEach(a=>a.hidden=document.getElementById(a.hash.slice(1)).hidden));
picker.before(overview);

}
