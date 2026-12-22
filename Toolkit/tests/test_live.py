import json
import re

import pandas as pd
import pytest

from arsenal.data import external
from arsenal.live import basket, session, ticks, zerodha
from arsenal.trading import record
from tests.conftest import needs_db


# ------------------------------------------------------------ ticks

@pytest.mark.parametrize("price,tick", [(120, 0.01), (249.99, 0.01), (250, 0.05), (999, 0.05),
                                        (1500, 0.10), (7000, 0.50), (15000, 1.0), (30000, 5.0)])
def test_tick_table(price, tick):
    assert ticks.tick_for(price) == tick


def test_round_to_tick_stays_on_grid_and_side():
    for p in (123.456, 248.7, 251.3, 1003.37, 4999.9, 12345.6, 25001.0):
        b, s = ticks.round_to_tick(p, "buy"), ticks.round_to_tick(p, "sell")
        t = ticks.safe_tick(p)
        assert b <= p + 1e-9 and s >= p - 1e-9
        assert abs(b / t - round(b / t)) < 1e-6 and abs(s / t - round(s / t)) < 1e-6
    assert ticks.safe_tick(245) == 0.05      # near the 250 boundary: coarser tick


# ------------------------------------------------------------ basket

def orders_frame(n_buy=3, n_sell=1):
    rows = [{"symbol": f"S{i}", "tradingsymbol": f"S{i}", "side": "sell", "qty": 5,
             "limit_price": 100.0} for i in range(n_sell)]
    rows += [{"symbol": f"B{i}", "tradingsymbol": f"B{i}" + ("-BE" if i == 0 else ""),
              "side": "buy", "qty": 3, "limit_price": 250.05} for i in range(n_buy)]
    return pd.DataFrame(rows)


def test_basket_orders_are_cnc_limit_nse():
    b = basket.baskets(orders_frame())
    assert [x[0] for x in b] == ["SELL basket", "BUY basket"]
    o = b[1][1][0]
    assert o["product"] == "CNC" and o["order_type"] == "LIMIT" and o["exchange"] == "NSE"
    assert o["tradingsymbol"] == "B0-BE" and o["transaction_type"] == "BUY"


def test_basket_split_at_ten():
    b = basket.baskets(orders_frame(n_buy=13, n_sell=0))
    assert [len(x[1]) for x in b] == [10, 3]


def test_basket_html_posts_json_to_kite():
    page = basket.basket_html(orders_frame(), "abc123", "2027-04-30")
    assert 'action="https://kite.zerodha.com/connect/basket"' in page
    assert page.count("<form") == 2
    data = re.findall(r'name="data" value="([^"]+)"', page)[0]
    import html as h
    rows = json.loads(h.unescape(data))
    assert rows[0]["transaction_type"] == "SELL"
    with pytest.raises(ValueError):
        basket.basket_html(orders_frame(), "", "x")


# ------------------------------------------------------------ Zerodha files

def test_read_kite_holdings_csv(tmp_path):
    f = tmp_path / "holdings.csv"
    f.write_text('"Instrument","Qty.","Avg. cost","LTP","Cur. val","P&L","Net chg.","Day chg."\n'
                 '"INFY","3","1500.2","1520","4560","59.4","1.3","0.2"\n'
                 '"ABC-BE","10","50","51","510","10","2","1"\n')
    assert zerodha.read_holdings(f) == {"INFY": 3, "ABC": 10}


def test_read_console_holdings_with_preamble(tmp_path):
    f = tmp_path / "holdings-console.xlsx"
    rows = [["Holdings statement", None, None, None], ["Client ID", "AB1234", None, None],
            [None, None, None, None],
            ["Symbol", "ISIN", "Quantity Available", "Quantity Pledged (Margin)"],
            ["TCS", "INE467B01029", 2, 0], ["ITC", "INE154A01025", 40, 0]]
    pd.DataFrame(rows).to_excel(f, header=False, index=False)
    assert zerodha.read_holdings(f) == {"TCS": 2, "ITC": 40}


def test_read_tradebook_vwap(tmp_path):
    f = tmp_path / "tradebook.csv"
    f.write_text("symbol,isin,trade_date,exchange,segment,series,trade_type,auction,quantity,price,"
                 "trade_id,order_id,order_execution_time\n"
                 "INFY,INE009A01021,2027-05-03,NSE,EQ,EQ,buy,false,2,1500,1,10,2027-05-03T09:15:02\n"
                 "INFY,INE009A01021,2027-05-03,NSE,EQ,EQ,buy,false,1,1503,2,10,2027-05-03T09:15:03\n"
                 "ITC,INE154A01025,2027-05-03,NSE,EQ,EQ,sell,false,40,400,3,11,2027-05-03T09:15:04\n")
    t = zerodha.read_tradebook(f)
    assert (pd.to_datetime(t["trade_date"]) == pd.Timestamp("2027-05-03")).all()  # not 5 March
    infy = t[t.symbol == "INFY"].iloc[0]
    assert infy["qty"] == 3 and infy["vwap"] == pytest.approx(1501.0)


# ------------------------------------------------------------ records

