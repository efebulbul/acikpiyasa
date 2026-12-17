from __future__ import annotations

from typing import Optional


class AcikPiyasaError(Exception):
    """Kütüphanenin bütün hatalarının tabanı."""


class SourceError(AcikPiyasaError):
    """Kaynağa ulaşılamadı ya da yanıt beklenen biçimde değil."""

    def __init__(self, message: str, *, url: Optional[str] = None, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.url = url
        self.status = status


class RateLimitError(SourceError):
    """Kaynak istek sınırına ulaşıldığını bildirdi. `retry_after` saniye bekleyip yeniden deneyin."""

    def __init__(self, message: str, *, url: Optional[str] = None, retry_after: Optional[float] = None) -> None:
        super().__init__(message, url=url, status=429)
        self.retry_after = retry_after


class NotFoundError(AcikPiyasaError):
    """İstenen kod kaynakta yok."""

    def __init__(self, message: str, *, code: Optional[str] = None) -> None:
        super().__init__(message)
        self.code = code
