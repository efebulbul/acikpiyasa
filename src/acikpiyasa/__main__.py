"""Komut satırı.

    acikpiyasa fon AFT
    acikpiyasa fonlar --tur EMK --sirala 1y --ilk 10
    acikpiyasa kur USD
    acikpiyasa kap THYAO --gun 14
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from typing import List, Optional

from . import KAP, TCMB, TEFAS, AcikPiyasaError, FundKind, __version__


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="acikpiyasa", description="TEFAS fonları, KAP bildirimleri, TCMB kurları.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    fon = sub.add_parser("fon", help="bir fonun son fiyatları")
    fon.add_argument("kod")
    fon.add_argument("--gun", type=int, default=7)

    fonlar = sub.add_parser("fonlar", help="fon listesi, getiriye göre")
    fonlar.add_argument("--tur", default="YAT", choices=[k.value for k in FundKind])
    fonlar.add_argument("--sirala", default="1y", choices=["1a", "3a", "6a", "yb", "1y", "3y", "5y"])
    fonlar.add_argument("--ilk", type=int, default=10)

    kur = sub.add_parser("kur", help="TCMB gösterge kurları")
    kur.add_argument("kod", nargs="?")
    kur.add_argument("--tarih")

    kap = sub.add_parser("kap", help="bir şirketin KAP bildirimleri")
    kap.add_argument("kod")
    kap.add_argument("--gun", type=int, default=30)

    a = p.parse_args(argv)
    try:
        if a.cmd == "fon":
            for x in TEFAS().history(a.kod, start=date.today() - timedelta(days=a.gun)):
                print(f"{x.date}  {x.price:>12.6f}")
        elif a.cmd == "fonlar":
            funds = sorted((f for f in TEFAS().funds(a.tur) if a.sirala in f.returns),
                           key=lambda f: f.returns[a.sirala], reverse=True)
            for f in funds[:a.ilk]:
                print(f"{f.code:<5} {f.returns[a.sirala]:>8.2f}%  {f.name}")
        elif a.cmd == "kur":
            tcmb = TCMB()
            for r in ([tcmb.rate(a.kod, on=a.tarih)] if a.kod else tcmb.rates(on=a.tarih).values()):
                print(f"{r.code:<4} {r.value or 0:>10.4f}  {r.name}")
        elif a.cmd == "kap":
            for d in KAP().disclosures(a.kod, start=date.today() - timedelta(days=a.gun)):
                print(f"{d.published_at:%d.%m.%Y %H:%M}  {d.title}\n                  {d.url}")
    except AcikPiyasaError as e:
        print(f"hata: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
