# Coverage - broad indices

Built 2026-12-02 (IST), anchored on official constituent lists as of 2026-12-02.

A month is **verified** when the reconstruction exactly reproduces an official constituent file dated at or before the start of the month AND one dated at or after its end (the rollback between two exact matches passed through that month with no inconsistencies and exact counts). Today's official list is always one such point. Months outside such brackets are listed as **gaps**: membership there comes from the dated press-release change log only (no archived official list to confirm it). A temporary membership that starts and ends between two archived lists would not be caught by this test.

Validation results per archived file: MATCH (exact on capture date), MATCH_TIMING (exact within +/-3 days of capture: file published ahead of / after the effective date), STALE_FILE_MATCH (the archived file equals an earlier reconstructed state exactly, i.e. the website had not refreshed that file; it confirms that earlier state), DIFF (unexplained mismatch).

| Index | Covered from | to | Start count | Count now | Change events (past) | Upcoming | Archived files: result | Count check | Gap months |
|---|---|---|---|---|---|---|---|---|---|
| NIFTY 50 | 2015-01-01 | 2026-12-02 | 50 | 50 | 80 | 0 | 33 MATCH, 2 STALE_FILE_MATCH | pass | none |
| S&P BSE SENSEX / BSE SENSEX | 2015-01-01 | 2026-12-02 | 30 | 30 | 60 | 2 | none archived | pass | 2015-01..2026-12 |
| NIFTY BANK | 2015-01-01 | 2026-12-02 | 12 | 14 | 14 | 0 | 15 MATCH, 2 MATCH_TIMING | pass | none |
| NIFTY NEXT 50 | 2015-01-01 | 2026-12-02 | 50 | 50 | 306 | 0 | 15 MATCH | pass | 2015-01..2015-03 |
| NIFTY 100 | 2015-01-01 | 2026-12-02 | 100 | 100 | 278 | 0 | 10 MATCH | pass | 2015-01..2015-03 |
| NIFTY 500 | 2015-01-01 | 2026-12-02 | 500 | 501 | 1471 | 0 | 11 MATCH, 1 STALE_FILE_MATCH | pass | none |
| NIFTY MIDCAP 150 | 2016-04-01 | 2026-12-02 | 150 | 150 | 638 | 0 | 6 MATCH | pass | 2016-04..2019-01 |
| NIFTY SMALLCAP 250 | 2016-04-01 | 2026-12-02 | 250 | 251 | 1381 | 0 | 5 MATCH | pass | 2016-04..2018-03 |
| NIFTY FINANCIAL SERVICES | 2015-01-01 | 2026-12-02 | 15 | 20 | 47 | 0 | 7 MATCH, 1 MATCH_TIMING | pass | none |
| NIFTY IT | 2015-01-01 | 2026-12-02 | 20 | 10 | 40 | 0 | 11 MATCH | pass | none |

Partition checks (Nifty 100 = Nifty 50 + Nifty Next 50 on every change date since 2015; Nifty 500 = Nifty 100 + Midcap 150 + Smallcap 250 since 1 Apr 2016, excluding the Tata Motors DVR which was an additional security in parent indices only): 0 failures (details in validation/partition_checks.csv).

---

## NIFTY 50 (`NIFTY50`)