def test_import_fills_and_reconcile():
    o = pd.DataFrame([{"symbol": "INFY", "side": "buy", "qty": 3, "limit_price": 1505.0, "reason": ""},
                      {"symbol": "ITC", "side": "sell", "qty": 40, "limit_price": 398.0, "reason": ""},
                      {"symbol": "TCS", "side": "buy", "qty": 1, "limit_price": 3000.0, "reason": ""}])
    record.log_planned("2027-05-02", o, {"INFY": 1500.0, "ITC": 400.0, "TCS": 2990.0})
    fills = pd.DataFrame([
        {"trade_date": pd.Timestamp("2027-05-03").date(), "symbol": "INFY", "side": "buy", "qty": 3,
         "value": 4503.0, "vwap": 1501.0},
        {"trade_date": pd.Timestamp("2027-05-03").date(), "symbol": "ITC", "side": "sell", "qty": 40,
         "value": 16000.0, "vwap": 400.0},
        {"trade_date": pd.Timestamp("2027-05-03").date(), "symbol": "XYZ", "side": "buy", "qty": 1,
         "value": 10.0, "vwap": 10.0}])
    m = record.import_fills("2027-05-02", fills, charges_total=30.0)
    st = dict(zip(m.symbol, m.status))
    assert st["INFY"] == "filled" and st["TCS"] == "not filled" and st["XYZ"].startswith("NOT PLANNED")
    exp = record.expected_holdings({"ITC": 40}, fills[fills.symbol != "XYZ"])
    assert exp == {"INFY": 3}
    assert record.reconcile(exp, {"INFY": 3}).empty
    assert len(record.reconcile(exp, {"INFY": 2})) == 1


def test_equity_index_strips_deposits():
    record.log_equity("2027-04-30", 25_000, 25_000, 0)
    record.log_equity("2027-05-31", 27_500, 0, 27_500)                 # +10%
    record.log_equity("2027-06-30", 37_500, 10_000, 27_500, deposits=10_000)  # flat + deposit
    h = record.equity_history()
    assert h["index"].iloc[1] == pytest.approx(1.10)
    assert h["index"].iloc[2] == pytest.approx(1.10)
    peak, fall = record.peak_and_fall()
    assert fall == pytest.approx(0.0)


# ------------------------------------------------------------ external files

def test_load_tri_jugaad_format(tmp_path):
    f = tmp_path / "x_tri.csv"
    f.write_text("Index Name,Date,TotalReturnsIndex\nNIFTY 200,02 Jan 2023,\"12,345.6\"\n"
                 "NIFTY 200,03 Jan 2023,12400.1\n")
    s = external.load_tri(path=f)
    assert len(s) == 2 and s.iloc[0] == pytest.approx(12345.6)
    assert s.index[0] == pd.Timestamp("2023-01-02")


def test_load_iima_monthly_with_notes(tmp_path):
    f = tmp_path / "iima.csv"
    f.write_text("Indian Fama-French-Momentum factors\nSurvivorship bias adjusted\n\n"
                 "Month,MF,SMB,HML,WML,RF\n200501,1.2,0.3,-0.1,2.0,0.5\n200502,-0.4,0.1,0.2,-1.1,0.5\n")
    d = external.load_iima(f)
    assert external.wml_column(d) == "WML"
    assert d.index[0] == pd.Timestamp("2005-01-31") and d["WML"].iloc[1] == pytest.approx(-1.1)


# ------------------------------------------------------------ full session on real data

@needs_db
def test_paper_session_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "sessions")
    st = session.LiveSettings(kite_api_key="testkey", max_data_age_days=10_000)
    r = session.run({}, 25_000, mode="paper", settings=st)
    assert not r.blocked, r.blocked
    assert len(r.orders) == 10 and (r.orders.side == "buy").all()
    assert (r.out_dir / "basket.html").exists() and (r.out_dir / "orders.csv").exists()
    spent = (r.orders.qty * r.orders.limit_price).sum()
    assert spent <= 25_000
    assert len(record.orders()) == 10 and len(record.equity_history()) == 1
    # second run the same day replaces, not duplicates
    session.run({}, 25_000, mode="paper", settings=st)
    assert len(record.orders()) == 10 and len(record.equity_history()) == 1
    # a month later, holding those stocks: only dropouts are sold
    held = dict(zip(r.orders.symbol, r.orders.qty))
    r2 = session.run(held, 500, mode="paper", settings=st, write=False)
    assert set(r2.orders[r2.orders.side == "sell"].symbol) <= set(held)


@needs_db
def test_stale_data_blocks_session(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path / "sessions")
    st = session.LiveSettings(max_data_age_days=5)
    r = session.run({}, 25_000, settings=st, today=pd.Timestamp("2027-02-01").date(), write=False)
    assert any("data check" in b for b in r.blocked)


def test_parse_dates_iso_and_day_first():
    d = external.parse_dates(["2027-05-03", "03-05-2027", "03 May 2027", "2027-05-03T09:15:02"])
    assert (d == pd.Timestamp("2027-05-03")).all()


def test_load_iima_daily_iso(tmp_path):
    f = tmp_path / "d.csv"
    f.write_text("Date,SMB,HML,WML,MF,RF\n1993-10-01,1.4,1.3,-0.6,NA,NA\n1993-10-04,0.3,0.3,-0.6,-0.9,0.02\n")
    d = external.load_iima(f)
    assert d.index[0] == pd.Timestamp("1993-10-01") and d.index[1] == pd.Timestamp("1993-10-04")
