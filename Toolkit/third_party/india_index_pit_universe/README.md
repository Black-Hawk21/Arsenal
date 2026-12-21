# Point-in-time Indian equity index universe

Survivorship-bias-free constituent histories for 41 Indian equity indices, from 1 January 2015 or each index's launch date through 30 November 2026. For any date in that range you can look up who was in an index, under the ticker used on that date or under today's ticker for the same company.

This is an independent reconstruction from official change announcements and archived official lists. It is not official exchange data, it is not affiliated with or endorsed by NSE Indices Limited or BSE Limited, and it is not investment advice. NIFTY, SENSEX and related names are trademarks of their respective owners.

## Indices covered

`broad/` holds the ten main indices. Nifty Midcap 150 and Nifty Smallcap 250 start on 1 April 2016, their launch date. Nifty Bank, Nifty Financial Services and Nifty IT appear once, under `broad/`, even though they are also listed on the sectoral page.

| Key | Index | Start |
|---|---|---|
| `NIFTY50` | NIFTY 50 | 2015-01-01 |
| `SENSEX` | S&P BSE SENSEX | 2015-01-01 |
| `NIFTYBANK` | NIFTY BANK | 2015-01-01 |
| `NIFTYNEXT50` | NIFTY NEXT 50 | 2015-01-01 |
| `NIFTY100` | NIFTY 100 | 2015-01-01 |
| `NIFTY500` | NIFTY 500 | 2015-01-01 |
| `NIFTYMIDCAP150` | NIFTY MIDCAP 150 | 2016-04-01 |
| `NIFTYSMALLCAP250` | NIFTY SMALLCAP 250 | 2016-04-01 |
| `NIFTYFINSERV` | NIFTY FINANCIAL SERVICES | 2015-01-01 |
| `NIFTYIT` | NIFTY IT | 2015-01-01 |

