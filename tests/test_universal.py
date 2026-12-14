import json
import os
import time
import pytest
import xalpha as xa

HERE = os.path.dirname(os.path.abspath(__file__))

xa.set_backend(backend="memory", prefix="pytest-")


@pytest.fixture
def proxy():
    xa.provider.set_proxy("socks5://127.0.0.1:1080")
    yield
    xa.provider.set_proxy()


def test_get_xueqiu():
    df = xa.get_daily(start="20200302", end="2020-03-07", code="HK01810")
    assert round(df.iloc[-1]["close"], 2) == 12.98
    df = xa.get_daily(start="2020/03/02", end="20200307", code="PDD")
    assert round(df.iloc[0]["close"], 2) == 37.51
    df = xa.get_daily(start="20200301", end="20200307", code="SZ112517")
    # note how this test would fail when the bond is matured
    assert round(df.iloc[0]["close"], 2) == 98
    df = xa.get_daily(start="20200222", end="20200301", code="SH501018")
    assert round(df.iloc[-1]["close"], 3) == 0.965
    df = xa.get_daily("SH600000.A", end="20200428")
    assert round(df.iloc[-1]["close"], 0) == 131


@pytest.mark.local
def test_get_rmb():
    df = xa.get_daily(start="20180101", end="2020-03-07", code="USD/CNY")
    assert len(df) == 528
    df = xa.get_daily(code="EUR/CNY", end="20200306")
    assert round(df.iloc[-1]["close"], 4) == 7.7747
    df = xa.get_daily("CNY/EUR", end="20200306", prev=5)
    assert round(df.iloc[-1]["close"], 3) == round(1 / 7.7747, 3)


def test_get_fund():
    df = xa.get_daily(code="F100032", start="2020-02-01")
    assert round(df[df["date"] == "2020-03-06"].iloc[0]["close"], 3) == 1.036
    df = xa.get_daily(code="M002758", start="20200201")
    assert round(df.iloc[1]["close"], 3) == 1.134


def test_get_fund_pt():
    df = xa.get_daily("pt-F100032", start="20191201")
    assert round(df[df["date"] < "2020-01-01"].iloc[-1]["bond_ratio"], 2) == 0.08


@pytest.mark.local
def test_get_investing():
    pytest.importorskip("curl_cffi")
    df1 = xa.get_daily(code="indices/germany-30")
    df2 = xa.get_daily(code="172")
    assert (
        df1.iloc[-2]["close"] == df2.iloc[-2]["close"]
    )  ## never try -1, today's data is unpredictable
    df = xa.get_daily(code="/currencies/usd-cny", end="20200307", prev=20)
    assert round(df.iloc[-1]["close"], 4) == 6.9321
    df.v_kline(ucolor="#ffffff", ucolorborder="#ef232a")


def test_set_backend_default_csv_path(tmp_path, monkeypatch):
    monkeypatch.setattr(xa.universal, "xalpha_home", str(tmp_path))
    try:
        xa.set_backend(backend="csv", prefix="pytest-")
        assert xa.universal.ioconf["path"] == str(tmp_path / "cache")
        assert os.path.isdir(xa.universal.ioconf["path"])
        xa.set_backend(backend="csv", path=str(tmp_path), prefix="pytest-")
        assert xa.universal.ioconf["path"] == str(tmp_path)
    finally:
        xa.set_backend(backend="memory", prefix="pytest-")


def test_investing_ids_file(tmp_path, monkeypatch):
    xu = xa.universal
    upath = str(tmp_path / "sub" / "investing_ids.json")
    monkeypatch.setattr(xu, "investing_ids_path", upath)
    monkeypatch.setattr(xu, "investing_ids", xu._load_investing_ids())
    assert xu.get_investing_id("/indices/germany-30/") == "172"
    monkeypatch.setattr(
        xu, "get_investing_state", lambda suburl: {"instrumentId": "12345"}
    )
    assert xu.get_investing_id("indices/new-one") == "12345"
    with open(upath) as f:
        assert json.load(f) == {"indices/new-one": 12345}
    # user file overrides bundled default
    with open(upath, "w") as f:
        json.dump({"indices/germany-30": 999}, f)
    assert xu._load_investing_ids()["indices/germany-30"] == 999
    # corrupted user file is ignored and rewritten on next save
    with open(upath, "w") as f:
        f.write("{")
    assert xu._load_investing_ids()["indices/germany-30"] == 172
    xu._save_investing_id("indices/another", 1)
    with open(upath) as f:
        assert json.load(f) == {"indices/another": 1}
    # merge back into bundled table
    bundled = tmp_path / "bundled.json"
    bundled.write_text('{"indices/another": 2, "indices/x": 3}')
    assert xa.misc.update_investing_ids(str(bundled), upath) == {"indices/another": 1}
    assert json.loads(bundled.read_text()) == {"indices/another": 1, "indices/x": 3}


@pytest.mark.local
def test_get_investng_app():
    pytest.importorskip("curl_cffi")
    df = xa.get_daily(
        code="INA-currencies/usd-cny", end="20200307", prev=30
    )  # 似乎外网链接有问题？
    assert round(df.iloc[-1]["close"], 4) == 6.9321
    assert xa.get_rt("INA-indices/germany-30")["name"] == "德国DAX30指数"