- Anchor: `raw/current/NIFTY50_2026-12-02.csv` (50 lines).
- Exact-match points: 2014-07-09, 2014-08-04, 2014-11-05, 2015-01-18, 2015-03-25, 2015-05-19, 2015-09-28, 2015-10-01, 2016-01-16, 2016-03-04, 2016-03-10, 2017-10-16, 2017-10-17, 2017-10-25, 2018-01-28, 2018-03-29, 2018-05-30, 2018-07-30, 2018-09-29, 2018-10-28, 2019-02-01, 2019-12-18, 2020-09-11, 2020-11-08, 2021-06-16, 2021-09-03, 2022-07-28, 2023-01-26, 2024-02-06, 2024-05-24, 2024-07-01, 2024-11-10, 2024-12-03, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 50; 2016-04-01: 51 (1 extra); 2017-09-29: 50; 2023-07-20: 51 (1 extra); 2023-09-07: 50; 2025-01-06: 51 (1 extra); 2025-02-10: 50; 2025-10-14: 51 (1 extra); 2025-11-17: 50; 2025-12-05: 51 (1 extra); 2026-02-24: 50
- Archived file captured 2017-03-16 still showed the list in force from 2015-09-28 (file not refreshed by the website); counted as confirming that state.
- Archived file captured 2018-12-15 still showed the list in force from 2015-09-28 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## S&P BSE SENSEX / BSE SENSEX (`SENSEX`)

