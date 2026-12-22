# Arsenal toolkit

Tools to run the monthly NSE momentum strategy with real money at Zerodha, plus the
practice pieces the roadmap asks you to build and check yourself.

## Production tools vs practice tools

| | Production (use these to trade) | Practice (learning, per the roadmap) |
|---|---|---|
| Backtests | `scripts/backtest.py`: **bt** (pmorissette/bt) with **OpenAlgo's** Indian cost model | `arsenal/backtest/engine.py`: the draft you rewrite in phase 2 |
| Orders | `scripts/monthly_session.py`: Kite basket, CSV, limits, records | `scripts/make_order_list.py`: prints a list for any past date |
| After trading | `scripts/import_fills.py`, `scripts/monthly_review.py` | - |
| Data | `scripts/update_data.py`: EOD2 sync, never-delete mirror, rebuild | `scripts/build_db.py` |

The two backtest engines are kept on purpose: `tests/test_bt_engine.py` checks that they
agree (same 69 trades on test data, monthly correlation above 0.99 once the open/close
valuation timing is aligned). When they disagree, one of them has a bug.

Nothing here places an order by itself. The session writes a page with Kite baskets; you
confirm every order in Kite. That needs no static IP (NSE's retail-algo circular makes a
static IP mandatory only for API order placement).

## Install

Python 3.12 (bt ships Windows wheels for it):

```bash
pip install -r requirements.txt
python -m pytest -q          # 79 tests, about a minute
```

## One-time setup for trading

1. **EOD2** (daily NSE data), in its own folder and its own environment because it pins
   older pandas:
   ```bash
   git clone --recurse-submodules https://github.com/BennyThadikaran/eod2.git
   cd eod2 && python -m venv .venv && .venv\Scripts\pip install -r requirements.txt
   ```
2. **Kite Connect app** for one-click baskets: developers.kite.trade, sign up, create an
   app (Personal plan is free). Copy `live_settings.example.json` to
   `data/live_settings.json` and put the app's **API key** in `kite_api_key`. Never put
   the API secret in a file; it is only needed for the optional `--kite` read mode, from
   the `KITE_API_SECRET` environment variable. Zerodha's docs do not say whether a free
   Personal key works for baskets: if Kite refuses it, use `orders.csv` by hand.
3. Check the other settings in `data/live_settings.json`: `n_hold` (10; 5 for a smaller
   account), `money_cap`, `worst_backtest_fall` (your stop rule), `variety`
   (`regular`, or `amo` to place after hours for the next open).

## The monthly routine

After the close on your session day (the roadmap: the last trading day of the month):

```bash
# 1. data (about 3 minutes after EOD2's own sync)
python scripts/update_data.py --eod2 ..\eod2 --eod2-python ..\eod2\.venv\Scripts\python.exe

# 2. orders: download holdings from Kite (Holdings > download) and read cash from Funds
python scripts/monthly_session.py --holdings holdings.csv --cash 3150
#    first session: python scripts/monthly_session.py --cash 25000
#    practise first: add --paper
```

3. Open `sessions/<date>/basket.html` in your browser. Press **SELL basket**, check and
   confirm in Kite. Then **BUY basket**. With `variety: amo`, do this the same evening
   and the orders go in at the next open; otherwise place them after 9:15 the next
   morning. If Kite shows insufficient funds for the buys, wait for the sells to fill.
4. The day after (or once the orders filled): download the tradebook from Console
   (Reports > Tradebook) and a fresh holdings file, then
   ```bash
   python scripts/update_data.py --eod2 ..\eod2 --eod2-python ...   # so the fill-day opens exist
   python scripts/import_fills.py --session <date> --tradebook tradebook.csv \
       --charges <contract note total> --holdings-before holdings.csv --holdings-after holdings_new.csv
   ```
   It matches fills to the plan, flags anything you traded that the script did not ask
   for, compares your costs with what the backtest assumed (charges plus 0.10% slippage
   from the open), and checks the broker's holdings against what you should hold.
5. `python scripts/monthly_review.py`: performance with deposits stripped out, fall from
   peak against your stop, costs against the assumption, and the same rules replayed on
   bt over your live dates. A gap of more than a few percent a year means something in
   execution or discipline went wrong.

What the session refuses to do (any of these blocks every order):
data more than 5 days old; a stock you hold or are buying moved 20%+ yesterday with no
known corporate action; an order outside the top 200; a limit price more than 1% from
the last close; one stock above 1/n + 2% of equity; buys costing more than your cash plus
sells; more than 10 orders; a fall from peak past your stop level; the file `data/KILL`
existing (create it to stop everything).

