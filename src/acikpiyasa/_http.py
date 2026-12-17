"""Ortak HTTP katmanı.

Kaynaklara saygı varsayılandır: kütüphane kendini User-Agent'ta açıkça tanıtır, aynı host'a
istekler arasında `min_interval` saniye bekler, yanıtları `cache_ttl` saniye önbellekte tutar
ve 429/503 yanıtlarında `Retry-After`'a uyarak sınırlı sayıda yeniden dener.

`TEFAS()`, `KAP()` ve `TCMB()` varsayılan olarak tek bir istemciyi paylaşır; böylece kaç nesne
oluşturulursa oluşturulsun bekleme süresi ve önbellek ortak kalır.
"""
from __future__ import annotations

import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from datetime import date, datetime
from typing import Any, Optional, Tuple, Type, TypeVar, Union
from urllib.parse import urlparse

from ._version import __version__
from .errors import RateLimitError, SourceError

USER_AGENT = f"acikpiyasa/{__version__} (+https://github.com/efebulbul/acikpiyasa)"

DateLike = Union[date, str]
T = TypeVar("T")


def as_date(value: Optional[DateLike]) -> Optional[date]:
    """date ya da "YYYY-AA-GG" kabul eder."""
    if value is None or isinstance(value, date):
        return value.date() if isinstance(value, datetime) else value
    return date.fromisoformat(value)


def expect(value: Any, kind: Type[T], source: str) -> T:
    """Kaynaktan gelen yanıtın beklenen türde olduğunu doğrular; değilse SourceError."""
    if not isinstance(value, kind):
        raise SourceError(f"{source} beklenmeyen bir yanıt döndürdü; kaynak biçimi değişmiş olabilir")
    return value


class HttpClient:
    def __init__(
        self,
        *,
        timeout: float = 20.0,
        min_interval: float = 1.0,
        cache_ttl: float = 300.0,
        cache_size: int = 256,
        retries: int = 2,
        user_agent: str = USER_AGENT,
    ) -> None:
        self.timeout = timeout
        self.min_interval = min_interval
        self.cache_ttl = cache_ttl
        self.cache_size = cache_size
        self.retries = retries
        self.user_agent = user_agent
        self._cache: "OrderedDict[Tuple[str, str, Optional[bytes]], Tuple[float, bytes]]" = OrderedDict()
        self._next_slot: dict = {}
        self._lock = threading.Lock()

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def _cached(self, key: Tuple[str, str, Optional[bytes]]) -> Optional[bytes]:
        with self._lock:
            hit = self._cache.get(key)
            if hit is None:
                return None
            if time.monotonic() - hit[0] >= self.cache_ttl:
                del self._cache[key]
                return None
            self._cache.move_to_end(key)
            return hit[1]

    def _store(self, key: Tuple[str, str, Optional[bytes]], data: bytes) -> None:
        with self._lock:
            self._cache[key] = (time.monotonic(), data)
            self._cache.move_to_end(key)
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)

    def _wait_turn(self, host: str) -> None:
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot.get(host, 0.0))
            self._next_slot[host] = slot + self.min_interval
        if slot > now:
            time.sleep(slot - now)

    def request(self, method: str, url: str, *, json_body: Any = None, refresh: bool = False) -> bytes:
        body = json.dumps(json_body).encode("utf-8") if json_body is not None else None
        key = (method, url, body)
        if not refresh:
            cached = self._cached(key)
            if cached is not None:
                return cached

        headers = {"User-Agent": self.user_agent, "Accept-Language": "tr"}
        if body is not None:
            headers.update({"Content-Type": "application/json", "Accept": "application/json"})

        for attempt in range(self.retries + 1):
            self._wait_turn(urlparse(url).netloc)
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as res:
                    data = res.read()
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 503):
                    raise SourceError(f"HTTP {e.code}: {url}", url=url, status=e.code) from e
                retry_after = _retry_after(e.headers.get("Retry-After"))
                if attempt == self.retries:
                    if e.code == 429:
                        raise RateLimitError(f"İstek sınırı: {url}", url=url, retry_after=retry_after) from e
                    raise SourceError(f"HTTP {e.code}: {url}", url=url, status=e.code) from e
                time.sleep(min(retry_after or 2.0 * 2 ** attempt, 60.0))
            except (OSError, http.client.HTTPException) as e:
                # URLError, zaman aşımı, kopan bağlantı (RemoteDisconnected, ConnectionResetError) ...
                raise SourceError(f"Bağlantı kurulamadı: {url} ({e})", url=url) from e

        self._store(key, data)
        return data

    def get(self, url: str, *, refresh: bool = False) -> bytes:
        return self.request("GET", url, refresh=refresh)

    def post_json(self, url: str, body: Any, *, refresh: bool = False) -> Any:
        raw = self.request("POST", url, json_body=body, refresh=refresh)
        try:
            return json.loads(raw)
        except ValueError as e:
            raise SourceError(f"Yanıt JSON değil, kaynak biçimi değişmiş olabilir: {url}", url=url) from e


_default: Optional[HttpClient] = None
_default_lock = threading.Lock()


def default_client() -> HttpClient:
    """Bütün istemcilerin varsayılan olarak paylaştığı HttpClient."""
    global _default
    with _default_lock:
        if _default is None:
            _default = HttpClient()
        return _default


def _retry_after(value: Optional[str]) -> Optional[float]:
    try:
        return float(value) if value else None
    except ValueError:
        return None
