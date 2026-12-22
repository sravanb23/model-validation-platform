# DATA

Where this project's market data comes from, the terms each source sets, and
what we may do with it. The data rules themselves are in
[CLAUDE.md](CLAUDE.md#data-rules); the tasks that use each source are in
[ROADMAP.md](ROADMAP.md) (Phase 7 and the tasks that depend on it).

**This file records what the terms pages said when checked. It is not legal
advice.** Terms change: re-check a source before its first use in a task and
whenever a task publishes new results from it, and update the "checked"
date here.

## Rules in short

- **Never commit downloaded third-party data.** Fetch it into `data/raw/<source>/`
  (files as downloaded) or `data/cache/<source>/` (parsed or derived local
  files). Both are gitignored. The same applies to CI: never upload raw or
  cached third-party data as a build artifact.
- Unit tests never touch the network. They use mocked responses, or small
  inlined values only where the source's terms allow redistribution (today:
  the U.S. Treasury rates in `tests/conftest.py`).
- **Ask the owner before** (a) publishing results from a source for the
  first time (README, reports, screenshots), or (b) sending a source's data
  to an AI service. Both approvals are logged in the tables at the end of
  this file.
- Every download writes a small manifest next to the file: source URL,
  retrieval time (UTC), SHA-256, and the terms version noted here. This lets
  a result be traced back to the exact input (planned in task 7.0).

## Status at a glance (checked 2026-12-22)

| Source | Use in this project | Access | Store locally | Publish derived results | Redistribute raw | Terms verified? |
|---|---|---|---|---|---|---|
| U.S. Treasury par yields | Curves, bond checks, crisis replay (rates) | XML/CSV, no key | Yes | Yes | No restriction found; not confirmed | Partly: no statement found |
| FRED (St. Louis Fed) | Treasury cross-check; `VIXCLS` (copyrighted, see Cboe) | REST, free key in `.env` | Yes | Yes for public-domain series; **not** for "Copyright" series without owner permission | Per series | Yes (verbatim) |
| New York Fed SOFR | Overnight swap floating leg, SOFR history | Web/API, no key | Yes | Yes, with notice | Yes, with notice | Yes (verbatim); API page unread |
| Ken French Data Library | Real portfolio returns for VaR; factor returns | CSV in ZIP, no key | Yes | Yes ("summary statistics, charts, and figures") | **No** | Yes (verbatim, first ~half of page) |
| SEC EDGAR (XBRL APIs) | Company fundamentals for the factor model | JSON API + bulk ZIP, no key, declared User-Agent | Yes | Yes | Yes (public information) | Yes (verbatim) |
| ECB euro reference rates | FX risk, FX forwards | CSV/XML, no key | Yes | Yes, ECB cited, modifications stated | Yes, same conditions | Yes (disclaimer page) |
| Cboe VIX history | Option tests, stress scenarios | CSV, no key | Personal non-commercial only | **Not without Cboe's written consent** | **No** | Yes (verbatim) |
| DTCC public swap data (PPD) | Swap-rate reality check | Web dashboard; file downloads unconfirmed | Unknown | Unknown | Unknown | **No: blocked** |
| Tiingo (free plan) | Was: equity prices | API key | **No** (§1.6(a)) | Restricted (§1.4(h)) | No | Yes, partly from a summary |

## Sources in detail

### U.S. Treasury: Daily Treasury Par Yield Curve (in use)

- **Pages checked:** Interest Rate Statistics and Site Policies and Notices
  (home.treasury.gov), 2026-12-22.
- **What they say:** neither page has a copyright, public-domain or reuse
  statement. U.S. federal government works are generally not subject to
  copyright in the U.S., but that general rule is not a statement from this
  site.
- **Re-checked 2026-12-22 (task 7.0):** the Privacy Policy (first ~40k of
  ~59k characters verbatim, the rest summarized), the Daily Treasury Interest
  Rate XML Feed page and the Developer Notice on XML changes. None states
  copyright, reuse, automated-access or rate-limit terms. Silence is not
  permission; the U.S. government-works rule remains the basis.
- **Use:** already in use (the provider, the curve tests and the README
  figures). The 13 rates for 2026-08-31 are inlined in `tests/conftest.py`.
- **History:** par yields are published back to 1990, which covers the 2008
  and March 2020 crisis replays.

### FRED API (in use)

