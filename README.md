# Push Dose Evidence

**Small doses. Big clinical impact.** A free, static emergency medicine pharmacotherapy literature surveillance dashboard.

Live site: https://tszwajnos-create.github.io/push-dose-evidence.com/

## Daily workflow

The GitHub Action in \`.github/workflows/daily.yml\` runs at **13:00 UTC** (7 AM Central Standard Time or 8 AM Central Daylight Time; GitHub may delay scheduled workflows). It:

1. Runs the regression tests (\`python -m unittest -v test_update.py\`).
2. Queries **Europe PMC** and **PubMed E-utilities** for separate publication and indexing date windows; PubMed surveillance targets 50 indexed journals. This is not direct publisher-site surveillance. Requests make up to three attempts, and incomplete searches are labeled.
3. Screens article titles/abstracts for clinical and pharmacotherapy relevance, excludes obvious case reports/comments from daily treatment triage, and deduplicates by PMID/DOI across published issues. A previously supplemental article may be promoted if updated rules establish a direct treatment question.
4. Writes up to 8 treatment-focused articles plus a separate secondary list to \`reports.json\`, preserving prior report days.
5. Commits the updated JSON to the default branch.

GitHub Pages is hosted from the **main** branch, root folder. Check the [Actions tab](https://github.com/tszwajnos-create/push-dose-evidence.com/actions) to verify both the search and GitHub Pages deployments. GitHub Pages may not rebuild on every commit made with the default Actions token; if it stops updating, configure a separate Pages deployment workflow with \`actions/deploy-pages\`.

## What the site does and does not do

- The **automated relevance score** is a heuristic out of 100:
  - ED applicability: 30
  - Pharmacotherapy relevance: 25
  - Potential practice impact: 20
  - Evidence strength proxy: 15
  - Novelty proxy: 10
- The displayed scores indicate which studies merit review, **not** clinical benefit, a validated quality scale, or real novelty.
- Without an AI API key, the website does **not** automatically write critical appraisals or generate outcome graphics. It continues to search the literature and update article links at no API cost.
- With an AI API key, the optional journal club generator requests an evidence-based draft for up to eight selected articles per day; the analysis is **AI-generated and requires human verification**. It does not constitute a validated methodological assessment. Outcome charts only appear when the displayed numerical values and a direct source excerpt pass a mechanical provenance check. Mechanical checks do **not** establish clinical accuracy.
- Formal FDA monitoring and exhaustive publisher coverage are not yet implemented.
- The charts show *article counts and screening scores*, **not clinical outcomes**.
- The displayed abstracts are shortened source excerpts; review the publisher or PubMed record for original findings.
- No OpenAI API key, paid service, or patient data is needed.

## Local testing

Python 3.10 or newer:

\`\`\`sh
python -m unittest -v test_update.py
python update.py
python -m http.server 8000
\`\`\`

Visit http://localhost:8000/ . Note \`python update.py\` performs live requests to Europe PMC.

## How to make an update

Edit \`index.html\`, \`styles.css\`, \`app.js\`, or \`update.py\` in a new branch, run tests, and open a pull request. Merge after reviewing changes. Workflows operate from the default branch.

## Limitations and operating notes

- PubMed and Europe PMC provide overlapping, finite, indexed retrieval, not exhaustive publisher coverage. Reported match counts, retrieved records, page completion, and failed requests are present in each report.
- Search terms, record ordering, upstream database availability and indexing limitations, and daily selection caps mean relevant studies may be missed. Same-day reruns retain previously published selections.
- Misleading legacy V1 report data is excluded from newly generated reports. Older commits remain available in Git history.
- A publication date can precede the ingestion date. Search both online publication and indexing dates.
- Never enter GitHub passwords, account credentials, or API keys into public repository files.


## Journal club drafts and full-text links

The report record can now contain:
- \`pdf_url\`: a publisher-provided PDF link supplied directly by Europe PMC's full-text metadata, when present.
- \`full_text_url\`: an Europe PMC article landing page when a PMCID exists.
- \`journal_club\`: AI draft sections and provenance-checked outcome comparisons, **only when configured**.

**The site links to PDFs rather than copying publisher files to GitHub.** Some articles are paywalled or only offer a publisher landing page. Open access does not automatically mean unrestricted redistribution.

### Optional AI setup (separate paid service)

AI-generated reviews are **off by default**. Your existing ChatGPT subscription and GitHub connection do not automatically provide usage of the OpenAI API. If you opt in, create an API key in your own OpenAI API account, set a spending limit, and save it as the GitHub Actions repository secret \`OPENAI_API_KEY\` under **Settings → Secrets and variables → Actions → New repository secret**. Never paste keys in code, chat, or public files.

The daily workflow uses the environment variable \`PDE_AI_MODEL\` (defaults to \`gpt-4.1-mini\`; can be set via Actions repository variables if available) and processes up to eight new articles. API usage **may incur charges**. The AI draft is generated from an open-access full-text excerpt when Europe PMC supplies it, otherwise an abstract excerpt. Source limitations are shown on each review. If the API is unavailable, the daily report still publishes without reviews.

Structured journal club content: clinical question, design, population, intervention, comparator, primary and secondary outcomes, safety, statistics, internal and external validity, strengths, limitations, pharmacist implications, clinical takeaway and uncertainties.

**Important:** An AI-generated appraisal is not equivalent to a pharmacist reviewing a full published manuscript. Outcome graphics are suppressed when their numeric values cannot be directly matched to an excerpt, but attribution and study design still require independent review.

Manual smoke checks: \`python -m unittest -v test_update.py test_reviews.py\`, \`node --check app.js\`, and \`python -m json.tool reports.json > /dev/null\`.

## Article count and dates

- The current edition is shown first, sorted by **America/Chicago** report date.
- The V2 engine publishes **at most eight** high-/moderate-relevance items per day. This is a cap, not a target.
- The old 735-article edition was produced by the overly broad V1 screening code. It is dropped from newly published report data and remains recoverable from Git history.
- An empty report is acceptable and preferable to filling the page with low-relevance articles.


## Daily editions and the two editorial lanes

Every report includes a Central Time date. The homepage defaults to the newest issue and includes previous/next navigation, a date selector and clickable past-edition cards. A date-specific URL uses \`?issue=YYYY-MM-DD\`, so you can bookmark a particular edition. The archive preserves earlier daily report data without rerunning an old query when someone browses previous days.

**The Morning Bolus:** max eight studies, filtered for direct emergency medicine medication decisions, comparisons, safety, dosing or pharmacotherapy treatment questions. An article mentioning a drug in passing does not automatically qualify.

**Beyond the Bolus:** up to ten potentially interesting but less prescribing-actionable studies, including telemedicine, workflows, medication reconciliation, diagnostics, outpatient follow-up, and elective-procedure research. It is intentionally collapsed below the article title summary, not mixed into the homepage's featured treatment list.

Both categories are heuristic editorial triage, not independent clinical vetting. Users must check the original study for appropriate evidence before practice changes. A day with no treatment studies is legitimate.

The site is an evolving archive beginning with the available curated reports. It does **not** retroactively recreate historical daily editions from dates when the site did not run.


## Next Dose: clinical trial horizon watch

The Next Dose section uses the public **ClinicalTrials.gov API v2** with six acute-care topic searches, locally screens **interventional drug/biological** studies, removes duplicate NCT IDs, and displays at most 12 selected active or planned trials. The daily GitHub Action refreshes \`trials.json\` without an API key and keeps the previous file if all registry searches fail.

Each trial is linked to its official registration and displays investigational medications, recruitment status, phase, target enrollment and **registry-reported primary completion date**. Dates marked estimated may move, and trial completion is **not** a publication forecast or proof of treatment benefit. Search is selective, not exhaustive. The trial feed is not merged into the daily published-evidence archive.

## Optional custom website address

GitHub Pages hosting remains free; you separately register and renew a domain such as \`push-dose-evidence.com\` with a registrar. **Do not set a CNAME or DNS records until you own and confirm the exact domain.**

After purchasing the domain, open repository **Settings → Pages**, set the **Custom domain** to the purchased name, and save. Add apex DNS A records at the domain registrar pointing to GitHub Pages: \`185.199.108.153\`, \`185.199.109.153\`, \`185.199.110.153\`, \`185.199.111.153\`. Optionally create \`www\` CNAME pointing to \`tszwajnos-create.github.io\`. Enable HTTPS when available. Use https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site as the authoritative setup guide. DNS propagation may take up to 24 hours.


## Editorial design and source-linked visual abstracts

The homepage presents selected studies as a medical-journal reading list rather than putting algorithmic relevance scores first. Screening scores remain internal for title/abstract triage, with the methodology available in expanded article details.

**Real outcome figures:** The visuals.json file contains a small set of source-checked outcome graphics keyed by PubMed ID. Each figure links to a source, distinguishes primary from secondary endpoints, identifies units and methods, and displays a human-verification notice. The site never fills gaps with simulated figures. Adding further outcome charts requires reviewing the original article/abstract and a code change.

Currently source-checked figures:
- PMID 43167898, DKAT randomized trial: primary bicarbonate trajectory p=0.343; secondary ICU length of stay median 1.2 vs 1.5 days, p=0.008. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC13857336/
- PMID 43170458, nebulized fentanyl randomized trial: 30-minute mean VNRS decreases of 3.11, 3.26, 4.15 for doses 2, 3, and 4 mcg/kg; between-group p=0.080. Source: https://pubmed.ncbi.nlm.nih.gov/43170458/

All information was **source-checked by an AI assistant, not independently verified by a pharmacist**. The figures are visual reading aids rather than treatment recommendations. Effect estimates, confidence intervals, denominators and outcomes must not be invented. Run `python -m unittest -v test_visuals.py` before publishing new curated figures.


## Six-month retrospective archive and study-design library

The website publishes permanent date-specific HTML pages at `/issues/YYYY-MM-DD/`, a browsable calendar at `/archive/`, and a separate study-type catalog at `/browse/`. The catalog supports randomized controlled trials, meta-analyses, systematic reviews, case reports, cohort/observational research, guidelines and other publications. The main daily digest stays focused on acute medication treatment decisions, while **case reports are only in the broader searchable library**.

`archive_pipeline.py` retrieves up to six calendar months of Europe PMC MEDLINE publication metadata using weekly query windows and cursor pagination (with explicitly documented limits). It assigns papers to dates by **first online publication date**, not the day the website first displayed them. Retroactive records are marked `retrospective_reconstruction` and are never represented as historically published issues. Dates without eligible papers are included with a clear empty-state notice; we do not invent papers to fill dates.

`build_archive.py` reads `data/historical.json` and `reports.json`, produces an independently linked page for each day, and writes the compact `archive_index.json` and broader `catalog.json`. The daily workflow updates the newest issue pages without re-running six months of searches. The backfill workflow runs once on deployment of `archive_pipeline.py` (or on manual dispatch) and commits historical data, dated pages and catalog results.

### Infographic and evidence limitations

Every dated treatment paper gets a **visual evidence summary** showing study design, topic, original abstract excerpt and source links. If directly available in the indexed abstract, p values and confidence intervals are displayed **only as verbatim source quotations** so the reader can check which endpoint they actually describe. If validated numerical treatment comparisons are not available, the page explicitly says so rather than constructing fictional bars or confidence intervals. Two individually source-checked studies have richer comparison charts in `visuals.json`. Future figures require data-grounding review; AI-assisted extraction is **not independent pharmacist validation**.

ClinicalTrials.gov records remain in the separate Next Dose section and are not evidence of treatment benefit.

### Deploying generated pages

GitHub's default `GITHUB_TOKEN` commits do not automatically trigger a branch-based GitHub Pages build. The companion `Republish automated literature site` workflow requests a Pages rebuild when the daily updater or six-month backfill completes. This requires Pages write permission. Check the Actions runs for any permission or deployment errors.

Run offline tests: `python -m unittest -v test_archive.py`; regenerate local pages with `python build_archive.py` (the six-month historical data file is optional, so it initially creates pages only for existing live issues).


## Source-grounded journal club briefs (no API key required)

`evidence_briefs.py` produces expandable source-based journal club worksheets for each featured treatment paper on the permanent dated issue pages. It includes a study-question title, exact abstract statements on methods/participants, outcomes, p values/confidence intervals, safety, and stated limitations, plus explicit prompts for further clinical appraisal. These are **automatically extracted excerpts, not completed PICO or human-verified clinical reviews**.

When an abstract contains a complete source-reported OR/RR/HR and 95% CI in the same contiguous statement, the site draws a small annotated CI interval with a null ratio of 1 and reproduces the original sentence. It **does not** infer effects, endpoints, dosing advice, or missing statistical values. Only literal source-backed information gets numeric graphics; existing manually source-checked graphics in `visuals.json` remain available.

The new `enrich_abstracts.py` retrieves longer MEDLINE abstracts for current and historical featured papers (in batches, no API key), keeps existing text if a source request fails, and labels the abstract source. The daily workflow runs this enrichment before optional AI drafts and rebuilding the permanent archive, so archived briefs can improve when fuller source abstracts are available. Daily screening now keeps up to 6,000 abstract characters, instead of 780.

The optional extended journal-club drafts remain **disabled until an `OPENAI_API_KEY` secret is explicitly configured by the site owner**. The inference API is independently billed. If enabled, drafts appear below source-grounded briefs with an unambiguous human-verification warning. Enabling a key does not confer human approval and must not automatically yield treatment recommendations.

An editorial standards and corrections page is at `/editorial/`. It clarifies retrospective date provenance, sourcing, the difference between source extraction and clinical judgment, and a public corrections pathway.

Run `python -m unittest -v test_evidence_briefs.py` for provenance tests. It checks exact text-derived CI intervals, rejects inverted/mismatched ratios, tests missing outcome handling and prevents unsafe text rendering.


## Daily issue visual evidence miniatures

The dated archive builder writes `briefs.json` for all selected articles in the stored live reports. The daily homepage loads this lightweight summary and displays a source-quoted result or a published OR/RR/HR plus its 95% CI immediately in the article card. Source-extracted values are not labeled as primary outcomes or treatment recommendations unless independently confirmed. The two manually source-checked figures in `visuals.json` take precedence over automatic extracts. `briefs.json` is regenerated and committed by the daily workflow together with permanent archive pages. If unavailable, ordinary indexed-abstract snippets remain as fallback.


### Publishing reliability (December 18, 2026)

Empty but valid issues no longer fail the static-page or browser regression tests. An all-source retrieval failure leaves the existing reports unchanged; partial coverage and upstream retrieval failures are labeled. A second broader search runs when no treatment studies are found. Each run attempts to recover the most recent missed date within the rolling window, marking it as reconstructed rather than originally published. Optional registry, abstract-enrichment and AI steps have bounded runtimes so ancillary work cannot block daily publication. The homepage flags an overdue issue after 10:00 AM Central Time. FDA monitoring and direct daily publisher website checks are not implemented by this repair.


### Full result pagination (December 19, 2026)

The former 100-record Europe PMC and 150-record PubMed query caps are removed. Europe PMC follows cursor pages to the reported hit count; PubMed retrieves the matched UID list and fetches records in batches of 150. Queries exceeding the NCBI 10,000-UID per-query limit are split into disjoint publication or indexing date ranges when possible. One-day queries that remain above the provider limit are explicitly marked incomplete. Each source request is rate-limited and retried individually. Completed pages are retained if later pages fail, with per-query match counts, retrieved counts, successful request counts, and diagnostics stored in the report. A new scheduled run starts fresh; partial pages are retained for screening but are not a durable cross-run checkpoint. The daily primary and secondary reading-list selection caps are separate from retrieval and remain in place. Full result retrieval is not a claim of exhaustive literature coverage.

### Premium editorial edition (December 21, 2026)

The Morning Bolus opens with The Signal: one prominently typeset lead study, followed by a two-column research digest and a compact search, archive, and coverage rail. The self-hosted, OFL-licensed PDE Serif/Sans/Mono subsets provide an independent visual identity. No reusable AI-generated photography is displayed. Actual source-traced outcome charts appear where data support them; otherwise the original abstract excerpt is available, without a fabricated graphic. The full article title, publication date and source remain identifiable.

The study library has a browser-local watchlist, keyword-based population filters, saved/read state, and side-by-side comparison of up to three records and available source quotations. The study reader includes an AMA-style citation (verify absent bibliographic details), RIS export, printing, reading mode, and an original-publication DOI link when supplied. Press slash outside a text field to focus literature search. No account or cross-device sync is claimed.

Screening version 6 excludes or moves explicitly non-drug interventions, device/procedure studies and trial protocols into the broader-research lane; papers more than 30 days old in the indexing window are not featured as new treatment evidence. Original publication dates remain visible. Same-day reruns retain missed records without restoring disqualified lead items. Cross-issue checks use normalized title, DOI and PMID. Historical issues are preserved. All evidence remains automated unless explicitly documented as independently reviewed.

## Reading appearance

Use the moon or sun in the header to switch between the original light edition and the dark reading edition. The site follows the device preference on a first visit and remembers an explicit choice in local browser storage. Figures retain their original data and scales. The daily literature and PDF workflows are unchanged.
