from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Dict, Optional, Tuple


class FundKind(str, Enum):
    """TEFAS fon türleri."""

    INVESTMENT = "YAT"       # yatırım fonu
    PENSION = "EMK"          # emeklilik fonu
    EXCHANGE_TRADED = "BYF"  # borsa yatırım fonu


@dataclass(frozen=True)
class Fund:
    code: str
    name: str
    kind: FundKind
    category: Optional[str] = None
    risk: Optional[int] = None
    returns: Dict[str, float] = field(default_factory=dict)
    """Dönemsel getiri, yüzde: "1a", "3a", "6a", "yb" (yılbaşından), "1y", "3y", "5y"."""


@dataclass(frozen=True)
class FundPrice:
    code: str
    date: date
    price: float


@dataclass(frozen=True)
class Disclosure:
    index: int
    published_at: datetime
    subject: str
    summary: str
    codes: Tuple[str, ...]
    url: str

    @property
    def title(self) -> str:
        """Özet varsa özet (genelde daha açıklayıcı), yoksa konu."""
        return self.summary or self.subject

    @property
    def is_dividend(self) -> bool:
        subject = self.subject.replace("I", "ı").replace("İ", "i").lower()
        return "kar payı dağıtım" in subject or "kâr payı dağıtım" in subject


@dataclass(frozen=True)
class ExchangeRate:
    code: str
    name: str
    date: date
    unit: int
    forex_buying: Optional[float]
    forex_selling: Optional[float]
    banknote_buying: Optional[float]
    banknote_selling: Optional[float]

    @property
    def value(self) -> Optional[float]:
        """1 birimin TL karşılığı (döviz satış / birim). JPY gibi 100'lük kurlarda da doğru sonuç verir."""
        return self.forex_selling / self.unit if self.forex_selling is not None else None


@dataclass(frozen=True)
class Quote:
    symbol: str
    price: float
    currency: str
    as_of: datetime
    source: str
