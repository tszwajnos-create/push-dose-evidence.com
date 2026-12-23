# Operating Push Dose Evidence

## Publication

The production branch is main. The Daily Literature Update workflow starts at 13:00 UTC each day. The platform runs without a paid database. To retry, select Actions, Daily Literature Update, Run workflow on main. Runs share a concurrency group. Confirm a prior run has finished before retrying.

1. The workflow tests the pipeline and runs update.py. The rolling window is seven days. PubMed publication, entry, electronic publication and creation dates and Europe PMC first publication and first indexing dates are distinct searches. The 50 journal targets use PubMed publication and entry dates. The registry is independent.
2. The program tracks source failures and pagination and keeps publication and discovery dates separate. PMID, normalized DOI and title matches suppress repeats. A broader item may be promoted once. Preprints and secondary analyses are not comprehensively linked. Earlier issues are retrospective selections. One missing recent day can be recovered per run. Do not treat incomplete coverage as a negative result.
3. Daily selections are in reports.json. build_archive.py regenerates the searchable index, abstracts, permanent dated pages and PDF listing. Retain data/historical.json and data/pdf_manifest.json and their referenced PDFs. Optional AI drafts depend on existing repository secrets. The new reader presents indexed excerpts, not AI practice advice.
4. surveillance.py checks PubMed correction links across the catalog, a keyword subset of the NEJM contents feed, and up to 100 openFDA drug enforcement records by report date from the past 14 days. These are snapshots, not an exhaustive or permanent regulatory archive. Never infer a recall from a product name alone. PubMed status checks are all-or-nothing. The last verified snapshot is kept on error.
5. The workflow commits generated output and explicitly requests a Pages build. Check the Pages deployment and confirm reports.json, surveillance.json and the public inbox reflect the same run. A successful API request alone does not establish deployment. Confirm actual HTTPS separately. A failure banner reflects the most recent unsuccessful retrieval when its status could be published. If the workflow itself stops, use Actions logs and the visible last-search date.

## Recovery and checks

Use Python 3.12 and Node. Run python -m unittest, node --check reader.js, node test_browser.cjs and node test_folio.cjs. The Node suites cover legacy fallback helpers. Serve locally with python -m http.server 8765. Test the inbox, keyboard access, narrow screens, a bookmarked study, a retracted paper, incomplete issues, date links, saved records and PDF downloads. reader.js and field.css are shared across permanent routes. Saved searches, review checkpoints, reading flags and worksheet notes are local to the browser origin. Do not store patient data.

Check action failures for source outages, timeouts, publication conflicts and Pages permissions. A same-day retry retains earlier selections. For a push conflict, rerun on current main after reviewing changes. For a visual rollback use backup/pre-fieldbook as a source for application files, preserving newer daily data. Do not reset main to the backup. No custom-domain changes were made. Pages certificate management requires repository administration access.
