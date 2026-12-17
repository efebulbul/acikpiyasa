"""acikpiyasa — Türkiye yatırım verisi için açık kaynak istemci.

Resmî değildir; TEFAS, KAP, TCMB ve Borsa İstanbul ile bağlantısı yoktur.
Veriler ilgili kaynakların kullanım şartlarına tabidir.
"""
from ._frame import to_frame
from ._http import HttpClient
from ._version import __version__
from .errors import AcikPiyasaError, NotFoundError, RateLimitError, SourceError
from .kap import KAP
from .models import Disclosure, ExchangeRate, Fund, FundKind, FundPrice, Quote
from .providers import PriceProvider, StaticProvider
from .tcmb import TCMB
from .tefas import TEFAS

__all__ = [
    "TEFAS", "KAP", "TCMB",
    "Fund", "FundKind", "FundPrice", "Disclosure", "ExchangeRate", "Quote",
    "PriceProvider", "StaticProvider", "HttpClient", "to_frame",
    "AcikPiyasaError", "SourceError", "RateLimitError", "NotFoundError",
    "__version__",
]
