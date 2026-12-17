"""TEFAS: fon listesi, getiriler, fiyat geçmişi.

TEFAS'ın belgelenmiş bir API'si yoktur; istemci tefas.gov.tr'nin kendi kullandığı herkese
açık uç noktaları okur. Fiyat geçmişi en çok 5 yıl geriye gider.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Union

from ._http import DateLike, HttpClient, as_date, default_client, expect
from .errors import NotFoundError
from .models import Fund, FundKind, FundPrice

BASE = "https://www.tefas.gov.tr/api/funds/"

# "periyod" yalnızca sitedeki sabit dönemleri (ay) kabul eder; başka değer sessizce boş döner.
PERIODS = (1, 3, 6, 12, 36, 60)

_RETURNS = {"1a": "getiri1a", "3a": "getiri3a", "6a": "getiri6a", "yb": "getiriyb",
            "1y": "getiri1y", "3y": "getiri3y", "5y": "getiri5y"}
_CATEGORY = ("fonTurAciklama", "FONTURACIKLAMA", "fonTurAdi", "fonTur")


class TEFAS:
    """
    >>> tefas = TEFAS()
    >>> tefas.price("AFT")
    >>> tefas.history("AFT", start="2026-01-01")
    >>> tefas.funds(FundKind.PENSION)
    """

    def __init__(self, http: Optional[HttpClient] = None) -> None:
        self.http = http or default_client()

    def funds(self, kind: Union[FundKind, str] = FundKind.INVESTMENT, *, refresh: bool = False) -> List[Fund]:
        """Bir türdeki bütün fonlar, getirileri ve risk değerleriyle."""
        kind = FundKind(kind)
        body = {
            "dil": "TR", "fonTipi": kind.value, "kurucuKodu": None, "sfonTurKod": None,
            "fonTurAciklama": None, "islem": 1, "fonTurKod": None, "fonGrubu": None,
            **{f"donemGetiri{k}": "1" for k in ("1a", "3a", "6a", "1y", "yb", "3y", "5y")},
            "basTarih": None, "bitTarih": None, "calismaTipi": 2, "getiriOrani": "1",
        }
        return parse_funds(self._rows("fonGetiriBazliBilgiGetir", body, refresh), kind)

    def fund(self, code: str) -> Fund:
        """Tek bir fonun bilgileri; üç fon türünde de arar."""
        for kind in FundKind:
            for f in self.funds(kind):
                if f.code == code.upper():
                    return f
        raise NotFoundError(f"TEFAS'ta fon yok: {code}", code=code)

    def history(self, code: str, start: Optional[DateLike] = None, end: Optional[DateLike] = None,
                *, refresh: bool = False) -> List[FundPrice]:
        """Fiyat geçmişi, eskiden yeniye. Varsayılan: son 30 gün."""
        end_d = as_date(end) or date.today()
        start_d = as_date(start) or end_d - timedelta(days=30)
        months = (date.today().year - start_d.year) * 12 + date.today().month - start_d.month + 1
        period = next((p for p in PERIODS if p >= months), PERIODS[-1])
        body = {"fonKodu": code.upper(), "dil": "TR", "periyod": period}
        prices = parse_prices(self._rows("fonFiyatBilgiGetir", body, refresh), code.upper())
        return [p for p in prices if start_d <= p.date <= end_d]

    def price(self, code: str, on: Optional[DateLike] = None) -> FundPrice:
        """Son fiyat; `on` verilirse o günün ya da önceki ilk işlem gününün fiyatı."""
        day = as_date(on) or date.today()
        prices = self.history(code, start=day - timedelta(days=14), end=day)
        if not prices:
            raise NotFoundError(f"{code} için {day} civarında fiyat yok", code=code)
        return prices[-1]

    def _rows(self, path: str, body: Dict[str, Any], refresh: bool) -> List[Dict[str, Any]]:
        data = expect(self.http.post_json(BASE + path, body, refresh=refresh), dict, "TEFAS")
        return expect(data.get("resultList") or [], list, "TEFAS")


def parse_funds(rows: Iterable[Dict[str, Any]], kind: FundKind) -> List[Fund]:
    funds = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        code, name = row.get("fonKodu"), row.get("fonUnvan")
        if not isinstance(code, str) or not isinstance(name, str) or not code or not name:
            continue
        funds.append(Fund(
            code=code, name=name.strip(), kind=kind,
            category=next((row[k] for k in _CATEGORY if isinstance(row.get(k), str) and row[k]), None),
            risk=_risk(row.get("riskDegeri")),
            returns={k: float(row[src]) for k, src in _RETURNS.items() if isinstance(row.get(src), (int, float))},
        ))
    return funds


def parse_prices(rows: Iterable[Dict[str, Any]], code: str) -> List[FundPrice]:
    prices = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        price, day = row.get("fiyat"), _date(row.get("tarih"))
        if isinstance(price, (int, float)) and price > 0 and day:
            prices.append(FundPrice(code=code, date=day, price=float(price)))
    return sorted(prices, key=lambda p: p.date)


def _date(raw: Any) -> Optional[date]:
    text = str(raw or "")[:10]
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def _risk(raw: Any) -> Optional[int]:
    try:
        level = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return level if 1 <= level <= 7 else None
