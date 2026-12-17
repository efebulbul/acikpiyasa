"""Gerçek kaynaklara istek atar; yalnızca `pytest -m live` ile çalışır."""
import pytest

from acikpiyasa import KAP, TCMB, TEFAS

pytestmark = pytest.mark.live


def test_tefas():
    assert TEFAS().price("AFT").price > 0


def test_kap():
    assert all(d.url.startswith("https://www.kap.org.tr/") for d in KAP().disclosures("THYAO"))


def test_tcmb():
    assert TCMB().rate("USD").value > 0
