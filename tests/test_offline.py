import http.client
import urllib.request
from datetime import date, timedelta

import pytest

from acikpiyasa import KAP, TCMB, TEFAS, FundKind, HttpClient, NotFoundError, SourceError, StaticProvider
from acikpiyasa.__main__ import main
from acikpiyasa.kap import _by_year
from acikpiyasa.tcmb import parse_rates

from .conftest import FakeHttp

TODAY = date.today()


def d(days_ago):
    return (TODAY - timedelta(days=days_ago)).isoformat()


FUND_ROWS = {"resultList": [
    {"fonKodu": "AFT", "fonUnvan": "AK PORTFÖY YENİ TEKNOLOJİLER ", "fonTurAciklama": "Hisse Senedi Fonu",
     "riskDegeri": "6", "getiri1a": 3.2, "getiri1y": 41.5},
    {"fonKodu": None, "fonUnvan": "kodsuz satır"},
    {"fonKodu": "XYZ", "fonUnvan": "Riski bozuk", "riskDegeri": "9"},
]}

PRICE_ROWS = {"resultList": [
    {"tarih": d(2), "fiyat": 1.20},
    {"tarih": d(5), "fiyat": 1.18},
    {"tarih": d(1), "fiyat": 0},        # fiyatı olmayan gün atlanır
    {"tarih": d(40), "fiyat": 1.00},    # varsayılan 30 günün dışında
]}


# TEFAS

def test_funds_parses_and_skips_bad_rows():
    funds = TEFAS(http=FakeHttp({"fonGetiriBazliBilgiGetir": FUND_ROWS})).funds("YAT")
    assert [f.code for f in funds] == ["AFT", "XYZ"]
    aft = funds[0]
    assert aft.name == "AK PORTFÖY YENİ TEKNOLOJİLER"
    assert aft.kind is FundKind.INVESTMENT and aft.risk == 6 and aft.category == "Hisse Senedi Fonu"
    assert aft.returns == {"1a": 3.2, "1y": 41.5}
    assert funds[1].risk is None


def test_funds_rejects_unknown_kind():
    with pytest.raises(ValueError):
        TEFAS(http=FakeHttp({})).funds("HISSE")


def test_history_filters_range_and_sorts():
    prices = TEFAS(http=FakeHttp({"fonFiyatBilgiGetir": PRICE_ROWS})).history("aft")
    assert [p.price for p in prices] == [1.18, 1.20]
    assert prices[0].code == "AFT"


def test_history_picks_smallest_covering_period():
    http = FakeHttp({"fonFiyatBilgiGetir": PRICE_ROWS})
    TEFAS(http=http).history("AFT", start=TODAY - timedelta(days=240))
    assert http.calls[-1][1]["periyod"] == 12


def test_price_on_falls_back_to_previous_day():
    t = TEFAS(http=FakeHttp({"fonFiyatBilgiGetir": PRICE_ROWS}))
    assert t.price("AFT").price == 1.20
    assert t.price("AFT", on=d(3)).price == 1.18
    with pytest.raises(NotFoundError) as e:
        t.price("AFT", on=d(20))
    assert e.value.code == "AFT"


# KAP

KAP_SEARCH = [{"results": [
    {"cmpOrFundCode": "THYAOX", "searchType": "C", "memberOrFundOid": "yanlis"},
    {"cmpOrFundCode": "THYAO", "searchType": "C", "memberOrFundOid": "oid-thy"},
]}]
KAP_ROWS = [
    {"disclosureIndex": 1, "publishDate": "10.12.2026 18:01:00",
     "subject": "KAR PAYI DAĞITIM İŞLEMLERİNE İLİŞKİN BİLDİRİM", "summary": "", "stockCodes": "THYAO"},
    {"disclosureIndex": 2, "publishDate": "12.12.2026 09:35:22", "subject": "Özel Durum Açıklaması (Genel)",
     "summary": "Kasım 2026 Trafik Sonuçları", "stockCodes": "THYAO, PGSUS"},
    {"disclosureIndex": 3, "publishDate": "11.12.2026 10:00:00", "subject": "Borsa duyurusu", "stockCodes": ""},
    {"disclosureIndex": 4, "publishDate": "bozuk", "subject": "x", "stockCodes": "THYAO"},
]


def test_disclosures_keep_only_this_company_newest_first():
    kap = KAP(http=FakeHttp({"search/combined": KAP_SEARCH, "members/byCriteria": KAP_ROWS}))
    items = kap.disclosures("thyao")
    assert [x.index for x in items] == [2, 1]
    assert items[0].title == "Kasım 2026 Trafik Sonuçları" and items[0].codes == ("THYAO", "PGSUS")
    assert items[1].title.startswith("KAR PAYI") and items[1].url.endswith("/Bildirim/1")
    assert [x.index for x in kap.dividends("THYAO")] == [1]


def test_company_id_is_cached():
    http = FakeHttp({"search/combined": KAP_SEARCH, "members/byCriteria": KAP_ROWS})
    kap = KAP(http=http)
    kap.disclosures("THYAO")
    kap.disclosures("THYAO")
    assert sum("search/combined" in url for url, _ in http.calls) == 1
    assert http.calls[1][1]["mkkMemberOidList"] == ["oid-thy"]