def test_get_xueqiu_rt():
    assert xa.get_rt("PDD")["currency"] == "USD"
    assert xa.get_rt(".SPX")["currency"] == "USD"  # renamed as .INX in xueqiu
    assert xa.get_rt("03333")["name"] == xa.get_rt("HK03333")["name"]
    assert isinstance(xa.get_rt("SH501018")["percent"], float)


def test_get_sina_rt():
    assert xa.get_rt("PDD", _from="sina")["currency"] == "USD"
    xa.get_rt(
        "HK00700", double_check=True
    )  # 港股 sina 实时数据延迟, 代码前需加 rt_ 方可获取实时
    xa.get_rt("SH600000", double_check=True)
    xa.get_rt("sina-fx_susdcny")
    assert xa.get_rt("HKHSI", _from="sina")["currency"] == "HKD"
    assert xa.get_rt("SZ399006", _from="sina")["time"].startswith("202")


def test_get_tencent_rt():
    assert xa.get_rt("SH000001", _from="tencent")["currency"] == "CNY"
    assert xa.get_rt("HKHSI", _from="tencent")["currency"] == "HKD"
    assert xa.get_rt("AAPL", _from="tencent")["currency"] == "USD"
    assert xa.get_rt("qt-.INX")["currency"] == "USD"


@pytest.mark.local
def test_get_investing_rt():
    pytest.importorskip("curl_cffi")
    assert xa.get_rt("currencies/usd-cny")["currency"] == "CNY"
    assert xa.get_rt("/indices/germany-30")["name"] == "德国DAX30指数"
    assert xa.get_rt("commodities/brent-oil")["rollover"]
    assert xa.get_rt("indices/germany-30", _from="INA")["currency"] == "EUR"
    ext = xa.get_rt("equities/pinduoduo")["current_ext"]
    assert isinstance(ext, float) or (ext is None)


@pytest.mark.local
def test_get_ft_rt():
    assert xa.get_rt("FT-INX:IOM")["currency"] == "USD"
    assert xa.get_rt("FTC-WTI+Crude+Oil")["name"] == "WTI Crude Oil"


@pytest.mark.skip(
    reason="spglobal blocks the IP after a few requests even with curl_cffi"
)
def test_get_sp_daily():
    df = xa.get_daily("SP5475707.2", start="20200202", end="20200303")
    assert round(df.iloc[-1]["close"], 3) == 1349.31
    df = xa.get_daily("SP5475707.2", prev=100, end="20200303")
    assert round(df.iloc[-1]["close"], 3) == 1349.31


@pytest.mark.local
def test_get_bb_daily():
    pytest.importorskip("curl_cffi")
    df = xa.get_daily("BB-SPX:IND", start="20260101", end="20260303")
    assert round(df[df["date"] == "2026-03-02"].iloc[0]["close"], 2) == round(
        xa.get_daily(".INX", start="20260101", end="20260303")
        .set_index("date")
        .loc["2026-03-02", "close"],
        2,
    )


# the API is ok for IP beyond mainland cn
def test_get_yahoo_daily():
    df = xa.get_daily("YH-CSGOLD.SW", end="20200323")
    assert round(df.iloc[-1]["close"], 1) == 149.4


def test_get_ft_daily():
    df = xa.get_daily("FT-22065529", start="20190101", end="20200323")
    assert len(df) == 306
    df = xa.get_daily("FT-AUCHAH:SWX:CHF", prev=10, end="20200327")
    assert round(df.iloc[-1]["close"], 2) == 66.37
    xa.get_daily("FTE-DVN:NYQ", prev=10)


@pytest.mark.local
def test_cache():
    get_daily_cache = xa.universal.cached("20190101")(xa.universal._get_daily)
    l1 = get_daily_cache("EUR/CNY", start="20200101")
    l2 = get_daily_cache("EUR/CNY", start="20190101")
    l3 = get_daily_cache("EUR/CNY", start="20180101")
    assert l2.iloc[0]["date"] == l3.iloc[0]["date"]


def test_cache_io():
    get_daily_csv = xa.universal.cachedio(path=HERE, prefix="pytestl-", backend="csv")(
        xa.universal._get_daily
    )
    df = get_daily_csv("SH501018", start="2020-01-24", end="2020/02/02")
    assert len(df) == 0
    df = get_daily_csv("SH501018", start="2020-01-23", end="20200203")
    assert len(df) == 2
    df = get_daily_csv("SH501018", start="2020-01-24", end="20200205")
    assert len(df) == 3
    df = get_daily_csv("SH501018", start="2020-01-23")
    df = get_daily_csv("SH501018")
    df = get_daily_csv("SH501018", end="2020-02-01")
    assert df.iloc[0]["date"].strftime("%Y%m%d") == "20190201"
    xa.universal.check_cache("SH501018", prev=32, omit_lines=1)


