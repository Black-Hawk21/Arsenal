# Momentum, in-sample checks (2006 to 2022)

Hold-out (2023 onward) untouched. Every run below is in data/trial_log.db.

## 1. Look-ahead check on the score

Score recomputed on data cut at 10 dates and compared with the full run: **PASS**.

## 2. Default rules

| name                                                                         | cagr   | ann_vol   |   sharpe | max_drawdown   | turnover   |
|:-----------------------------------------------------------------------------|:-------|:----------|---------:|:---------------|:-----------|
| Momentum top 10, exit below 30 (Rs 25,000, Zerodha, 0.1% slippage, no trims) | 25.3%  | 27.2%     |     0.97 | -73.6%         | 168.3%     |
| Top-200 universe, equal weight, no costs                                     | 10.1%  | 24.2%     |     0.52 | -71.4%         | 76.5%      |
| Momentum, 2012-02-21 on                                                      | 28.8%  | 23.8%     |     1.19 | -46.3%         | nan        |
| NIFTY 200 price index (no dividends), same dates                             | 11.8%  | 16.7%     |     0.75 | -38.2%         | nan        |

Charges paid: Rs 24,280; slippage: Rs 17,314; dividends received: Rs 35,949; trades: 664; delisted while held: 0.

Too-good-to-be-true flags: none. One-day-delay test: Sharpe 0.97 -> 0.97 (normal).

## 3. How much is luck

- Sharpe 0.97; 90% stationary-bootstrap band 0.53 to 1.45.
- IID standard error (Lo 2002) over 17.0 years: 0.29.
- PSR (probability true Sharpe > 0): 1.000. Deflated Sharpe needs at least 5 logged trials and the papers to verify it.
- Worst fall in this backtest: -73.6%. Bootstrap worst fall over the same length: median 53.3%, 95th percentile 73.5%.
- Roadmap stop rule (1.5 x worst backtest fall) gives 110%, which is unusable: the 2008 crash is in the sample. A usable alternative from the same data: the 95th percentile of the worst fall within any one year of resampled returns is 46%; the 99th is 58%. Decide your stop level in the strategy note before trading, not after a fall.

Caveat: in-sample data still misses stocks delisted before 2022 (see README), so these numbers are biased up.

## 4. Robustness (roadmap: costs doubled; each setting moved 25%)

| change                         | cagr   | ann_vol   |   sharpe | max_drawdown   | turnover   |
|:-------------------------------|:-------|:----------|---------:|:---------------|:-----------|
| none (default)                 | 25.3%  | 27.2%     |     0.97 | -73.6%         | 168.3%     |
| costs doubled                  | 24.0%  | 27.2%     |     0.93 | -73.9%         | 168.0%     |
| n_hold -25% (10->8)            | 25.9%  | 28.5%     |     0.95 | -75.7%         | 163.9%     |
| n_hold +25% (10->12)           | 23.8%  | 26.7%     |     0.93 | -75.9%         | 176.3%     |
| exit_rank -25% (30->22)        | 25.6%  | 27.2%     |     0.98 | -73.9%         | 207.8%     |
| exit_rank +25% (30->38)        | 24.4%  | 27.3%     |     0.94 | -76.4%         | 147.6%     |
| lookback_short -25% (126->94)  | 29.7%  | 27.1%     |     1.1  | -72.2%         | 167.8%     |
| lookback_short +25% (126->158) | 21.8%  | 27.5%     |     0.86 | -76.8%         | 160.2%     |
| lookback_long -25% (252->189)  | 22.8%  | 27.0%     |     0.9  | -69.3%         | 184.2%     |
| lookback_long +25% (252->315)  | 22.4%  | 27.8%     |     0.87 | -78.1%         | 144.2%     |
| vol_window -25% (252->189)     | 23.0%  | 27.2%     |     0.9  | -75.9%         | 175.1%     |
| vol_window +25% (252->315)     | 26.2%  | 27.4%     |     0.99 | -73.9%         | 167.7%     |

11 of 11 variants beat the no-cost equal-weight universe on CAGR.

## 5. Random picks (roadmap phase 2 test on real data)

30 runs: 10 random stocks from each month's top 200, equal weight, a fresh draw every month. Each run done with no costs and with all costs.

- Universe equal weight, no costs: CAGR 10.1%
- Random picks, no costs: mean CAGR 9.9% (standard error 0.4%). Should be close to the line above: **PASS**
- Random picks, all costs (Rs 25,000, Zerodha): mean CAGR -13.0% (5th-95th pct -31.9% to 0.1%)
- So costs take 22.9% a year off a strategy that replaces most of its 10 stocks every month. On Rs 2,500 positions the fixed Rs 15.34 DP fee alone is 0.6% per sale. This is the roadmap's 'trade as little as you can' in numbers.

Momentum default (CAGR 25.3%) beats 100% of the costed random runs.

## 6. 30-stock replica vs NIFTY200 MOMENTUM 30 (code check)

Semi-annual: scored at the end of May and November, traded about 21 sessions later (NSE's effective dates are in June and December). Equal weight (NSE weights by free-float market cap x score; that data is not available here). Price returns only, no costs. Universe: top 200 by traded value, not the Nifty 200.

| start      | end        |   corr_daily |   tracking_error_ann |   cagr_a |   cagr_b |
|:-----------|:-----------|-------------:|---------------------:|---------:|---------:|
| 2020-08-25 | 2022-12-30 |     0.922134 |            0.0862135 | 0.322466 | 0.223442 |

Roadmap pass test: the replica 'moves closely' with the index. Daily correlation 0.92.

![equity](equity_insample.png)

Trials logged so far for 'momentum': 12.