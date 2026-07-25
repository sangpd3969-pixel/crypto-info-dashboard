import requests

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
HEADERS = {"User-Agent": "Mozilla/5.0"}

SYMBOLS = [
    ("S&P500", "^GSPC"),
    ("나스닥", "^IXIC"),
    ("금(Gold)", "GC=F"),
    ("달러인덱스(DXY)", "DX-Y.NYB"),
    ("미국 10년물 국채금리", "^TNX"),
    ("VIX(공포지수)", "^VIX"),
]


def fetch_macro_snapshot():
    """Returns free market-wide context (stocks, gold, dollar, yields, VIX) from
    Yahoo Finance's public chart endpoint. Skips any symbol that fails rather than
    failing the whole snapshot."""
    snapshot = []
    for name, symbol in SYMBOLS:
        try:
            resp = requests.get(
                YAHOO_CHART_URL.format(symbol=symbol),
                params={"range": "5d", "interval": "1d"},
                headers=HEADERS,
                timeout=10,
            )
            resp.raise_for_status()
            meta = resp.json()["chart"]["result"][0]["meta"]
            price = meta["regularMarketPrice"]
            prev_close = meta["chartPreviousClose"]
            change_pct = round((price - prev_close) / prev_close * 100, 2)
        except Exception:
            continue

        snapshot.append({
            "name": name,
            "price": round(price, 2),
            "change_pct": change_pct,
        })

    return snapshot