def test_ioconf_keyfunc():
    get_daily_key = xa.universal.cachedio(
        path=HERE, backend="csv", key_func=lambda s: s[::-1]
    )(xa.universal._get_daily)
    df1 = get_daily_key("BA", start="2020-03-03")
    get_daily_key = xa.universal.cachedio(path=HERE, backend="csv")(
        xa.universal._get_daily
    )
    df2 = get_daily_key("AB", fetchonly=True)
    assert df2.iloc[-1]["close"] == df1.iloc[-1]["close"]


def test_cache_mm():
    df = xa.get_daily("SH501018", prev=100)
    l1 = len(df)
    # xa.set_backend(backend="memory", prefix="pytestm-")
    xa.get_daily("SH501018", prev=50)
    df = xa.get_daily("SH501018", prev=100)
    l2 = len(df)
    assert l1 == l2
    xa.universal.check_cache("SH501018", start="2018/09/01", omit_lines=1)


def test_get_bar_xq():
    xa.get_bar("HK00700", interval=60)
    xa.get_bar("SH600000", interval=3600)
    # xa.get_bar("commodities/brent-oil", interval=300, prev=20)


def test_set_handler():
    def alt_get_bar(code, **kws):
        if code == 1:
            return 1
        else:
            return

    xa.set_handler(method="bar", f=alt_get_bar)
    assert xa.get_bar(1) == 1
    assert len(xa.get_bar("PDD")) == 24
    xa.set_handler(method="bar")


def test_cache_time():
    class F:
        def __init__(self):
            self.r = 0

        def __call__(self):
            self.r += 1
            return self.r

        __name__ = "F"

    f = xa.universal.lru_cache_time(ttl=5)(F())

    assert f() == 1
    assert f() == 1
    time.sleep(5)
    assert f() == 2


def test_get_ttjj():
    assert xa.get_rt("F501018")["name"] == "南方原油A"
    assert xa.get_rt("F511600")["type"][:3] == "货币型"
    assert xa.get_rt("F003816")["market"] == "CN"


@pytest.mark.local
def test_get_zzindex():
    assert len(xa.get_daily("ZZH30533")) > 100


def test_get_gzindex():
    df = xa.get_daily("GZB30018", start="20200202", end="20200204")
    assert round(df.iloc[-1]["close"], 1) == 107.4


def test_get_hzindex():
    assert len(xa.get_daily("HZ999002")) > 100


@pytest.mark.skip(reason="TODO: esunny website redesigned, csv path is 404")
def test_get_es():
    df = xa.get_daily("ESCI000302", start="20190419", end="2019/04/22")
    assert round(df.iloc[-1]["settlement"], 2) == 1074.80


@pytest.mark.skip(reason="TODO: ycharts is behind AWS WAF javascript challenge")
def test_get_ycharts():
    # ycharts 可能有时也需要代理了。。。。
    d = xa.get_daily(code="yc-companies/DBP", start="20240401", end="20240405")
    assert round(d.iloc[0]["close"], 4) == 54.0

    d = xa.get_daily(
        code="yc-companies/DBP/net_asset_value", start="20240401", end="20240405"
    )
    assert round(d.iloc[0]["close"], 4) == 53.85

    d = xa.get_daily(code="yc-indices/^SPGSCICO", start="20240401", end="20240405")
    assert round(d.iloc[0]["close"], 4) == 458.7854

    d = xa.get_daily(
        code="yc-indices/^SPGSCICO/total_return_forward_adjusted_price",
        start="20240401",
        end="20240405",
    )
    assert round(d.iloc[0]["close"], 4) == 485.934

    d = xa.get_daily("yc-indicators/I:CPPI")

    # yc realtime is failed: get_rt HTML DOM structure for YCharts changed ("ycn-quickflows-menu" removed)
    # assert xa.get_rt("yc-companies/DBO")["currency"] == "USD"


@pytest.mark.local
def test_get_bond_rates():
    df = xa.get_daily("B-AA+.3", end="2020-05-17")
    assert df.iloc[-1]["close"] == 2.7743


def test_get_ttjj_rt_oversea():
    r = xa.get_rt("F968012")
    assert r["name"] == "中银香港高息债"


def test_ttjj_oversea_daily():
    df = xa.get_daily("F968054", start="2019-05-01", end="20190606")
    assert df.iloc[-1]["close"] == 10.18


def test_get_futu_retired():
    with pytest.raises(xa.exceptions.ParserFailure):
        xa.get_daily("fu-03690.HK", start="2021-01-01")


def test_jq_auth_in_xalpha_home(tmp_path, monkeypatch):
    pv = xa.provider
    monkeypatch.setattr(pv, "xalpha_home", str(tmp_path / "xh"))
    monkeypatch.setattr(pv, "jq_source", True)
    monkeypatch.setattr(pv, "jq_auth", getattr(pv, "jq_auth", False), raising=False)
    calls = []
    monkeypatch.setattr(pv, "auth", lambda u, p: calls.append((u, p)), raising=False)
    assert pv.set_jq_data("user", "pswd", persistent=True)
    assert (tmp_path / "xh" / "jq_auth.txt").exists()
    assert pv.set_jq_data()
    assert calls == [("user", "pswd"), ("user", "pswd")]
