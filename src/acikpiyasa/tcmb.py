"""TCMB: Merkez Bankası'nın resmî gösterge döviz kurları.

Kurlar iş günlerinde 15:30 civarı yayımlanır. Hafta sonu ve tatil günleri için arşivde dosya
yoktur; istemci önceki ilk iş gününe kendiliğinden geri gider. API anahtarı gerekmez.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Dict, Optional

from ._http import DateLike, HttpClient, as_date, default_client
from .errors import NotFoundError, SourceError
from .models import ExchangeRate

TODAY = "https://www.tcmb.gov.tr/kurlar/today.xml"
ARCHIVE = "https://www.tcmb.gov.tr/kurlar/{d:%Y%m}/{d:%d%m%Y}.xml"


class TCMB:
    """
    >>> tcmb = TCMB()
    >>> tcmb.rate("USD").value
    >>> tcmb.rates(on="2026-01-02")
    """

    def __init__(self, http: Optional[HttpClient] = None) -> None:
        self.http = http or default_client()

    def rates(self, on: Optional[DateLike] = None, *, refresh: bool = False) -> Dict[str, ExchangeRate]:
        """Bütün kurlar, döviz koduna göre. `on` verilmezse bugünkü bülten."""
        day = as_date(on)
        if day is None:
            return parse_rates(self.http.get(TODAY, refresh=refresh))
        for back in range(10):
            try:
                return parse_rates(self.http.get(ARCHIVE.format(d=day - timedelta(days=back)), refresh=refresh))
            except SourceError as e:
                if e.status != 404:
                    raise
        raise NotFoundError(f"{day} ve önceki 10 gün için TCMB bülteni yok")

    def rate(self, code: str, on: Optional[DateLike] = None) -> ExchangeRate:
        """Tek bir kur: rate("USD"), rate("EUR", on="2026-01-02")."""
        rate = self.rates(on).get(code.upper())
        if rate is None:
            raise NotFoundError(f"TCMB listesinde yok: {code}", code=code)
        return rate


def parse_rates(xml: bytes) -> Dict[str, ExchangeRate]:
    try:
        root = ET.fromstring(xml)
        day = datetime.strptime(root.get("Tarih", ""), "%d.%m.%Y").date()
    except (ET.ParseError, ValueError) as e:
        raise SourceError("TCMB beklenmeyen bir yanıt döndürdü; kaynak biçimi değişmiş olabilir") from e
    rates = {}
    for cur in root.iter("Currency"):
        code = cur.get("CurrencyCode") or cur.get("Kod")
        if code:
            rates[code] = ExchangeRate(
                code=code, name=(cur.findtext("Isim") or "").strip(), date=day,
                unit=int(_num(cur.findtext("Unit")) or 1),
                forex_buying=_num(cur.findtext("ForexBuying")),
                forex_selling=_num(cur.findtext("ForexSelling")),
                banknote_buying=_num(cur.findtext("BanknoteBuying")),
                banknote_selling=_num(cur.findtext("BanknoteSelling")),
            )
    return rates


def _num(text: Optional[str]) -> Optional[float]:
    try:
        return float(text) if text and text.strip() else None
    except ValueError:
        return None