`sectoral/` holds every other index on the [NSE Indices sectoral page](https://www.niftyindices.com/indices/equity/sectoral-indices). Indices launched after 2015 start on their launch date (see the table under Validation, or `sectoral/coverage.md`).

## Use

Clone the repository, install the dependencies (`pip install pandas pyarrow`, or `pip install .` from the repo root), and import from the repo root so the data files sit beside the helper module.

```python
from pit_universe import members, history, indices

indices()
# all tracked keys, e.g. 'NIFTY50', 'SENSEX', 'NIFTYAUTO', ...

members('NIFTY50', '2018-06-15')
# tickers as traded on that date

members('NIFTY 50', '2018-06-15', symbols='current')
# the same companies, under today's tickers

history('NIFTYBANK')
# month-end membership: date, symbol, current_symbol, isin, company, is_extra

history('NIFTYBANK', kind='changes')
# dated add and remove events, with a source for every row

history('NIFTYBANK', kind='spells')
# membership spells (start inclusive, end exclusive)
```

From the command line, at the repo root:

```
python pit_universe.py NIFTY50 2020-03-31
```

A change with effective date E applies from the trading session of E (after the close of the previous session). `members()` raises an error for dates before an index's coverage start, and warns if you ask for a date after the latest build.

## Folder layout

Per folder (`broad/`, `sectoral/`):

| Path | Content |
|---|---|
| `changes/<INDEX>.csv` | effective_date, action (add or remove), symbol (as announced), current_symbol, isin, company, source_url_or_file, notes, event_kind, bse_code |
| `snapshots/<INDEX>.parquet` and `.csv` | month-end membership from the start month to 30 November 2026: date, symbol (as traded then), current_symbol, isin, company, is_extra (demerger dummy or DVR line) |
| `intervals/<INDEX>.csv` | membership spells (start inclusive, end exclusive), used by `members()` |
| `validation/<INDEX>.csv` | every archived official list compared with the reconstruction |
| `validation/partition_checks.csv` (broad only) | Nifty 100 = Nifty 50 plus Next 50; Nifty 500 = Nifty 100 plus Midcap 150 plus Smallcap 250 |
| `coverage.md` | per index: range, events, validation results, count history, gap months |

At the repo root:

| Path | Content |
|---|---|
| `pit_universe.py` | lookup helper (`members()`, `history()`, `indices()`) |
| `universe_config.py` | index registry: names, official CSV names, press-release aliases, launch dates |
| `symbol_map.csv` | one row per (ticker, ISIN) trading span of every stock ever in a tracked index |
| `symbol_renames.csv` | dated ticker changes |
| `manual/` | hand-entered, sourced events: image-only press releases, revocations, demerger dummies, SENSEX notices, mergers |
| `build.py` | full rebuild, validation and coverage (needs a local source cache; see Monthly update) |
| `update_monthly.py` | monthly update script |
| `updates/` | monthly update reports |
| `build_report.json` | machine-readable validation report from the latest build |

Official press releases, official constituent files and archived copies of those files are not redistributed in this repository.

## Method and validation

1. **Anchor.** The reconstruction starts from the official constituent lists as of 30 November 2026 (from niftyindices.com; for SENSEX, the BSE list in `manual/sensex_current.csv`).
2. **Change log.** NSE Indices press releases since June 2014 are parsed section by section (index heading, excluded and included tables, per-section effective dates, "also applicable to" lines). Revoked or void announcements are dropped (the February/March 2020 review, void after the COVID deferral; IREDA in March 2024; the REIT/InvIT inclusions in September 2021; IDEA and Central Bank in September 2024). The image-only August 2021 release was read from the page images. A change brought forward by a later release (suspension or merger replacement) is counted once, at its earlier date.
3. **Demergers since April 2023.** The spun-off entity enters at zero price under a DUMMY ticker and is removed after listing (`manual/dummies.csv`). These lines, and the Tata Motors DVR (2016 to August 2024), are flagged `is_extra`, so counts can briefly exceed the nominal size (50, 500 and so on).
4. **Rollback.** Starting from the anchor, events are undone in reverse date order (state before = state after, minus adds, plus removes). Every add must be present afterwards and every remove absent. The current build has no rollback inconsistencies.
5. **Tickers.** Names are canonicalised, date-aware, to today's ticker, then mapped back to the ticker traded on each date in the output.
6. **Validation against archived official lists.** Every archived copy of the official constituent files is compared with the reconstruction: Wayback Machine captures of https://www.niftyindices.com/IndexConstituent/ and the legacy nseindia.com/content/indices files back to 2014. Events from late 2014 are included so that late-2014 captures can confirm the 1 January 2015 state. Results are `MATCH` (exact on the capture date), `MATCH_TIMING` (exact within 3 days of capture, when the file was published just ahead of or after the effective date), `STALE_FILE_MATCH` (the archived file still showed an earlier official list because the website had not refreshed it; it confirms that earlier state), or `DIFF` (unexplained mismatch). This build has no `DIFF` rows.
7. **Count and partition checks.** Counts are checked on every change date against the nominal size where one is defined. Verified count changes include Bank 12 to 14 (31 December 2025), Financial Services 15 to 20 (2 April 2018), IT 20 to 10 (29 May 2015), and Pharma 10 to 20 (30 September 2021). On every change date, Nifty 100 equals Nifty 50 plus Nifty Next 50, and (from 1 April 2016) Nifty 500 equals Nifty 100 plus Midcap 150 plus Smallcap 250, excluding the Tata Motors DVR, which was an additional security in the parent indices only. This build has 0 partition failures.

A month is listed as verified only when exact official matches bracket it (an official list at or before the start of the month and one at or after its end). Other months are listed as gaps in `coverage.md`. Membership in a gap month still comes from the dated official change announcements; nothing is filled in by guesswork. A temporary membership that starts and ends between two archived lists would not be caught by the bracketing test.

### Broad indices (build of 30 November 2026)

| Index | Covered from | to | Start count | Count now | Past events | Upcoming | Archived files | Count check | Gap months |
|---|---|---|---|---|---|---|---|---|---|
| NIFTY 50 | 2015-01-01 | 2026-11-30 | 50 | 50 | 80 | 0 | 33 MATCH, 2 STALE_FILE_MATCH | pass | none |
| S&P BSE SENSEX | 2015-01-01 | 2026-11-30 | 30 | 30 | 60 | 2 | none archived | pass | 2015-01..2026-11 |
| NIFTY BANK | 2015-01-01 | 2026-11-30 | 12 | 14 | 14 | 0 | 15 MATCH, 2 MATCH_TIMING | pass | none |
| NIFTY NEXT 50 | 2015-01-01 | 2026-11-30 | 50 | 50 | 306 | 0 | 15 MATCH | pass | 2015-01..2015-03 |
| NIFTY 100 | 2015-01-01 | 2026-11-30 | 100 | 100 | 278 | 0 | 10 MATCH | pass | 2015-01..2015-03 |
| NIFTY 500 | 2015-01-01 | 2026-11-30 | 500 | 501 | 1471 | 0 | 11 MATCH, 1 STALE_FILE_MATCH | pass | none |
| NIFTY MIDCAP 150 | 2016-04-01 | 2026-11-30 | 150 | 150 | 638 | 0 | 6 MATCH | pass | 2016-04..2019-01 |
| NIFTY SMALLCAP 250 | 2016-04-01 | 2026-11-30 | 250 | 251 | 1381 | 0 | 5 MATCH | pass | 2016-04..2018-03 |
| NIFTY FINANCIAL SERVICES | 2015-01-01 | 2026-11-30 | 15 | 20 | 47 | 0 | 7 MATCH, 1 MATCH_TIMING | pass | none |
| NIFTY IT | 2015-01-01 | 2026-11-30 | 20 | 10 | 40 | 0 | 11 MATCH | pass | none |

SENSEX has two announced changes not yet applied: on 21 December 2026, Trent leaves and Shriram Finance joins.

### Sectoral indices (build of 30 November 2026)

There are no `DIFF` rows. "Count check" is `pass` for Nifty Pharma (fixed size 20 from 30 September 2021) and `n/a` for the other sectoral indices, which have no fixed-count rule; their size moves only via dated press-release events. Full detail is in `sectoral/coverage.md`.

| Index | Covered from | Archived files | Gap months |
|---|---|---|---|
| NIFTY AUTO | 2015-01-01 | 10 MATCH | none |
| NIFTY FMCG | 2015-01-01 | 7 MATCH | none |
| NIFTY MEDIA | 2015-01-01 | 8 MATCH | none |
| NIFTY METAL | 2015-01-01 | 8 MATCH | none |
| NIFTY PHARMA | 2015-01-01 | 7 MATCH | none |
| NIFTY PSU BANK | 2015-01-01 | 7 MATCH | 2015-01..2017-11 |
| NIFTY PRIVATE BANK | 2016-01-05 | 5 MATCH | 2016-01..2017-11 |
| NIFTY REALTY | 2015-01-01 | 9 MATCH | none |
| NIFTY HEALTHCARE | 2020-11-18 | 2 MATCH, 1 STALE_FILE_MATCH | none |
| NIFTY CONSUMER DURABLES | 2020-01-15 | 2 MATCH | 2020-01..2023-08 |
| NIFTY OIL & GAS | 2020-01-15 | 2 MATCH | 2020-01..2023-08 |
| NIFTY FINANCIAL SERVICES 25/50 | 2020-05-20 | 2 MATCH | 2020-05..2023-08 |
| NIFTY FINANCIAL SERVICES EX-BANK | 2022-02-02 | 1 MATCH | 2022-02..2026-03 |
| NIFTY MIDSMALL FINANCIAL SERVICES | 2022-08-03 | 1 STALE_FILE_MATCH | none |
| NIFTY MIDSMALL IT & TELECOM | 2022-08-03 | 1 STALE_FILE_MATCH | none |
| NIFTY MIDSMALL HEALTHCARE | 2022-08-03 | 1 MATCH, 1 STALE_FILE_MATCH | none |
| NIFTY500 HEALTHCARE | 2025-06-25 | 1 STALE_FILE_MATCH | none |
| NIFTY CEMENT | 2026-02-16 | none archived | 2026-02..2026-11 |
| NIFTY CHEMICALS | 2025-03-11 | 2 MATCH | 2025-03 |
| NIFTY REITS & REALTY | 2026-03-02 | none archived | 2026-03..2026-11 |
| NIFTY CAPITAL GOODS | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY COMMERCIAL & TRANSPORT SERVICES | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY CONSTRUCTION | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY CONSUMER SERVICES | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY HOSPITALS | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY HOUSING FINANCE | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY INSURANCE | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY NBFC | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY POWER | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY RETAIL | 2026-06-15 | none archived | 2026-06..2026-11 |
| NIFTY TELECOMMUNICATIONS | 2026-06-15 | none archived | 2026-06..2026-11 |

The eleven sectoral indices launched on 15 June 2026 (and Cement and REITs & Realty, launched earlier in 2026) have no archived official lists yet. Their short histories come from the 30 November 2026 official list and the press releases since launch.

## Coverage gaps

These months have no archived official list on both sides, so membership comes only from the official change announcements:

- SENSEX, every month from January 2015 through November 2026 (no archived official SENSEX constituent files were found, so SENSEX is count-checked at 30 but not snapshot-verified).
- Nifty Next 50 and Nifty 100, January to March 2015.
- Nifty Midcap 150, April 2016 to January 2019.
- Nifty Smallcap 250, April 2016 to March 2018.
- Early years of some sectoral indices, as in the table above (PSU Bank through November 2017, Private Bank through November 2017, Consumer Durables, Oil & Gas and Financial Services 25/50 through August 2023, Financial Services Ex-Bank through March 2026, Chemicals in March 2025).
- The 2026 sectoral launches, from launch through November 2026.

## Monthly update

`members()` and `history()` work from the published change logs, snapshots and spells. They do not need the source cache.

A full rebuild (`python build.py --as-of YYYY-MM-DD`) and the monthly updater (`python update_monthly.py`) need a local `raw/` cache of official press releases, official constituent files, Wayback captures and NSE reference files. That cache is not in this repository, because the underlying exchange files are not redistributed here. The first run of the updater does not download the historical archive; it only fetches new official lists and new press releases into `raw/` when that cache is already in place.

When you do have the cache, run on the 1st to 3rd of each month, from the repo root:

```
python update_monthly.py
```

It refreshes press releases and official lists, checks the sectoral page for new indices, checks last month's official list plus the logged changes against today's official lists, applies due SENSEX events, rebuilds and validates. It writes `updates/YYYY-MM.md` and exits 1 on any mismatch or item that needs a manual fix; the fix is described in the report. Use `--as-of YYYY-MM-DD` to set the date and `--offline` to skip downloads.

SENSEX updates are applied from `manual/sensex_events.csv` and should be confirmed against BSE notices, then logged by hand if a new change appears. New or upcoming SENSEX changes belong in that file, with their source.

Downloading new press releases also needs `curl`, `pdftotext` (Poppler) and, for image-only releases, `pdftoppm` and Tesseract.

## Sources

1. NSE Indices press releases, https://www.niftyindices.com/press-release (PDF files at https://www.niftyindices.com/Press_Release/), and official constituent lists at https://www.niftyindices.com/IndexConstituent/.
2. The NSE Indices sectoral index directory, https://www.niftyindices.com/indices/equity/sectoral-indices.
3. BSE and Asia Index notices for SENSEX, from https://www.bseindices.com/ and BSE media releases at https://www.bseindia.com/. A few early SENSEX rows rely on secondary sources (Wikipedia, Moneycontrol); this is noted per row in `broad/changes/SENSEX.csv`.
4. NSE bhavcopy data (August 2014 onward) for ticker and ISIN continuity, plus NSE symbol-change, equity-list and delisted reference files.
5. Wayback Machine captures of the official constituent lists, used only for cross-checks.

## Disclaimer

This dataset and the accompanying code are provided as is, under the MIT License. They are an independent reconstruction for research and backtesting. They are not official index data from NSE Indices Limited, NSE, BSE Limited or Asia Index, and they may contain errors or omissions. They are not a recommendation to buy, sell or hold any security, and they are not investment, tax or legal advice. Index names and trademarks remain the property of their owners.