Choices it makes: sells anything ranked below 30th or out of the universe, never trims
or tops up a stock it keeps, splits free cash equally across new entries, skips a stock
whose one share costs more than a position and takes the next one, then spends cash left
idle by whole shares one share at a time in rank order. Limit prices are last close
±0.5%, rounded to NSE's tick size; trade-to-trade (BE series) stocks get Kite's `-BE`
symbol.

## Backtesting

```bash
python scripts/backtest.py --reason "why I am running this, written before I look"
python scripts/backtest.py --n-hold 5 --exit-rank 20 --reason "fewer stocks for Rs 25k"
```

* Engine: bt, trading at each next open, whole shares, total-return prices (dividends
  reinvested), delisted holdings marked down 30% (Shumway 1997).
* Charges: OpenAlgo's `trade_cost` (Zerodha preset, NSE delivery, its 1 Apr 2026
  schedule) plus the Rs 15.34 DP fee per sale, plus 0.10% slippage. It agrees with
  `arsenal/costs.py` and the roadmap's table to the paisa (tests).
* Every run is logged in `data/trial_log.db`; dates from 2023 on need
  `--unlock-holdout "<reason>"`, also logged. The roadmap allows one look.
* Benchmark: NIFTY 200 TRI once `data/external/nifty_200_tri.csv` exists (from
  `scripts/fetch_on_laptop.py`), else the price index with a warning.

Reference run (reports/backtests/20261221-235017): roadmap rules, 2006-2022, CAGR 26.0%,
Sharpe 0.88, worst fall -77%. NIFTY 200 price index 2012-2022: 11.8% (no dividends).
In-sample and survivorship-biased (see below): "the code works", not "the strategy works".

## Data

`data/arsenal.db` (SQLite): 2,812 NSE equities (143 no longer trading) + 169 indices,
daily from 1995, split/bonus-adjusted prices, raw and adjusted volume, dividends,
corporate actions, and a log of 128 repaired splits. `scripts/update_data.py` keeps it
current and, from now on, never loses a stock EOD2 deletes after delisting.

Known limits (details in reports/data_checks/README.md):
1. Stocks delisted before mid-2022 are missing, so backtests before then look better than
   they should. Delistings from mid-2022 on are in.
2. Demergers and rights issues are not price-adjusted (fake one-day losses on those days).
3. Corporate actions after July 2026 come only from `--refresh-actions` (jugaad-data, on
   your laptop); without it, dividends after July 2026 are missing from backtests.

## Files still on your laptop

The first toolkit's `.gitignore` excluded `data/external/`, so the NIFTY TRI CSVs and
the IIMA files never reached GitHub. That line is gone. Put them in `data/external/` and
push. Then:
* `scripts/backtest.py` and `scripts/monthly_review.py` use `nifty_200_tri.csv`
* `python scripts/factor_check.py --iima data/external/<monthly file>`: the tracker's
  phase 2 test (our momentum factor against IIMA's)

## Git

`.gitignore` keeps your trading records out of the repo (sessions/, trade_record.db,
live_settings.json, the Kite token) because the repo is public, plus the 450 MB EOD2
mirror. `data/arsenal.db` is in LFS now; each rebuild changes the whole file, and every
committed version takes LFS storage. Commit it rarely, or stop tracking it: every input
to rebuild it is in the repo or in EOD2.

## Earlier findings that still apply

* EOD2 never adjusted many pre-2011 splits (ITC shows -93% on 21 Sep 2005); 128 are
  repaired automatically, 491 doubtful cases are listed, not changed.
* EOD2 adjusts prices but not volume for splits; `adj_volume` fixes it.
* The roadmap's "Sharpe 0.5 needs 16 years, 1.0 needs four" uses the simple standard
  error; Lo (2002)'s IID formula gives about 18 and 6.
* "Stop at 1.5x the worst backtest fall" gives 110% with 2008 in the sample; the default
  stop here is the bootstrap 95th-percentile one-year fall, 46%. Set your own.
* Daily-bar spread estimators cannot measure large-cap spreads stock by stock; the group
  mean is about 0.08-0.13%, under the 0.10%-per-side slippage assumed.
* Churn kills a small account: random monthly reshuffles lose about 23% a year to costs
  at Rs 25,000.

Practice material from the first build is unchanged: `reports/data_checks/`,
`reports/momentum_insample/`, `scripts/run_data_checks.py`,
`scripts/run_momentum_insample.py`, and `TOOLS_STATUS.md`.
