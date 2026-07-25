import requests

FAPI_BASE = "https://fapi.binance.com"


class OnchainDataError(Exception):
    pass


def fetch_futures_signals(symbol):
    """Fetches free Binance Futures market signals used as a substitute for
    paid on-chain services (CoinGlass/Glassnode/CryptoQuant): funding rate,
    open interest, long/short account ratios, and taker buy/sell volume."""
    try:
        premium = requests.get(
            f"{FAPI_BASE}/fapi/v1/premiumIndex", params={"symbol": symbol}, timeout=10
        )
        if premium.status_code == 400:
            raise OnchainDataError(f"'{symbol}'은(는) 바이낸스 선물시장에 상장되어 있지 않습니다.")
        if premium.status_code != 200:
            raise OnchainDataError("바이낸스 선물 데이터를 가져오지 못했습니다.")

        open_interest = requests.get(
            f"{FAPI_BASE}/fapi/v1/openInterest", params={"symbol": symbol}, timeout=10
        )
        global_ratio = requests.get(
            f"{FAPI_BASE}/futures/data/globalLongShortAccountRatio",
            params={"symbol": symbol, "period": "1h", "limit": 6},
            timeout=10,
        )
        top_trader_ratio = requests.get(
            f"{FAPI_BASE}/futures/data/topLongShortPositionRatio",
            params={"symbol": symbol, "period": "1h", "limit": 6},
            timeout=10,
        )
        taker_ratio = requests.get(
            f"{FAPI_BASE}/futures/data/takerlongshortRatio",
            params={"symbol": symbol, "period": "1h", "limit": 6},
            timeout=10,
        )
    except requests.RequestException:
        raise OnchainDataError("바이낸스 선물 서버에 연결하지 못했습니다.")

    if not all(r.status_code == 200 for r in (open_interest, global_ratio, top_trader_ratio, taker_ratio)):
        raise OnchainDataError("바이낸스 선물 데이터를 가져오지 못했습니다.")

    premium_data = premium.json()

    return {
        "funding_rate_pct": round(float(premium_data["lastFundingRate"]) * 100, 4),
        "open_interest": float(open_interest.json()["openInterest"]),
        "global_long_short_ratio": [round(float(x["longShortRatio"]), 3) for x in global_ratio.json()],
        "top_trader_long_short_ratio": [round(float(x["longShortRatio"]), 3) for x in top_trader_ratio.json()],
        "taker_buy_sell_ratio": [round(float(x["buySellRatio"]), 3) for x in taker_ratio.json()],
    }
