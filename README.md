# acikpiyasa

[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](pyproject.toml)
[![PyPI](https://img.shields.io/pypi/v/acikpiyasa)](https://pypi.org/project/acikpiyasa/)
[![Test](https://github.com/efebulbul/acikpiyasa/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/efebulbul/acikpiyasa/actions/workflows/test.yml)
[![Kaynaklar](https://github.com/efebulbul/acikpiyasa/actions/workflows/live.yml/badge.svg)](https://github.com/efebulbul/acikpiyasa/actions/workflows/live.yml)
[![Lisans](https://img.shields.io/badge/lisans-MIT-blue)](LICENSE)

TEFAS fonları, KAP bildirimleri ve TCMB döviz kurları için sade bir Python istemcisi.
Bağımlılığı yok, API anahtarı istemez, tarayıcı çalıştırmaz.

```python
from acikpiyasa import TEFAS, KAP, TCMB

TEFAS().price("AFT")               # FundPrice(code='AFT', date=..., price=...)
TCMB().rate("USD").value           # 1 doların TL karşılığı
KAP().dividends("TUPRS")           # son bir yılın kâr payı bildirimleri
```

> **Resmî değildir ve veri dağıtmaz.** TEFAS, KAP, TCMB ve Borsa İstanbul ile bağlantısı yoktur.
> Kişisel projeler, eğitim ve araştırma için tasarlanmıştır. Ticari kullanım için
> [Kullanım ve sorumluluk](#kullanım-ve-sorumluluk) bölümüne bakın. Yatırım tavsiyesi değildir.
>
> *Unofficial; distributes no data. Intended for personal, educational and research use.
> Not affiliated with TEFAS, KAP, CBRT or Borsa Istanbul. Not investment advice.*

## Kurulum

```bash
pip install acikpiyasa
```

Python 3.9 ve üstü. DataFrame isterseniz pandas'ı da kurun: `pip install pandas`.

## Kapsam

| | Kaynak | Ne verir |
|---|---|---|
| `TEFAS` | tefas.gov.tr | Yatırım, emeklilik ve borsa yatırım fonları; getiriler, risk değeri, 5 yıla kadar fiyat geçmişi |
| `KAP` | kap.org.tr | BIST şirketlerinin ve fonların bildirimleri, kâr payı bildirimleri |
| `TCMB` | tcmb.gov.tr | Gösterge döviz kurları, bugün ve geçmiş günler |

**Hisse fiyatı yok.** BIST ve yabancı borsa fiyatları gecikmeli olsa bile lisans gerektirir;
bu kütüphane fiyat verisi dağıtmaz. Lisanslı bir sağlayıcınız varsa
[`PriceProvider`](#kendi-fiyat-sağlayıcınız) ile bağlayabilirsiniz.

## Kullanım

### Fonlar

```python
from acikpiyasa import TEFAS, FundKind

tefas = TEFAS()

tefas.price("AFT")                           # son fiyat
tefas.price("AFT", on="2026-06-15")          # o gün ya da önceki ilk işlem günü
tefas.history("AFT", start="2026-01-01")     # eskiden yeniye fiyat listesi

fonlar = tefas.funds(FundKind.PENSION)       # bütün emeklilik fonları
en_iyi = max(fonlar, key=lambda f: f.returns.get("1y", 0))
en_iyi.code, en_iyi.risk, en_iyi.returns["1y"]
```

### KAP bildirimleri

```python
from acikpiyasa import KAP

kap = KAP()

for d in kap.disclosures("THYAO", start="2026-11-01"):
    print(d.published_at, d.title, d.url)

kap.dividends("TUPRS")                       # kâr payı dağıtım bildirimleri
kap.fund_disclosures("AFT", start="2025-01-01")
```

### Döviz kurları

```python
from acikpiyasa import TCMB

tcmb = TCMB()
tcmb.rate("USD")                             # bugünkü bülten
tcmb.rate("EUR", on="2026-01-03")            # cumartesi → cuma bülteni
tcmb.rate("JPY").value                       # birim (100) hesaba katılmış, 1 yenin TL karşılığı
```

### pandas

```python
from acikpiyasa import TEFAS, to_frame

df = to_frame(TEFAS().history("AFT", start="2025-01-01"))
```

### Komut satırı

```bash
acikpiyasa fon AFT --gun 10
acikpiyasa fonlar --tur EMK --sirala 1y --ilk 5
acikpiyasa kur USD
acikpiyasa kap THYAO --gun 14
```

## Hatalar

Bütün hatalar `AcikPiyasaError`'dan türer:

| Hata | Ne zaman |
|---|---|
| `NotFoundError` | Kod kaynakta yok. Kodu `e.code`'da bulursunuz. |
| `RateLimitError` | Kaynak istek sınırına ulaşıldığını bildirdi. Bekleme süresi `e.retry_after`'da. |
| `SourceError` | Bağlantı hatası ya da kaynak biçimi değişmiş. URL `e.url`'de, HTTP kodu `e.status`'ta. |

```python
from acikpiyasa import TEFAS, NotFoundError, RateLimitError

try:
    TEFAS().price("YOKBOYLEFON")
except NotFoundError as e:
    print("bulunamadı:", e.code)
except RateLimitError as e:
    print(f"{e.retry_after or 60} sn sonra tekrar deneyin")
```

## Kaynaklara saygı

Varsayılan davranış kaynakları yormamak üzerine kurulu:

- İstekler `acikpiyasa/<sürüm>` User-Agent'ıyla gider; tarayıcı taklidi yapılmaz.
- Aynı host'a istekler arasında en az 1 saniye beklenir. `TEFAS()`, `KAP()` ve `TCMB()` tek bir
  bağlantı katmanını paylaşır; kaç nesne oluşturursanız oluşturun bu bekleme ortaktır.
- Yanıtlar 5 dakika önbellekte tutulur; taze veri için `refresh=True` verin.
- 429 ve 503 yanıtlarında `Retry-After`'a uyularak en çok 2 kez yeniden denenir.

```python
from acikpiyasa import TEFAS, HttpClient

TEFAS(http=HttpClient(cache_ttl=3600))       # önbelleği uzatmak serbest; aralığı kısaltmayın
```

Toplu veri gerekiyorsa kaynakların resmî kanallarını kullanın.

## Bilinen sınırlar

| Kaynak | Sınır |
|---|---|
| TEFAS | Fiyat geçmişi en çok 5 yıl. Kısa sürede çok istekte geçici engel gelebilir. Veri merkezi IP'lerinden erişim engellenebilir. |
| KAP | Fon bildirimlerinde yalnızca yatırım fonları ("YF") sorgulanabiliyor. Yıl aşan aralıklar kütüphanede yıl yıl bölünür. |
| TCMB | Bülten iş günlerinde 15:30 civarı yayımlanır; öncesinde bugünkü dosya bir önceki günü gösterir. |

TEFAS ve KAP'ın belgelenmiş API'si yoktur; istemci sitelerin kendi kullandığı uç noktaları
okur. Bir site değişirse `SourceError` alırsınız. Lütfen bir [sorun kaydı](https://github.com/efebulbul/acikpiyasa/issues) açın.

## Kendi fiyat sağlayıcınız

```python
from acikpiyasa import PriceProvider, Quote

class Saglayicim(PriceProvider):
    name = "saglayicim"

    def quote(self, symbol: str) -> Quote:
        ...  # lisanslı API'nizi çağırın
```

Tam örnek: [examples/kendi_saglayicin.py](examples/kendi_saglayicin.py).

## Geliştirme

```bash
pip install -e ".[dev]"
pytest               # çevrimdışı testler, ağa çıkmaz
pytest -m live       # gerçek kaynaklara istek atan testler
```

## Kullanım ve sorumluluk

**Bu proje bir veri dağıtıcısı değildir.** Depoda ve pakette hiçbir veri bulunmaz. Kütüphane,
kurduğunuz bilgisayardan doğrudan kaynağa istek atan bir araçtır; veriyi siz, kendi adınıza
çekersiniz.

- **Kişisel kullanım için tasarlandı.** Kişisel projeler, öğrenme, araştırma ve portföy takibi
  bu kütüphanenin amacıdır.
- **Ticari kullanım sizin sorumluluğunuzdadır.** Çekilen veriyi bir ürüne, uygulamaya ya da
  ücretli bir hizmete koymadan önce ilgili kaynağın (Takasbank/TEFAS, KAP, TCMB) kullanım
  koşullarını okuyun; gerekiyorsa izin ya da lisans alın.
- **Veriyi toplu olarak yeniden yayımlamayın.** Kaynaklardan sistematik olarak veri çekip
  kendi veri setiniz ya da API'niz olarak sunmak, kaynakların haklarını ihlal edebilir.
- **Doğruluk garanti edilmez.** Veriler kaynaktan geldiği gibidir; gecikmeli, eksik ya da hatalı
  olabilir. Yatırım kararlarınızda tek dayanak olarak kullanmayın.

Kaynak kuruluşlardan biri bir modülün kaldırılmasını isterse, o modül kaldırılır. İletişim için
bir [sorun kaydı](https://github.com/efebulbul/acikpiyasa/issues) açabilirsiniz.

## Lisans

Kod [MIT](LICENSE) lisanslıdır. Lisans yalnızca kodu kapsar; verinin hakları kaynaklarına aittir.
