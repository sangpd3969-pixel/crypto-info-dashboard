import pandas as pd

KLINE_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades",
    "taker_buy_base", "taker_buy_quote", "ignore",
]


def compute_indicators(klines):
    df = pd.DataFrame(klines, columns=KLINE_COLUMNS)
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = df[col].astype(float)

    df["ma20"] = df["close"].rolling(20).mean()
    df["ma50"] = df["close"].rolling(50).mean()
    df["ma200"] = df["close"].rolling(200).mean()
    df["rsi14"] = _rsi(df["close"], 14)

    signal, reasons = _signal(df)

    candles = [
        {
            "time": int(row.open_time // 1000),
            "open": row.open,
            "high": row.high,
            "low": row.low,
            "close": row.close,
        }
        for row in df.itertuples()
    ]

    return {
        "candles": candles,
        "ma20": _clean(df["ma20"]),
        "ma50": _clean(df["ma50"]),
        "ma200": _clean(df["ma200"]),
        "rsi14": _clean(df["rsi14"]),
        "latest_price": float(df["close"].iloc[-1]),
        "signal": signal,
        "signal_reasons": reasons,
    }


def _rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _clean(series):
    return [None if pd.isna(v) else round(float(v), 6) for v in series]


def _signal(df):
    """RSI/이동평균선 교차 기반의 단순 규칙 신호. AI 분석이 아닌 참고용 지표입니다."""
    latest = df.iloc[-1]
    reasons = []
    score = 0

    if pd.notna(latest.ma20) and pd.notna(latest.ma50):
        if latest.ma20 > latest.ma50:
            score += 1
            reasons.append("20일 이동평균선이 50일선 위에 있어 단기 상승 추세입니다.")
        else:
            score -= 1
            reasons.append("20일 이동평균선이 50일선 아래에 있어 단기 하락 추세입니다.")

    if pd.notna(latest.rsi14):
        if latest.rsi14 >= 70:
            score -= 1
            reasons.append(f"RSI {latest.rsi14:.1f} — 과매수 구간입니다.")
        elif latest.rsi14 <= 30:
            score += 1
            reasons.append(f"RSI {latest.rsi14:.1f} — 과매도 구간입니다.")
        else:
            reasons.append(f"RSI {latest.rsi14:.1f} — 중립 구간입니다.")

    long_pct = max(20, min(80, 50 + score * 15))
    if long_pct > 55:
        bias = "롱(매수) 우세"
    elif long_pct < 45:
        bias = "숏(매도) 우세"
    else:
        bias = "중립"

    return {"bias": bias, "long_pct": long_pct, "short_pct": 100 - long_pct}, reasons
