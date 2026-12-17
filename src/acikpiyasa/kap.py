"""KAP: BIST şirketlerinin ve fonların bildirimleri.

KAP'ın belgelenmiş bir API'si yoktur; istemci kap.org.tr'nin kendi kullandığı uç noktaları
okur. Bildirimler kamuya açıktır, içerik hakları bildirimi yapan kuruluşa aittir.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ._http import DateLike, HttpClient, as_date, default_client, expect
from .errors import NotFoundError
from .models import Disclosure

BASE = "https://www.kap.org.tr/tr/api/"
PAGE = "https://www.kap.org.tr/tr/Bildirim/"


class KAP:
    """
    >>> kap = KAP()
    >>> kap.disclosures("THYAO", start="2026-11-01")
    >>> kap.dividends("TUPRS")
    >>> kap.fund_disclosures("AFT")
    """

    def __init__(self, http: Optional[HttpClient] = None) -> None:
        self.http = http or default_client()
        self._ids: Dict[Tuple[str, str], str] = {}

    def disclosures(self, code: str, start: Optional[DateLike] = None, end: Optional[DateLike] = None,
                    *, refresh: bool = False) -> List[Disclosure]:
        """Şirket bildirimleri, yeniden eskiye. Varsayılan: son 30 gün."""
        start_d, end_d = _range(start, end, days=30)
        body = {
            "fromDate": start_d.isoformat(), "toDate": end_d.isoformat(),
            "memberType": "IGS", "mkkMemberOidList": [self._id(code, "C")],
            "inactiveMkkMemberOidList": [], "disclosureClass": "", "subjectList": [], "isLate": "",
            "mainSector": "", "sector": "", "subSector": "", "marketOid": "", "index": "",
            "bdkReview": "", "bdkMemberOidList": [], "year": "", "term": "", "ruleType": "",
            "period": "", "fromSrc": False, "srcCategory": "", "disclosureIndexList": [],
        }
        rows = self._post("disclosure/members/byCriteria", body, refresh)
        # şirket sorgusunda Borsa'nın genel duyuruları da gelir; yalnızca bu kodu taşıyanlar kalır
        return parse_disclosures(rows, only_code=code)

    def dividends(self, code: str, start: Optional[DateLike] = None, end: Optional[DateLike] = None) -> List[Disclosure]:
        """Kâr payı dağıtım bildirimleri. Varsayılan: son 1 yıl."""
        start_d, end_d = _range(start, end, days=365)
        return [d for d in self.disclosures(code, start_d, end_d) if d.is_dividend]

    def fund_disclosures(self, code: str, start: Optional[DateLike] = None, end: Optional[DateLike] = None,
                         *, refresh: bool = False) -> List[Disclosure]:
        """Yatırım fonu bildirimleri. Yıl aşan aralıklar KAP'ta hata verdiği için yıl yıl sorgulanır."""
        start_d, end_d = _range(start, end, days=30)
        fund_id, items = self._id(code, "F"), []
        for chunk_start, chunk_end in _by_year(start_d, end_d):
            body = {
                "fromDate": chunk_start.isoformat(), "toDate": chunk_end.isoformat(),
                "fundTypeList": ["YF"], "mkkMemberOidList": [], "fundOidList": [fund_id],
                "passiveFundOidList": [], "disclosureClass": "", "isLate": "", "subjectList": [],
                "discIndex": [], "fromSrc": False, "srcCategory": "",
            }
            items += parse_disclosures(self._post("disclosure/funds/byCriteria", body, refresh))
        return sorted(items, key=lambda d: d.published_at, reverse=True)

    def _id(self, code: str, kind: str) -> str:
        key = (kind, code.upper())
        if key not in self._ids:
            groups = self._post("search/combined", {"keyword": code}, refresh=False)
            results = [r for g in groups if isinstance(g, dict)
                       for r in (g.get("results") or []) if isinstance(r, dict)]
            match = next((r for r in results
                          if str(r.get("cmpOrFundCode", "")).upper() == code.upper()
                          and r.get("searchType") == kind and r.get("memberOrFundOid")), None)
            if not match:
                raise NotFoundError(f"KAP'ta yok: {code}", code=code)
            self._ids[key] = str(match["memberOrFundOid"])
        return self._ids[key]

    def _post(self, path: str, body: Dict[str, Any], refresh: bool) -> List[Any]:
        return expect(self.http.post_json(BASE + path, body, refresh=refresh) or [], list, "KAP")


def parse_disclosures(rows: Iterable[Dict[str, Any]], only_code: Optional[str] = None) -> List[Disclosure]:
    items = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        index = row.get("disclosureIndex")
        try:
            published = datetime.strptime(str(row.get("publishDate")), "%d.%m.%Y %H:%M:%S")
        except ValueError:
            continue
        codes = tuple(str(row.get("stockCodes") or "").upper().replace(",", " ").split())
        if not isinstance(index, int) or (only_code and only_code.upper() not in codes):
            continue
        items.append(Disclosure(
            index=index, published_at=published,
            subject=str(row.get("subject") or "").strip(),
            summary=str(row.get("summary") or "").strip(),
            codes=codes, url=f"{PAGE}{index}",
        ))
    return sorted(items, key=lambda d: d.published_at, reverse=True)


def _range(start: Optional[DateLike], end: Optional[DateLike], days: int) -> Tuple[date, date]:
    end_d = as_date(end) or date.today()
    return as_date(start) or end_d - timedelta(days=days), end_d


def _by_year(start: date, end: date) -> List[Tuple[date, date]]:
    chunks = []
    while start <= end:
        chunk_end = min(end, date(start.year, 12, 31))
        chunks.append((start, chunk_end))
        start = chunk_end + timedelta(days=1)
    return chunks