- **Terms:** <https://fred.stlouisfed.org/docs/api/terms_of_use.html>, no
  version date; may be amended "without notice". Read verbatim 2026-12-22.
- **Conditions:**
  - Series "may be owned by third parties and subject to copyright
    restrictions". Before using such a series "for anything other than your
    own personal use, you must contact the data owner to obtain permission."
    These series say "Copyright" in their notes.
  - Required notice in the product: "This product uses the FRED® API but is
    not endorsed or certified by the Federal Reserve Bank of St. Louis."
  - No caching rule is stated. FRED may set bandwidth and transaction limits.
- **Series used today:** the `DGS*` Treasury constant-maturity yields. Their
  notes cite the Treasury; check each series' notes before publishing.
- **`VIXCLS`** is marked "Copyrighted: Citation Required", © Chicago Board
  Options Exchange. Getting it through FRED does not change the Cboe terms
  below.
- **Notice:** in the README since task 7.0.

### New York Fed: SOFR and reference rates

- **Terms:** newyorkfed.org Terms of Use, "Last Updated: 6/9/2023";
  reference-rate pages updated 10/5/2026. Read verbatim 2026-12-22.
- **Licence:** use, copy and distribute content "for your personal or business
  purposes"; "Download, store, and use Content in any format or media."
- **Conditions:**
  - When using or distributing the rates, say they are subject to the Terms of
    Use posted at newyorkfed.org and that the New York Fed has no liability
    for your use. Default attribution: "Content from the New York Fed subject
    to the Terms of Use at newyorkfed.org."
  - Label modified content as modified.
  - Never state or imply that the New York Fed endorses the project.
- **Not checked:** the Markets Data API documentation page returned an empty
  shell, so any API-specific rules are unknown. Read them before task 7.3.
- **What the data is:** the published SOFR is an *overnight* rate, plus
  averages and an index. It begins in April 2018. **It is not a term
  structure:** a SOFR swap curve needs OIS or futures quotes, which the
  NY Fed does not publish (see flag R2 in ROADMAP.md).

### Ken French Data Library

- **Page:** <https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html>,
  read 2026-12-22. The first ~40k of ~84k characters were read verbatim; the
  rest came from a summary. No date is given for the terms.
  **Re-checked 2026-12-22 at the start of task 1.6:** the three sentences
  below are unchanged word for word. The page now also says: "You may use
  the data if your use is consistent with these guidelines." The file
  itself ends with "Copyright 2026 Eugene F. Fama and Kenneth R. French".
- **Terms (verbatim):**
  - "Since it is available, we allow others to use it as academics would, to
    produce summary statistics, charts, and figures."
  - "We do not allow redistribution of the data in any form, including in
    software that is distributed."
  - "Please be forewarned that this permission may be rescinded in the
    future."
- **Meaning for us:**
  - VaR figures, factor exposures and charts in the README fit the permission.
  - Never commit the CSVs, inline them as test fixtures, or ship them in a
    package or Docker image.
  - Cite the library next to any published figure.
- **Daily data available:** US 3-factor and 5-factor (2x3), momentum,
  short- and long-term reversal; 6/25/100 size-sorted portfolio sets; 5, 10,
  12, 17, 30, 38, 48 and 49 industry portfolios. Daily returns run from
  1926-07-01 to 2026-10-31. Files are CSV or TXT inside ZIPs.
- **Limits:**
  - These are *portfolio* returns, not single stocks.
  - The factors are market-wide time series, not the cross-sectional
    exposures a Barra-style model estimates (flag R3).
  - Daily availability of the international (non-US) files was not checked.

### SEC EDGAR (XBRL "companyfacts" / "frames")

- **Pages:**
  - EDGAR API page, last reviewed 2025-04-08;
  - "Accessing EDGAR Data", last reviewed 2026-11-20;
  - Privacy and security policy, modified 2017-05-12.
  - All read verbatim 2026-12-22.
