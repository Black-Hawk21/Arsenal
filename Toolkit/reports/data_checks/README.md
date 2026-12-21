# Data checks

Data through **2026-12-18**. Hold-out starts **2023-01-01**.

- Equities: 2812 (143 no longer trading, 117 recovered from eod2_data git history)
- Indices: 169
- Price rows: 8,159,064

## Data quality (all dates)

- OHLC inconsistent rows: 4701 in 234 stocks; non-positive prices: 72
- Splits/bonuses checked: 1282; **not applied: 1** (see split_application.csv)
- Daily moves beyond 20%: 7772

| label                            |   count |
|:---------------------------------|--------:|
| circuit-limit move (~20%)        |    2646 |
| other                            |    2446 |
| price below Rs 2 (tick rounding) |    2212 |
| after trading gap                |     339 |
| demerger / scheme (not adjusted) |      85 |
| rights issue (not adjusted)      |      43 |
| unapplied split/bonus            |       1 |

- Trading gaps of 30+ calendar days: 1314 in 310 stocks
- Stocks with adjusted closes below Rs 2 (rounding noise): 319
- Broker spot-check sheet: broker_spot_check_sheet.csv (10 recent splits/bonuses).
  Roadmap phase 1 test: compare these closes with your broker's chart.

## Cont (2001) stylized facts, in-sample data only

### NIFTY 50 (2012-02-22 to 2022-12-30)

| fact                             | statistic                                          | value            | expected                                                 | pass   |
|:---------------------------------|:---------------------------------------------------|:-----------------|:---------------------------------------------------------|:-------|
| 1 Absence of autocorrelation     | mean |acf(r)|, lags 1-10                           | 0.034            | < 0.10                                                   | True   |
| 2 Heavy tails                    | excess kurtosis; Hill tail index                   | 16.8; 3.07       | kurtosis > 1 and 2 < index < 5                           | True   |
| 3 Gain/loss asymmetry            | skewness; |1% quantile| / 99% quantile             | -1.17; 1.08      | skew < 0 or ratio > 1 (stocks often fail: informational) | True   |
| 4 Aggregational Gaussianity      | excess kurtosis daily > weekly > monthly           | 16.8 > 5.6 > 6.0 | falls with horizon                                       | True   |
| 6 Volatility clustering          | mean acf(|r|), lags 1-20                           | 0.186            | > 0.10 and all 20 lags > 0                               | True   |
| 7 Conditional heavy tails        | excess kurtosis of GARCH(1,1) residuals            | 1.9 (raw 16.8)   | > 0 but below raw kurtosis                               | True   |
| 8 Slow decay of acf(|r|)         | power-law exponent beta, significant lags of 1-100 | 0.564            | 0.2-0.4 in Cont; pass if 0.1-0.6                         | True   |
| 9 Leverage effect                | mean corr(r_t, |r_t+k|), k 1-10                    | -0.098           | < 0 (strongest for indices)                              | True   |
| 10 Volume/volatility correlation | corr(detrended log volume, |r|)                    | 0.214            | > 0                                                      | True   |

### NIFTY 200 (2012-02-22 to 2022-12-30)

| fact                             | statistic                                          | value            | expected                                                 | pass   |
|:---------------------------------|:---------------------------------------------------|:-----------------|:---------------------------------------------------------|:-------|
| 1 Absence of autocorrelation     | mean |acf(r)|, lags 1-10                           | 0.034            | < 0.10                                                   | True   |
| 2 Heavy tails                    | excess kurtosis; Hill tail index                   | 16.0; 3.00       | kurtosis > 1 and 2 < index < 5                           | True   |
| 3 Gain/loss asymmetry            | skewness; |1% quantile| / 99% quantile             | -1.30; 1.16      | skew < 0 or ratio > 1 (stocks often fail: informational) | True   |
| 4 Aggregational Gaussianity      | excess kurtosis daily > weekly > monthly           | 16.0 > 5.4 > 5.5 | falls with horizon                                       | True   |
| 6 Volatility clustering          | mean acf(|r|), lags 1-20                           | 0.168            | > 0.10 and all 20 lags > 0                               | True   |
| 7 Conditional heavy tails        | excess kurtosis of GARCH(1,1) residuals            | 2.2 (raw 16.0)   | > 0 but below raw kurtosis                               | True   |
| 8 Slow decay of acf(|r|)         | power-law exponent beta, significant lags of 1-100 | 0.556            | 0.2-0.4 in Cont; pass if 0.1-0.6                         | True   |
| 9 Leverage effect                | mean corr(r_t, |r_t+k|), k 1-10                    | -0.104           | < 0 (strongest for indices)                              | True   |
| 10 Volume/volatility correlation | corr(detrended log volume, |r|)                    | 0.157            | > 0                                                      | True   |

### Stocks: share passing, top-200 universe 2005 to 2022-12-31 (300 stocks with 3+ years in the universe)

| fact                             |   share_passing |   stocks |
|:---------------------------------|----------------:|---------:|
| 1 Absence of autocorrelation     |        1        |      300 |
| 10 Volume/volatility correlation |        1        |      300 |
| 2 Heavy tails                    |        0.996667 |      300 |
| 3 Gain/loss asymmetry            |        0.543333 |      300 |
| 4 Aggregational Gaussianity      |        0.83     |      300 |
| 6 Volatility clustering          |        0.523333 |      300 |
| 8 Slow decay of acf(|r|)         |        0.906667 |      300 |
| 9 Leverage effect                |        0.913333 |      300 |

Fact 3 (gain/loss asymmetry) often fails for single stocks, whose daily returns are usually right-skewed; Cont states it for indices.

## Spread estimates (EDGE and Corwin-Schultz), top 200 at end of 2022

Full-window estimate over the last in-sample year. 0.004 = 0.4% spread.

| index   |   spread_edge |   spread_cs |   spread_edge_signed |   spread_cs_signed |
|:--------|--------------:|------------:|---------------------:|-------------------:|
| count   |      200      |    200      |             200      |           200      |
| mean    |        0.0045 |      0.0016 |               0.0008 |             0.0013 |
| std     |        0.0026 |      0.0014 |               0.0052 |             0.0017 |
| min     |        0.0003 |      0      |              -0.0119 |            -0.0055 |
| 10%     |        0.0019 |      0.0002 |              -0.0056 |            -0.0004 |
| 25%     |        0.003  |      0.0006 |              -0.0037 |             0.0002 |
| 50%     |        0.0041 |      0.0014 |               0.0023 |             0.0013 |
| 75%     |        0.0054 |      0.0022 |               0.0045 |             0.0021 |
| 90%     |        0.0071 |      0.0034 |               0.006  |             0.0033 |
| max     |        0.0239 |      0.0075 |               0.0239 |             0.0075 |

Signed estimates are negative for 42% (EDGE) and 20% (CS) of stocks: large-cap spreads are too small for daily-bar estimators to measure stock by stock, so the unsigned per-stock numbers are biased up. Use the cross-sectional MEAN of the signed estimates as the group's typical spread: EDGE 0.08%, CS 0.13%. Slippage on a patient limit order is about half of that per side. The backtester default (0.10% per side) is deliberately above it.

Detail: reports/liquidity_top200_2022.csv
