# Arsenal toolkit, first build (21 Dec 2026)

Tools for the six-month roadmap (monthly NSE stock momentum, traded by hand), built from
the papers that were in the repo on 21 Dec 2026. What was copied, what was built and what
still waits for a paper is in **TOOLS_STATUS.md**.

Built without you watching, so every choice I made is written down here; change any of
them.

## Quick start

```bash
pip install -r requirements.txt
python -m pytest -q                       # 50 tests: costs, backtester, cheat detectors, data
python scripts/make_order_list.py --date 2022-12-30 --cash 25000   # practice session
```

Reports already generated (open the README.md in each folder):

* `reports/data_checks/`: data quality, Cont's stylized facts, spreads, split repairs
* `reports/momentum_insample/`: momentum vs roadmap phase 3 tests, in-sample only

## What is in the box

| Folder | What |
|---|---|
| `data/arsenal.db` | SQLite: 2,812 NSE equities (143 no longer trading) + 169 indices, daily from 1995 to 18 Dec 2026, 8.2 million rows. Split/bonus-adjusted prices, raw and adjusted volume, dividends, corporate actions, a log of every repair |
| `data/raw/eod2_delisted/` | 252 stock files EOD2 deleted after delisting, recovered from git history |
| `data/trial_log.db` | Every backtest run so far (14) and every read of the hold-out (4, all data-quality checks) |
| `arsenal/data/` | store, corporate actions, split repair, data checks, universe, liquidity |
| `arsenal/costs.py` | Zerodha and Groww delivery charges, matches the roadmap's table to the rupee |
| `arsenal/backtest/` | draft engine, hold-out lock, trial log, phase 3 validation harness |
| `arsenal/stats/` | metrics, bootstrap, Sharpe significance (PSR/DSR/PBO via pypbo) |
| `arsenal/strategy/momentum.py` | the roadmap's momentum rules, NSE-style score |
| `arsenal/trading/` | buy/sell list, the roadmap's limits table as code, trade record |
| `scripts/` | build_db, run_data_checks, run_momentum_insample, make_order_list, recover_delisted.sh, fetch_on_laptop |
| `third_party/` | copied as-is with licences: EOD2 (GPL-3), eod2_utils corporate actions (GPL-3), pypbo (AGPL-3), marketcalls india-index-pit-universe (MIT). bidask, arch and statsmodels come from PyPI |

## Choices I made for you (change them in one place)

* **Hold-out starts 1 Jan 2023** (`arsenal/config.py`): four years, the roadmap's 3-4.
  Loaders refuse later dates unless you give a reason, and every unlock is logged. The
  hold-out has NOT been used for any strategy result.
* **Universe**: each month-end, the 200 main-board stocks with the highest median daily
  traded value over the previous 126 sessions (needs 100+ trading days; BZ series out).
