from acikpiyasa import KAP, TCMB, TEFAS, FundKind

tefas = TEFAS()
print(tefas.price("AFT"))

print("\nSon bir yılın en iyi 5 hisse senedi fonu")
funds = [f for f in tefas.funds(FundKind.INVESTMENT) if "1y" in f.returns]
for f in sorted(funds, key=lambda f: f.returns["1y"], reverse=True)[:5]:
    print(f"  {f.code:<4} {f.returns['1y']:>7.1f}%  {f.name}")

usd = TCMB().rate("USD")
print(f"\nUSD/TRY {usd.value:.4f} ({usd.date})")

print("\nTHYAO son bildirimler")
for d in KAP().disclosures("THYAO")[:5]:
    print(f"  {d.published_at:%d.%m} {d.title}")
