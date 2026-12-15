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
