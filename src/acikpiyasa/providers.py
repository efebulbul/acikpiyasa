"""Hisse fiyatı için takılabilir arayüz.

BIST ve yabancı borsa fiyatları lisans gerektirdiği için kütüphanede yoktur. Lisanslı bir
sağlayıcınız varsa `PriceProvider`'ı uygulayın; kütüphane fiyat verisi dağıtmaz.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, Iterable

from .errors import NotFoundError
from .models import Quote


class PriceProvider(ABC):
    """Yalnızca `quote` zorunludur."""

    name = "custom"

    @abstractmethod
    def quote(self, symbol: str) -> Quote:
        """Sembolün son fiyatı; bulunamazsa NotFoundError."""

    def quotes(self, symbols: Iterable[str]) -> Dict[str, Quote]:
        """Toplu fiyat. Sağlayıcınız toplu sorgu destekliyorsa ezin."""
        return {s: self.quote(s) for s in symbols}


class StaticProvider(PriceProvider):
    """Elle verilen fiyatlar; testler ve örnekler için."""

    name = "static"

    def __init__(self, prices: Dict[str, float], currency: str = "TRY") -> None:
        self.prices = {k.upper(): v for k, v in prices.items()}
        self.currency = currency

    def quote(self, symbol: str) -> Quote:
        if symbol.upper() not in self.prices:
            raise NotFoundError(f"Fiyat yok: {symbol}", code=symbol)
        return Quote(symbol=symbol.upper(), price=self.prices[symbol.upper()], currency=self.currency,
                     as_of=datetime.now(timezone.utc), source=self.name)
