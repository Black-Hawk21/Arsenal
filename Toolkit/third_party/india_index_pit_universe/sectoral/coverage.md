# Coverage - sectoral indices

Built 2026-12-02 (IST), anchored on official constituent lists as of 2026-12-02.

A month is **verified** when the reconstruction exactly reproduces an official constituent file dated at or before the start of the month AND one dated at or after its end (the rollback between two exact matches passed through that month with no inconsistencies and exact counts). Today's official list is always one such point. Months outside such brackets are listed as **gaps**: membership there comes from the dated press-release change log only (no archived official list to confirm it). A temporary membership that starts and ends between two archived lists would not be caught by this test.

Validation results per archived file: MATCH (exact on capture date), MATCH_TIMING (exact within +/-3 days of capture: file published ahead of / after the effective date), STALE_FILE_MATCH (the archived file equals an earlier reconstructed state exactly, i.e. the website had not refreshed that file; it confirms that earlier state), DIFF (unexplained mismatch).

| Index | Covered from | to | Start count | Count now | Change events (past) | Upcoming | Archived files: result | Count check | Gap months |
|---|---|---|---|---|---|---|---|---|---|
| NIFTY AUTO | 2015-01-01 | 2026-12-02 | 15 | 15 | 30 | 0 | 10 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY FMCG | 2015-01-01 | 2026-12-02 | 15 | 15 | 22 | 0 | 7 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY MEDIA | 2015-01-01 | 2026-12-02 | 11 | 10 | 63 | 0 | 8 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY METAL | 2015-01-01 | 2026-12-02 | 15 | 15 | 52 | 0 | 8 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY PHARMA | 2015-01-01 | 2026-12-02 | 10 | 20 | 34 | 0 | 7 MATCH | pass | none |
| NIFTY PSU BANK | 2015-01-01 | 2026-12-02 | 12 | 12 | 20 | 0 | 7 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2015-01..2017-11 |
| NIFTY PRIVATE BANK | 2016-01-05 | 2026-12-02 | 10 | 10 | 20 | 0 | 5 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2016-01..2017-11 |
| NIFTY REALTY | 2015-01-01 | 2026-12-02 | 10 | 10 | 28 | 0 | 9 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY HEALTHCARE | 2020-11-18 | 2026-12-02 | 20 | 20 | 28 | 0 | 2 MATCH, 1 STALE_FILE_MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY CONSUMER DURABLES | 2020-01-15 | 2026-12-02 | 15 | 14 | 19 | 0 | 2 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2020-01..2023-08 |
| NIFTY OIL & GAS | 2020-01-15 | 2026-12-02 | 15 | 15 | 12 | 0 | 2 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2020-01..2023-08 |
| NIFTY FINANCIAL SERVICES 25/50 | 2020-05-20 | 2026-12-02 | 20 | 20 | 22 | 0 | 2 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2020-05..2023-08 |
| NIFTY FINANCIAL SERVICES EX-BANK | 2022-02-02 | 2026-12-02 | 30 | 30 | 40 | 0 | 1 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2022-02..2026-03 |
| NIFTY MIDSMALL FINANCIAL SERVICES | 2022-08-03 | 2026-12-02 | 30 | 30 | 58 | 0 | 1 STALE_FILE_MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY MIDSMALL IT & TELECOM | 2022-08-03 | 2026-12-02 | 20 | 20 | 26 | 0 | 1 STALE_FILE_MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY MIDSMALL HEALTHCARE | 2022-08-03 | 2026-12-02 | 30 | 30 | 38 | 0 | 1 MATCH, 1 STALE_FILE_MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY500 HEALTHCARE | 2025-06-25 | 2026-12-02 | 48 | 44 | 18 | 0 | 1 STALE_FILE_MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | none |
| NIFTY CAPITAL GOODS | 2026-06-15 | 2026-12-02 | 50 | 50 | 4 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY CEMENT | 2026-02-16 | 2026-12-02 | 16 | 12 | 4 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-02..2026-12 |
| NIFTY CHEMICALS | 2025-03-11 | 2026-12-02 | 20 | 20 | 6 | 0 | 2 MATCH | n/a (no fixed-count rule; count moves only via dated PR events) | 2025-03 |
| NIFTY COMMERCIAL & TRANSPORT SERVICES | 2026-06-15 | 2026-12-02 | 26 | 25 | 11 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY CONSTRUCTION | 2026-06-15 | 2026-12-02 | 23 | 23 | 2 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY CONSUMER SERVICES | 2026-06-15 | 2026-12-02 | 46 | 43 | 3 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY HOSPITALS | 2026-06-15 | 2026-12-02 | 13 | 11 | 2 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY HOUSING FINANCE | 2026-06-15 | 2026-12-02 | 10 | 10 | 0 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY INSURANCE | 2026-06-15 | 2026-12-02 | 12 | 11 | 1 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY NBFC | 2026-06-15 | 2026-12-02 | 19 | 21 | 2 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY POWER | 2026-06-15 | 2026-12-02 | 21 | 23 | 2 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY REITS & REALTY | 2026-03-02 | 2026-12-02 | 15 | 15 | 2 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-03..2026-12 |
| NIFTY RETAIL | 2026-06-15 | 2026-12-02 | 26 | 24 | 2 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |
| NIFTY TELECOMMUNICATIONS | 2026-06-15 | 2026-12-02 | 13 | 12 | 1 | 0 | none archived | n/a (no fixed-count rule; count moves only via dated PR events) | 2026-06..2026-12 |

