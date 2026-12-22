# Tool status against the plan (21 Dec 2026)

Copy = taken unchanged. Adapt = copied and changed. Build = written here.
Paper column: tracker number, in repo (yes) or still missing (no).

## Production tools (second build)

| Tool | How | Status | Where |
|---|---|---|---|
| Backtest engine | Copy **bt** 1.4.1 (MIT) + connector | Done; agrees with the draft engine (tests) | `arsenal/engines/bt_engine.py`, `scripts/backtest.py` |
| Indian charges in backtests | Copy **OpenAlgo** 2.4.1 cost model (MIT) | Done; matches roadmap table and `arsenal/costs.py` | `bt_engine.charges` |
| Data update | Copy EOD2 sync + build: never-delete mirror, ISIN merge | Done; rebuild reproduces the shipped database exactly | `arsenal/data/pipeline.py`, `scripts/update_data.py` |
| New corporate actions | Copy jugaad-data | Written, untested here (NSE blocked) | `pipeline.refresh_actions` |
| Monthly session | Build | Done; paper run on real data tested | `arsenal/live/session.py`, `scripts/monthly_session.py` |
| Kite basket (one click, you confirm) | Build on Zerodha's documented basket POST | Done; not tried against Kite (no account here) | `arsenal/live/basket.py` |
| NSE tick sizes | Build from NSE circular | Done | `arsenal/live/ticks.py` |
| Holdings / tradebook import | Build | Done (Kite CSV, Console CSV/XLSX) | `arsenal/live/zerodha.py` |
| Kite Connect read (holdings, cash, trades) | Copy `kiteconnect` (official) | Written, untested here | `zerodha.KiteReader` |
| Fill matching, costs vs assumption, reconciliation | Build | Done | `arsenal/trading/record.py`, `scripts/import_fills.py` |
| Monthly review, live vs bt replay | Build | Done | `scripts/monthly_review.py` |
| TRI benchmark, IIMA factor check | Build | Done, waits for your files in data/external | `arsenal/data/external.py`, `scripts/factor_check.py` |

## First build

| # | Tool | How | Status | Where | Papers |
|---|---|---|---|---|---|
| 1 | Daily NSE prices, split/bonus adjusted | Copy EOD2 data + code | Done | `third_party/eod2`, `data/arsenal.db` | - |
| 2a | Delisted stocks | Adapt: recovered from eod2_data git history | Partial: mid-2022 onward only | `data/raw/eod2_delisted`, `scripts/recover_delisted.sh` | 014 yes, 015 yes |
| 2b | Dividends | Adapt: eod2_utils corporate actions, parsed | Done (Rs amounts; 1,927 old %-of-face-value dividends skipped) | `arsenal/data/actions.py` | - |
| 2c | Nifty 200 total-return index | Copy jugaad-data | Blocked here (NSE unreachable): script for your laptop | `scripts/fetch_on_laptop.py` | - |
| 2d | Risk-free rate | NIFTY 1D RATE index from EOD2 (2016 on), instead of RBI T-bill | Done | `stats/metrics.risk_free_daily` | - |
| 2e | Unrecorded split repair | Build (found while checking) | Done: 128 repaired, 491 flagged | `arsenal/data/repair.py` | - |
| 3 | SQLite store + monthly top-200 universe | Build | Done, point-in-time tested | `arsenal/data/store.py`, `universe.py` | 018 yes |
| 3b | Real index membership cross-check | Copy marketcalls PIT (MIT) | Done (no Nifty 200 itself in it) | `universe.index_members` | - |
| 4 | Data checks + Cont stylized facts | Build | Done: 9 of 9 testable facts pass on Nifty 50/200 | `arsenal/data/checks.py` | 010 yes |
| 5 | IIMA factor cross-check | Build | Not done: IIMA site blocked; manual download | - | 013 yes |
| 6 | Indian charges | Build (OpenAlgo install blocked) | Done, matches roadmap table to the rupee | `arsenal/costs.py` | NSE circular no |
| 7 | Spread / slippage from OHLC | Copy `bidask` (MIT, PyPI) | Done | `arsenal/data/liquidity.py` | 012 yes, 020 yes |
| 8 | Backtester core loop | Build (draft for you to rewrite) | Done, 14 engine tests | `arsenal/backtest/engine.py` | 022 yes, 029 no |
| 9 | Checking kit | Build | Done: cheat tests (truncation + delay), random picks, hand calcs | `tests/` | 037 yes, 024 no, 028 no |
| 10 | Trial log | Build | Done, 14 runs logged | `arsenal/backtest/triallog.py` | 026 no |
| 11 | Sharpe error bars, PSR, DSR, min track record, PBO | Copy pypbo (AGPL-3) | Copied; PSR verified; rest waits for papers | `arsenal/stats/overfitting.py` | 025 no, 026 no, 030 no |
| 12 | Stationary bootstrap; SPA, Newey-West, FDR | Copy `arch`, `statsmodels` | Bootstrap wrapped; the others are one import away | `arsenal/stats/bootstrap.py` | 038 yes, 039-044 no |
| 13 | Momentum strategy | Build | Draft done; check against NSE methodology document | `arsenal/strategy/momentum.py` | 046 yes, J-T yes, 047 no; NSE doc no |
| 14 | Phase 3 validation harness | Build | Done; in-sample run reported | `arsenal/backtest/validate.py` | 028 no |
| 15 | Buy/sell list + roadmap limits | Build | Done, 14 tests | `arsenal/trading/orders.py`, `limits.py` | 130 no, 178 no |
| 16 | Trade record + shortfall review | Build | Done (per-order shortfall, charges vs model) | `arsenal/trading/record.py` | 153 no, 157 no |
| - | Zerodha API, reconciliation, alerts (phase 6, 2028) | Copy pykiteconnect later | Not started (not needed until 2028) | - | 177, 179-181 yes |

## References still to add, in order of what they unblock

1. NSE Nifty200 Momentum 30 methodology document and the 2026 momentum white paper: item 13
2. 025 Lo (2002), 026 Bailey & Lopez de Prado (2014), 030 Bailey et al. (2015): item 11
3. 130 Van Hemert et al. (2020) Drawdowns: the stop rule (finding 6 in README)
4. 153 Perold (1988), 157 Frazzini et al. (2018): item 16
5. 043 Politis & Romano, 028 Arnott et al., 024 Bailey et al.: nice to have
