"""Lisanslı bir fiyat sağlayıcısını bağlama örneği.

URL ve alan adları temsilîdir; sağlayıcınızın belgelerine göre değiştirin.
API anahtarını koda yazmayın, ortam değişkeninden okuyun.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone

from acikpiyasa import NotFoundError, PriceProvider, Quote


class Saglayicim(PriceProvider):
    name = "saglayicim"

    def __init__(self) -> None:
        self.api_key = os.environ["SAGLAYICI_API_KEY"]

    def quote(self, symbol: str) -> Quote:
        req = urllib.request.Request(
            f"https://api.ornek-saglayici.com/v1/quote/{symbol}",
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(req, timeout=15) as res:
            data = json.load(res)
        if "price" not in data:
            raise NotFoundError(f"Fiyat yok: {symbol}", code=symbol)
        return Quote(symbol=symbol, price=float(data["price"]), currency=data.get("currency", "TRY"),
                     as_of=datetime.now(timezone.utc), source=self.name)


if __name__ == "__main__":
    print(Saglayicim().quote("THYAO"))
