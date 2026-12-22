import json

from arsenal.data import pipeline


def _eod2(tmp, files, sym2isin):
    d = tmp / "daily"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.csv"):
        f.unlink()
    for name in files:
        (d / f"{name}.csv").write_text("Date,Open,High,Low,Close,Volume\n2026-01-01,1,1,1,1,1\n")
    (tmp / "isin_symbol_map.json").write_text(json.dumps({"sym2isin": sym2isin, "isin2hist": {}}))


def test_mirror_never_deletes_and_keeps_isins(tmp_path):
    src, dest = tmp_path / "eod2_data", tmp_path / "mirror"
    _eod2(src, ["aaa", "bbb"], {"AAA": "INE1", "BBB": "INE2"})
    pipeline.mirror(src, dest)
    # EOD2 later deletes BBB (delisted) and adds CCC
    _eod2(src, ["aaa", "ccc"], {"AAA": "INE1", "CCC": "INE3"})
    r = pipeline.mirror(src, dest)
    names = sorted(p.stem for p in (dest / "daily").glob("*.csv"))
    assert names == ["aaa", "bbb", "ccc"]
    m = json.loads((dest / "isin_symbol_map.json").read_text())["sym2isin"]
    assert m == {"AAA": "INE1", "BBB": "INE2", "CCC": "INE3"}
    assert r["kept_after_eod2_deleted"] == 1