def test_unknown_company():
    with pytest.raises(NotFoundError):
        KAP(http=FakeHttp({"search/combined": [{"results": []}]})).disclosures("YOKBU")


def test_fund_disclosures_split_by_year():
    search = [{"results": [{"cmpOrFundCode": "AFT", "searchType": "F", "memberOrFundOid": "oid-aft"}]}]
    http = FakeHttp({"search/combined": search, "funds/byCriteria": []})
    KAP(http=http).fund_disclosures("AFT", start="2024-11-01", end="2026-02-01")
    ranges = [(b["fromDate"], b["toDate"]) for url, b in http.calls if "funds/byCriteria" in url]
    assert ranges == [("2024-11-01", "2024-12-31"), ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-02-01")]


def test_by_year_single_year():
    assert _by_year(date(2026, 3, 1), date(2026, 3, 5)) == [(date(2026, 3, 1), date(2026, 3, 5))]


# TCMB

def test_today(fixture):
    rates = TCMB(http=FakeHttp({"today.xml": fixture("tcmb_today.xml")})).rates()
    assert rates["USD"].forex_selling == 42.2001 and rates["USD"].date == date(2026, 12, 16)
    assert rates["JPY"].unit == 100 and rates["JPY"].value == pytest.approx(0.273)
    assert rates["JPY"].banknote_buying is None


def test_archive_walks_back_over_weekend(fixture):
    # 13.12.2026 pazar, 12.12 cumartesi → 11.12 cuma
    http = FakeHttp({"11122026.xml": fixture("tcmb_today.xml"), "13122026": 404, "12122026": 404})
    assert TCMB(http=http).rate("usd", on="2026-12-13").code == "USD"
    assert len(http.calls) == 3


def test_unknown_currency(fixture):
    with pytest.raises(NotFoundError):
        TCMB(http=FakeHttp({"today.xml": fixture("tcmb_today.xml")})).rate("XYZ")


# Diğer

def test_static_provider():
    p = StaticProvider({"thyao": 300.5})
    assert p.quote("THYAO").price == 300.5
    assert set(p.quotes(["THYAO"])) == {"THYAO"}
    with pytest.raises(NotFoundError):
        p.quote("YOK")


def test_cli_reports_errors(monkeypatch, capsys):
    monkeypatch.setattr("acikpiyasa.__main__.TCMB", lambda: TCMB(http=FakeHttp({})))
    assert main(["kur", "USD"]) == 1
    assert "hata:" in capsys.readouterr().err


# Sağlamlık


def test_clients_share_one_http_layer_by_default():
    assert TEFAS().http is TEFAS().http is KAP().http is TCMB().http


class _Response:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.data


def test_cache_is_bounded_and_reused(monkeypatch):
    calls = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout: (calls.append(req.full_url), _Response(b"1"))[1])
    client = HttpClient(min_interval=0, cache_size=2)
    for url in ("https://a/1", "https://a/2", "https://a/1", "https://a/3"):
        client.get(url)
    assert calls == ["https://a/1", "https://a/2", "https://a/3"]   # ikinci /1 önbellekten
    assert len(client._cache) == 2
    client.get("https://a/2")                                        # en eski olarak atılmıştı
    assert calls[-1] == "https://a/2"
    client.get("https://a/3", refresh=True)
    assert calls[-1] == "https://a/3"


def test_dropped_connection_becomes_source_error(monkeypatch):
    def boom(req, timeout):
        raise http.client.RemoteDisconnected("kapandı")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    with pytest.raises(SourceError):
        HttpClient(min_interval=0).get("https://a/x")


@pytest.mark.parametrize("call", [
    lambda: parse_rates(b"<html>bakim</html>"),
    lambda: parse_rates(b"bozuk <xml"),
    lambda: KAP(http=FakeHttp({"search/combined": {"error": "x"}})).disclosures("THYAO"),
    lambda: KAP(http=FakeHttp({"search/combined": KAP_SEARCH, "members/byCriteria": {"error": "x"}})).disclosures("THYAO"),
    lambda: TEFAS(http=FakeHttp({"fonGetiriBazliBilgiGetir": []})).funds(),
    lambda: TEFAS(http=FakeHttp({"fonFiyatBilgiGetir": {"resultList": "x"}})).history("AFT"),
])
def test_unexpected_responses_raise_source_error(call):
    with pytest.raises(SourceError):
        call()


def test_junk_rows_are_skipped():
    rows = {"resultList": ["x", None, {"fonKodu": 5, "fonUnvan": "sayı kod"}, FUND_ROWS["resultList"][0]]}
    assert [f.code for f in TEFAS(http=FakeHttp({"fonGetiriBazliBilgiGetir": rows})).funds()] == ["AFT"]


def test_cli_unknown_currency_message(monkeypatch, capsys, fixture):
    monkeypatch.setattr("acikpiyasa.__main__.TCMB", lambda: TCMB(http=FakeHttp({"today.xml": fixture("tcmb_today.xml")})))
    assert main(["kur", "XYZ"]) == 1
    assert "TCMB listesinde yok: XYZ" in capsys.readouterr().err
