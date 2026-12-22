# Backtest 20261221-235017

Reason: production engine (bt + OpenAlgo costs) baseline: same roadmap rules as momentum trial 1

Rules: {'n_hold': 10, 'exit_rank': 30, 'lookback_short': 126, 'lookback_long': 252, 'vol_window': 252, 'skip_recent': 0, 'weight_short': 0.5}
Costs: {'capital': 25000, 'broker': 'zerodha', 'slippage': 0.001, 'cost_multiplier': 1.0, 'delist_return': -0.3, 'integer_shares': True, 'cost_source': 'openalgo'}

| series                                                                   | start      | end        |   cagr |   ann_vol |   sharpe |   max_drawdown |
|:-------------------------------------------------------------------------|:-----------|:-----------|-------:|----------:|---------:|---------------:|
| Strategy                                                                 | 2006-01-01 | 2022-12-30 |  0.260 |     0.323 |    0.879 |         -0.770 |
| NIFTY 200 price index (no dividends: run fetch_on_laptop.py for the TRI) | 2012-02-21 | 2022-12-30 |  0.118 |     0.167 |    0.753 |         -0.382 |
| Strategy, same dates                                                     | 2012-02-21 | 2022-12-30 |  0.301 |     0.272 |    1.104 |         -0.477 |

Sharpe 90% bootstrap band: 0.48 to 1.28. PSR(>0): 1.000.
Transactions: 662. Trial #15; momentum_bt trials so far: 1.
Each trial you run makes the best one look better than it is: see the trial log.