- **Conditions:**
  - "Current max request rate: 10 requests/second", across all machines.
  - Declare a User-Agent ("Sample Company Name AdminContact@<sample company
    domain>.com"). The project will read it from `.env`, never hard-code it.
  - "The SEC does not allow botnets or automated tools to crawl the site."
  - Use the bulk `companyfacts.zip`, rebuilt nightly, for whole-universe pulls.
  - No authentication or API key.
- **Reuse:** "Information presented on www.sec.gov is considered public
  information and may be copied or further distributed." Don't use SEC or
  EDGAR names or logos in a way that implies endorsement.
- **Limits:**
  - XBRL tags vary by company and get restated. Use the *filing* date, not
    the period end, to avoid look-ahead.
  - Book-to-price needs prices, and stock prices are still open (D2).
  - Few non-US companies file here (flag R3).

### ECB euro foreign-exchange reference rates

- **Pages:** ECB disclaimer and copyright page, and the reference-rates page,
  read 2026-12-22. The disclaimer conditions were confirmed from the page
  text; the "information purposes only" wording came from a summary.
- **Conditions:**
  - Information may be reused freely, but "it must appear accurately and the
    ECB must be cited as the source."
  - If the information is modified (for example, cross rates or returns),
    "this must be stated explicitly."
- **Caveat:** the rates are published for information only, and the ECB
  accepts no liability for decisions based on them. Each is one daily
  rate against the euro, so it is not synchronous with U.S. closing prices. USD cross rates are derived by
  us and must be labelled as modified.
- **History:** the series starts in 1999, so it covers both crisis replays.

### Cboe VIX history: restricted

- **Download:** `VIX_History.csv` from the Cboe VIX historical-data page
  ("1990 to present"). The page says the data is furnished "without
  responsibility for accuracy".
- **Terms:** cboe.com/terms, "Last Updated: November 16, 2022", read verbatim
  2026-12-22.
  - "You may view, print and download one copy of the Materials for your
    personal non-commercial use."
  - Otherwise you may not copy, store, publish, or "create a derivative work
    … from" the Materials "without Cboe's prior written consent". The
    Materials include data.
  - cboe.com/use-of-content: using Cboe data requires advance approval and a
    signed licence agreement.
  - On termination, "you must destroy promptly all Materials obtained from
    the Website".
- **Meaning for us:**
  - Local, personal use is allowed.
  - **Publishing VIX-derived numbers or charts (README, reports, a public
    front end) is not**, unless Cboe agrees in writing.
  - FRED's `VIXCLS` carries the same restriction.
- **Plan:** VIX-based tasks stay local and unpublished unless the owner gets
  consent. Published stress scenarios calibrate volatility shocks from the
  realized volatility of Ken French returns instead (flag R1).

### DTCC public swap data (PPD): terms not verified

- **What we tried on 2026-12-22:**
  - The PPD dashboard (pddata.dtcc.com/ppd/) is JavaScript-driven: only its
    title loaded, so download links, history depth and footer terms couldn't
    be seen.
  - The DTCC site terms ("Last Updated: March 11, 2026") loaded only their
    introduction, which says rights to some material "may be subject to
    separate agreements with DTCC".
- **Status: blocked.** Before task 7.5, someone must read the PPD terms in a
  browser and record here:
  - whether historical files can be downloaded and automated;
  - how far back they go;
  - whether derived statistics may be published.
- **Expected limits** (to confirm against the terms and the data itself):
  - Public dissemination comes from post-2012 Dodd-Frank reporting, so
    there is no 2008 coverage.
  - SOFR swaps trade in volume only from about 2020–2021.
  - Trades are capped and anonymized.

### Rejected: Tiingo free plan

Checked 2026-12-22 against Terms of Service last updated 2026-12-03 (see
ROADMAP D2):
- §1.6(a) forbids persistent storage.
- The licence is internal-use only.
- §1.4(h) restricts publication.

Not used.

### Out of scope

**Consumer credit data** (bureau files, loan-level consumer data, credit
scores). Consumer credit risk is out of scope for this project.

## Approval log

### Publishing results from a source

| Source | Approved by owner | Date | Scope |
|---|---|---|---|
| U.S. Treasury | Yes (existing README) | before 2026-12-22 | Curve figures and bond checks |
| FRED `DGS*` | Yes (existing README) | before 2026-12-22 | Treasury-vs-FRED reconciliation; the FRED notice still to be added |
| All others | Not yet | — | Ask before the first published result |

### Sending a source's data to an AI service

| Source | Approved | Date | Scope |
|---|---|---|---|
| (none) | — | — | No source has been approved. The AI phase (Phase 10) must ask first. Our own computed results that contain no raw third-party data still need a one-time owner decision (task 10.0). |