* **Backtester defaults**: Rs 25,000, Zerodha, 0.10% slippage per side, decide at close,
  trade next open, dividends paid in cash, a stock that stops trading while held is sold
  at its last price minus 30% (Shumway 1997's average delisting return).
* **No trims**: for momentum, `trade_band=1.0`: a stock you keep is never trimmed or
  topped up (roadmap: "buy equal amounts", "sell only when a stock has fallen well down").
* **Costs**: today's charges applied to all history (what you will pay, not what was paid).

## Things I found that change the plan

1. **EOD2 never adjusted many pre-2011 splits.** ITC falls 93% on 21 Sep 2005 in the raw
   data (its 10:1 split plus 1:2 bonus). I repaired 128 such events automatically (124
   before 2011), each one logged in the `repairs` table with the evidence (price ratio, volume
   jump, no scheme or rights issue nearby). 491 smaller or ambiguous cases are flagged, not
   changed: `reports/data_checks/split_repair_candidates.csv`. Most flags in large caps are
   real crashes (Infosys 2013, IndusInd March 2020), so leave them unless one looks wrong.
2. **EOD2 adjusts prices but not volume** for splits, so turnover before a split was
   understated. `adj_volume` and `traded_value` fix that; the universe uses them.
3. **Demergers and rights issues are not adjusted** (85 and 43 days with 20%+ moves, e.g.
   Vedanta 30 Apr 2026). These are fake losses on those days. Listed in
   `jumps_over_20pct.csv`.
4. **Survivorship is only partly fixed.** eod2_data's history starts in May 2023, so only
   stocks delisted from about mid-2022 are recovered. Everything delisted from 1995 to
   2021 is missing. In-sample results (2006-2022) are therefore biased upward. The
   hold-out years are close to survivorship-free.
5. **The roadmap's "Sharpe 0.5 needs 16 years, 1.0 needs about four"** uses the simple
   standard error. Lo (2002)'s IID formula gives about 18 and 6 years. Paper 025 will settle it.
6. **"Stop at 1.5x the worst backtest fall" breaks** when 2008 is in the sample: the
   momentum backtest's worst fall is 74%, so 1.5x is 110%. The report gives a usable
   alternative from the same data (bootstrap worst fall within a year: 95th percentile 46%).
7. **Daily-bar spread estimators cannot measure large-cap spreads stock by stock**
   (signed EDGE estimates are negative for 42% of the top 200). The group mean is about
   0.08-0.13%; the backtest's 0.10% per side is deliberately above half of that.
8. **Churn is the killer on a small account.** Random picks with a fresh draw each month
   lose about 23% a year to costs at Rs 25,000; without costs they match the universe
   average (the roadmap's phase 2 test passes).

## Momentum, in-sample only (2006-2022, survivorship-biased, hold-out untouched)

Roadmap rules as written: top 10 by NSE-style score, equal amounts, monthly check, sell
below rank 30, Rs 25,000, all charges.

* CAGR 25.3%, Sharpe 0.97 (90% bootstrap band 0.53-1.45), worst fall -74% (2008).
* Top-200 equal weight, no costs: CAGR 10.1%.
* Passes: look-ahead check, one-day-delay check, costs doubled (24.0%), every setting
  moved 25% (21.8%-29.7%), 30-stock replica vs the published index (daily correlation 0.92).
* 12 versions logged. The roadmap's hold-out test (beat Nifty 200 with dividends, one look) is
  still ahead: it needs the TRI from `scripts/fetch_on_laptop.py`.

These are in-sample numbers on data that is missing its failures. Treat them as "the code
works", not "the strategy works".

## What I could not do here

* **NSE, niftyindices, IIMA and Zerodha sites were blocked** from the build machine. So:
  no Nifty 200 TRI (needed for the hold-out benchmark), no IIMA factor cross-check, no
  bhavcopy backfill of older delistings. `scripts/fetch_on_laptop.py` downloads the TRIs
  on your laptop (untested here); the IIMA file is a manual download.
* **OpenAlgo's cost model** was the copy-first choice, but installing it was blocked, so
  `arsenal/costs.py` is a small own module checked against the roadmap's table and both
  brokers' pages (21 Dec 2026).
* **Statistics waiting for papers**: Deflated Sharpe and PBO are pypbo's code copied unchanged
  and only the PSR formula is verified. Check them against 025, 026 and 030 when you add those.
* **NSE momentum methodology document** not in the repo: the score follows the roadmap
  and NSE's public description. Check the volatility window, any skipped month and the
  eligibility filters (all parameters in `MomentumParams`).

## Your checking routine (roadmap: "After June: the LLM codes, you verify")

1. `python -m pytest -q`: all green before and after any change.
2. `python scripts/run_data_checks.py` after each data update: read the counts.
3. Rewrite `arsenal/backtest/engine.py: run()` yourself (roadmap phase 2); the tests in
   `tests/test_engine.py` are the hand calculations your version must match.
4. Every new idea goes through `backtest.validate.run_logged` so the trial count stays honest.

## Updating the data

```bash
git clone https://github.com/BennyThadikaran/eod2_data.git ../eod2_data   # or git pull
bash scripts/recover_delisted.sh            # optional: refresh delisted files
python scripts/build_db.py --eod2 ../eod2_data
python scripts/run_data_checks.py
```
