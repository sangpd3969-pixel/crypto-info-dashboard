import requests

BYBIT_BASE = "https://api.bybit.com"


class OnchainDataError(Exception):
    pass


def fetch_futures_signals(symbol):
    """Fetches free Bybit derivatives market signals used as a substitute for
    paid on-chain services (CoinGlass/Glassnode/CryptoQuant): funding rate,
    open interest trend, and long/short account ratio trend.

    Uses Bybit instead of Binance because Binance blocks US-region IPs outright
    and its shared-IP cloud hosts (Render, etc.) are prone to temporary bans
    from other tenants' traffic."""
    try:
        ticker = requests.get(
            f"{BYBIT_BASE}/v5/market/tickers",
            params={"category": "linear", "symbol": symbol},
            timeout=10,
        )
        open_interest = requests.get(
            f"{BYBIT_BASE}/v5/market/open-interest",
            params={"category": "linear", "symbol": symbol, "intervalTime": "1h", "limit": 6},
            timeout=10,
        )
        account_ratio = requests.get(
            f"{BYBIT_BASE}/v5/market/account-ratio",
            params={"category": "linear", "symbol": symbol, "period": "1h", "limit": 6},
            timeout=10,
        )
    except requests.RequestException:
        raise OnchainDataError("바이빗 선물 서버에 연결하지 못했습니다.")

    if not all(r.status_code == 200 for r in (ticker, open_interest, account_ratio)):
        raise OnchainDataError("바이빗 선물 데이터를 가져오지 못했습니다.")

    ticker_data = ticker.json()
    oi_data = open_interest.json()
    ratio_data = account_ratio.json()

    ticker_list = ticker_data.get("result", {}).get("list", [])
    if not ticker_list:
        raise OnchainDataError(f"'{symbol}'은(는) 바이빗 선물시장에 상장되어 있지 않습니다.")

    oi_list = list(reversed(oi_data["result"]["list"]))
    ratio_list = list(reversed(ratio_data["result"]["list"]))

    return {
        "funding_rate_pct": round(float(ticker_list[0]["fundingRate"]) * 100, 4),
        "open_interest_trend": [round(float(x["openInterest"]), 2) for x in oi_list],
        "long_short_account_ratio_trend": [
            round(float(x["buyRatio"]) / float(x["sellRatio"]), 3) for x in ratio_list
        ],
    }