- Source: BSE / Asia Index notices (bseindices.com, bseindia.com media releases); a few early events are taken from secondary sources (noted per row in changes/SENSEX.csv). No archived official SENSEX constituent files exist, so SENSEX is count-checked (30 + demerger dummies + DVR) but not snapshot-verified; all months before the anchor are therefore listed as gaps.
- Anchor: `manual/sensex_current.csv` (30 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 30; 2017-06-19: 31 (1 extra); 2019-12-23: 30; 2023-07-20: 31 (1 extra); 2023-09-01: 30; 2025-01-06: 31 (1 extra); 2025-02-05: 30; 2025-10-14: 31 (1 extra); 2025-11-17: 30; 2025-12-05: 31 (1 extra); 2026-02-24: 30
- Announced, not yet effective (not applied): 2026-12-21 add SHRIRAMFIN; 2026-12-21 remove TRENT
- Gap months: 2015-01..2026-12

## NIFTY BANK (`NIFTYBANK`)

- Anchor: `raw/current/NIFTYBANK_2026-12-02.csv` (14 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-10-22, 2018-02-13, 2018-02-14, 2018-03-02, 2018-05-19, 2018-07-19, 2018-09-18, 2018-10-04, 2018-10-09, 2018-11-17, 2023-08-12, 2023-08-13, 2024-09-28, 2025-07-31, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 12; 2025-12-31: 14
- Gap months: none

## NIFTY NEXT 50 (`NIFTYNEXT50`)

- Anchor: `raw/current/NIFTYNEXT50_2026-12-02.csv` (50 lines).
- Exact-match points: 2015-03-17, 2015-11-19, 2016-03-04, 2018-02-28, 2018-05-01, 2018-07-03, 2018-07-04, 2018-09-08, 2019-02-02, 2021-11-14, 2023-08-13, 2025-01-19, 2025-07-15, 2025-09-15, 2025-10-23, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 50; 2025-04-07: 51 (1 extra); 2025-06-27: 50; 2026-04-30: 54 (4 extra); 2026-06-19: 52 (2 extra); 2026-06-23: 51 (1 extra); 2026-06-24: 50
- Gap months: 2015-01..2015-03

## NIFTY 100 (`NIFTY100`)

- Anchor: `raw/current/NIFTY100_2026-12-02.csv` (100 lines).
- Exact-match points: 2015-03-17, 2017-11-02, 2018-06-03, 2018-08-03, 2018-10-09, 2018-12-10, 2019-02-01, 2019-05-17, 2023-08-03, 2023-08-08, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 100; 2016-04-01: 101 (1 extra); 2020-06-26: 100; 2023-07-20: 101 (1 extra); 2023-09-07: 100; 2023-09-29: 101 (1 extra); 2024-08-30: 100; 2025-01-06: 101 (1 extra); 2025-02-10: 100; 2025-04-07: 101 (1 extra); 2025-06-27: 100; 2025-10-14: 101 (1 extra); 2025-11-17: 100; 2025-12-05: 101 (1 extra); 2026-02-24: 100; 2026-04-30: 104 (4 extra); 2026-06-19: 102 (2 extra); 2026-06-23: 101 (1 extra); 2026-06-24: 100
- Gap months: 2015-01..2015-03

## NIFTY 500 (`NIFTY500`)

- Anchor: `raw/current/NIFTY500_2026-12-02.csv` (501 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2018-10-04, 2019-02-01, 2020-06-26, 2022-10-09, 2024-02-08, 2025-06-16, 2025-08-16, 2025-08-21, 2026-01-07, 2026-05-02, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 500; 2016-04-01: 501 (1 extra); 2023-07-20: 502 (2 extra); 2023-09-07: 501 (1 extra); 2024-06-13: 502 (2 extra); 2024-07-11: 503 (3 extra); 2024-08-30: 502 (2 extra); 2024-09-17: 501 (1 extra); 2024-09-23: 500; 2025-01-06: 501 (1 extra); 2025-02-10: 500; 2025-04-07: 501 (1 extra); 2025-05-14: 502 (2 extra); 2025-05-22: 503 (3 extra); 2025-06-27: 501 (1 extra); 2025-07-10: 500; 2025-07-18: 501 (1 extra); 2025-10-14: 502 (2 extra); 2025-10-15: 503 (3 extra); 2025-11-17: 502 (2 extra); 2025-11-28: 501 (1 extra); 2025-12-05: 502 (2 extra); 2025-12-15: 501 (1 extra); 2026-02-24: 500; 2026-04-30: 504 (4 extra); 2026-06-19: 502 (2 extra); 2026-06-23: 501 (1 extra); 2026-06-24: 500; 2026-09-07: 501 (1 extra)
- Archived file captured 2020-07-25 still showed the list in force from 2020-06-26 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## NIFTY MIDCAP 150 (`NIFTYMIDCAP150`)

- Launched after 1 Jan 2015: history starts at launch, 2016-04-01 (source: ind_prs22022016_1.pdf (new broad structure, live from 1 Apr 2016)).
- Anchor: `raw/current/NIFTYMIDCAP150_2026-12-02.csv` (150 lines).
- Exact-match points: 2019-02-01, 2023-08-03, 2023-08-08, 2023-08-12, 2026-09-15, 2026-10-25, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2016-04-01: 150; 2025-05-22: 151 (1 extra); 2025-06-27: 150
- Gap months: 2016-04..2019-01

## NIFTY SMALLCAP 250 (`NIFTYSMALLCAP250`)

- Launched after 1 Jan 2015: history starts at launch, 2016-04-01 (source: ind_prs22022016_1.pdf (new broad structure, live from 1 Apr 2016)).
- Anchor: `raw/current/NIFTYSMALLCAP250_2026-12-02.csv` (251 lines).
- Exact-match points: 2018-03-09, 2019-02-02, 2024-07-08, 2026-09-08, 2026-10-12, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2016-04-01: 250; 2024-06-13: 251 (1 extra); 2024-07-11: 252 (2 extra); 2024-09-17: 251 (1 extra); 2024-09-23: 250; 2025-05-14: 251 (1 extra); 2025-07-10: 250; 2025-07-18: 251 (1 extra); 2025-10-15: 252 (2 extra); 2025-11-28: 251 (1 extra); 2025-12-15: 250; 2026-09-07: 251 (1 extra)
- Gap months: 2016-04..2018-03

## NIFTY FINANCIAL SERVICES (`NIFTYFINSERV`)

- Anchor: `raw/current/NIFTYFINSERV_2026-12-02.csv` (20 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-11-13, 2018-01-29, 2018-04-28, 2019-02-02, 2019-04-23, 2023-07-31, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 15; 2018-04-02: 20
- Gap months: none

## NIFTY IT (`NIFTYIT`)

- Anchor: `raw/current/NIFTYIT_2026-12-02.csv` (10 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-10-22, 2018-03-09, 2018-07-18, 2018-09-17, 2018-11-17, 2019-02-01, 2023-08-12, 2025-11-28, 2026-09-04, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 20; 2015-05-29: 10
- Gap months: none