Nifty Bank, Nifty Financial Services and Nifty IT are also listed on the NSE sectoral page; they are maintained once, under `broad/`.

---

## NIFTY AUTO (`NIFTYAUTO`)

- Anchor: `raw/current/NIFTYAUTO_2026-12-02.csv` (15 lines).
- Exact-match points: 2014-07-09, 2018-01-28, 2018-01-29, 2018-04-01, 2018-06-02, 2018-06-03, 2018-08-03, 2018-10-03, 2023-08-13, 2024-05-24, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 15; 2016-04-01: 16 (1 extra); 2019-03-29: 15; 2024-03-28: 16 (1 extra); 2024-08-30: 15; 2025-10-14: 16 (1 extra); 2025-11-17: 15
- Gap months: none

## NIFTY FMCG (`NIFTYFMCG`)

- Anchor: `raw/current/NIFTYFMCG_2026-12-02.csv` (15 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-11-13, 2018-03-02, 2018-10-07, 2019-02-01, 2023-08-13, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 15; 2025-01-06: 16 (1 extra); 2025-02-10: 15; 2025-12-05: 16 (1 extra); 2026-02-24: 15
- Gap months: none

## NIFTY MEDIA (`NIFTYMEDIA`)

- Anchor: `raw/current/NIFTYMEDIA_2026-12-02.csv` (10 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-11-13, 2018-04-28, 2018-09-03, 2018-11-03, 2019-02-02, 2023-08-11, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 11; 2016-04-01: 15; 2019-12-27: 14; 2020-06-26: 10
- Gap months: none

## NIFTY METAL (`NIFTYMETAL`)

- Anchor: `raw/current/NIFTYMETAL_2026-12-02.csv` (15 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-10-26, 2018-02-15, 2019-01-11, 2023-08-11, 2023-08-13, 2026-03-12, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 15; 2015-03-27: 14; 2015-09-28: 13; 2016-04-01: 15; 2026-04-30: 19 (4 extra); 2026-06-19: 17 (2 extra); 2026-06-23: 16 (1 extra); 2026-06-24: 15
- Gap months: none

## NIFTY PHARMA (`NIFTYPHARMA`)

- Anchor: `raw/current/NIFTYPHARMA_2026-12-02.csv` (20 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2018-02-15, 2018-04-28, 2018-07-23, 2018-09-22, 2023-08-13, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 10; 2021-09-30: 20; 2024-06-13: 21 (1 extra); 2024-09-23: 20
- Gap months: none

## NIFTY PSU BANK (`NIFTYPSUBANK`)

- Anchor: `raw/current/NIFTYPSUBANK_2026-12-02.csv` (12 lines).
- Exact-match points: 2017-11-13, 2018-02-13, 2018-02-14, 2019-02-02, 2019-03-12, 2023-08-09, 2023-08-12, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 12; 2016-09-30: 11; 2017-09-29: 12; 2019-12-27: 13; 2020-06-26: 12; 2021-03-31: 13; 2022-03-31: 12
- Gap months: 2015-01..2017-11

## NIFTY PRIVATE BANK (`NIFTYPVTBANK`)

- Launched after 1 Jan 2015: history starts at launch, 2016-01-05 (source: ind_prs05012016.pdf).
- Anchor: `raw/current/NIFTYPVTBANK_2026-12-02.csv` (10 lines).
- Exact-match points: 2017-11-13, 2018-02-15, 2018-09-03, 2019-02-02, 2023-08-09, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2016-01-05: 10
- Gap months: 2016-01..2017-11

## NIFTY REALTY (`NIFTYREALTY`)

- Anchor: `raw/current/NIFTYREALTY_2026-12-02.csv` (10 lines).
- Exact-match points: 2014-07-09, 2015-03-25, 2017-11-13, 2018-09-04, 2019-02-01, 2019-03-26, 2023-08-11, 2023-08-12, 2024-04-14, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2015-01-01: 10; 2025-05-14: 11 (1 extra); 2025-07-10: 10
- Gap months: none

## NIFTY HEALTHCARE (`NIFTYHEALTHCARE`)

- Launched after 1 Jan 2015: history starts at launch, 2020-11-18 (source: ind_prs18112020_1.pdf).
- Anchor: `raw/current/NIFTYHEALTHCARE_2026-12-02.csv` (20 lines).
- Exact-match points: 2020-11-18, 2023-08-13, 2025-01-05, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2020-11-18: 20
- Archived file captured 2021-05-25 still showed the list in force from 2020-11-18 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## NIFTY CONSUMER DURABLES (`NIFTYCONSRDURBL`)

- Launched after 1 Jan 2015: history starts at launch, 2020-01-15 (source: ind_prs15012020.pdf).
- Anchor: `raw/current/NIFTYCONSRDURBL_2026-12-02.csv` (14 lines).
- Exact-match points: 2023-08-10, 2025-02-18, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2020-01-15: 15; 2026-03-30: 13; 2026-09-30: 14
- Gap months: 2020-01..2023-08

## NIFTY OIL & GAS (`NIFTYOILGAS`)

- Launched after 1 Jan 2015: history starts at launch, 2020-01-15 (source: ind_prs15012020.pdf).
- Anchor: `raw/current/NIFTYOILGAS_2026-12-02.csv` (15 lines).
- Exact-match points: 2023-08-09, 2025-04-07, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2020-01-15: 15; 2023-07-20: 16 (1 extra); 2023-09-07: 15
- Gap months: 2020-01..2023-08

## NIFTY FINANCIAL SERVICES 25/50 (`NIFTYFINSRV2550`)

- Launched after 1 Jan 2015: history starts at launch, 2020-05-20 (source: ind_prs20052020.pdf).
- Anchor: `raw/current/NIFTYFINSRV2550_2026-12-02.csv` (20 lines).
- Exact-match points: 2023-08-12, 2025-02-20, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2020-05-20: 20
- Gap months: 2020-05..2023-08

## NIFTY FINANCIAL SERVICES EX-BANK (`NIFTYFINEXBANK`)

- Launched after 1 Jan 2015: history starts at launch, 2022-02-02 (source: ind_prs02022022.pdf).
- Anchor: `raw/current/NIFTYFINEXBANK_2026-12-02.csv` (30 lines).
- Exact-match points: 2026-03-11, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2022-02-02: 30
- Gap months: 2022-02..2026-03

## NIFTY MIDSMALL FINANCIAL SERVICES (`NIFTYMSFINSERV`)

- Launched after 1 Jan 2015: history starts at launch, 2022-08-03 (source: ind_prs03082022.pdf).
- Anchor: `raw/current/NIFTYMSFINSERV_2026-12-02.csv` (30 lines).
- Exact-match points: 2022-08-03, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2022-08-03: 30
- Archived file captured 2023-08-12 still showed the list in force from 2022-08-03 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## NIFTY MIDSMALL IT & TELECOM (`NIFTYMSITTELE`)

- Launched after 1 Jan 2015: history starts at launch, 2022-08-03 (source: ind_prs03082022.pdf).
- Anchor: `raw/current/NIFTYMSITTELE_2026-12-02.csv` (20 lines).
- Exact-match points: 2022-08-03, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2022-08-03: 20
- Archived file captured 2023-08-10 still showed the list in force from 2022-08-03 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## NIFTY MIDSMALL HEALTHCARE (`NIFTYMSHEALTH`)

- Launched after 1 Jan 2015: history starts at launch, 2022-08-03 (source: ind_prs03082022.pdf).
- Anchor: `raw/current/NIFTYMSHEALTH_2026-12-02.csv` (30 lines).
- Exact-match points: 2022-08-03, 2026-05-05, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2022-08-03: 30; 2024-06-13: 31 (1 extra); 2024-09-23: 30
- Archived file captured 2023-08-11 still showed the list in force from 2022-08-03 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## NIFTY500 HEALTHCARE (`NIFTY500HEALTH`)

- Launched after 1 Jan 2015: history starts at launch, 2025-06-25 (source: ind_prs25062025.pdf).
- Anchor: `raw/current/NIFTY500HEALTH_2026-12-02.csv` (44 lines).
- Exact-match points: 2025-06-25, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2025-06-25: 48; 2025-09-30: 50; 2026-03-30: 49; 2026-07-17: 48; 2026-09-30: 44
- Archived file captured 2026-03-11 still showed the list in force from 2025-06-25 (file not refreshed by the website); counted as confirming that state.
- Gap months: none

## NIFTY CAPITAL GOODS (`NIFTYCAPGOODS`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYCAPGOODS_2026-12-02.csv` (50 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 50
- Gap months: 2026-06..2026-12

## NIFTY CEMENT (`NIFTYCEMENT`)

- Launched after 1 Jan 2015: history starts at launch, 2026-02-16 (source: ind_prs16022026_1.pdf).
- Anchor: `raw/current/NIFTYCEMENT_2026-12-02.csv` (12 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-02-16: 16; 2026-09-30: 12
- Gap months: 2026-02..2026-12

## NIFTY CHEMICALS (`NIFTYCHEMICALS`)

- Launched after 1 Jan 2015: history starts at launch, 2025-03-11 (source: ind_prs11032025.pdf).
- Anchor: `raw/current/NIFTYCHEMICALS_2026-12-02.csv` (20 lines).
- Exact-match points: 2025-03-17, 2025-03-22, 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2025-03-11: 20
- Gap months: 2025-03

## NIFTY COMMERCIAL & TRANSPORT SERVICES (`NIFTYCOMMTRANS`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYCOMMTRANS_2026-12-02.csv` (25 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 26; 2026-07-31: 27 (1 extra); 2026-09-30: 25 (1 extra)
- Gap months: 2026-06..2026-12

## NIFTY CONSTRUCTION (`NIFTYCONSTRUCT`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYCONSTRUCT_2026-12-02.csv` (23 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 23
- Gap months: 2026-06..2026-12

## NIFTY CONSUMER SERVICES (`NIFTYCONSSERV`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYCONSSERV_2026-12-02.csv` (43 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 46; 2026-09-30: 43
- Gap months: 2026-06..2026-12

## NIFTY HOSPITALS (`NIFTYHOSPITALS`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYHOSPITALS_2026-12-02.csv` (11 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 13; 2026-09-30: 11
- Gap months: 2026-06..2026-12

## NIFTY HOUSING FINANCE (`NIFTYHOUSINGFIN`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYHOUSINGFIN_2026-12-02.csv` (10 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 10
- Gap months: 2026-06..2026-12

## NIFTY INSURANCE (`NIFTYINSURANCE`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYINSURANCE_2026-12-02.csv` (11 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 12; 2026-09-30: 11
- Gap months: 2026-06..2026-12

## NIFTY NBFC (`NIFTYNBFC`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYNBFC_2026-12-02.csv` (21 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 19; 2026-09-30: 21
- Gap months: 2026-06..2026-12

## NIFTY POWER (`NIFTYPOWER`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYPOWER_2026-12-02.csv` (23 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 21; 2026-09-30: 23
- Gap months: 2026-06..2026-12

## NIFTY REITS & REALTY (`NIFTYREITSREALTY`)

- Launched after 1 Jan 2015: history starts at launch, 2026-03-02 (source: ind_prs02032026.pdf).
- Anchor: `raw/current/NIFTYREITSREALTY_2026-12-02.csv` (15 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-03-02: 15
- Gap months: 2026-03..2026-12

## NIFTY RETAIL (`NIFTYRETAIL`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYRETAIL_2026-12-02.csv` (24 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 26; 2026-09-30: 24
- Gap months: 2026-06..2026-12

## NIFTY TELECOMMUNICATIONS (`NIFTYTELECOM`)

- Launched after 1 Jan 2015: history starts at launch, 2026-06-15 (source: ind_prs15062026.pdf (11 sectoral indices)).
- Anchor: `raw/current/NIFTYTELECOM_2026-12-02.csv` (12 lines).
- Exact-match points: 2026-12-02
- Count history (date: members, of which extra dummy/DVR lines): 2026-06-15: 13; 2026-09-30: 12
- Gap months: 2026-06..2026-12
