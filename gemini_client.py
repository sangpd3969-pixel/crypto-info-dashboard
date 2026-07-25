import os
import json
import hashlib
from datetime import date, datetime, timezone

import requests

GEMINI_MODEL = "gemini-flash-lite-latest"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache")

SIGNAL_LABELS = {
    "strong_long": "강한 롱(매수) 우세",
    "long": "롱(매수) 우세",
    "neutral": "중립",
    "short": "숏(매도) 우세",
    "strong_short": "강한 숏(매도) 우세",
}

CHART_ANALYSIS_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "analysis": {"type": "STRING"},
        "long_probability": {"type": "NUMBER"},
        "short_probability": {"type": "NUMBER"},
        "summary_signal": {
            "type": "STRING",
            "enum": list(SIGNAL_LABELS.keys()),
        },
    },
    "required": ["analysis", "long_probability", "short_probability", "summary_signal"],
}


class GeminiError(Exception):
    pass


def _api_key():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise GeminiError("GEMINI_API_KEY가 설정되지 않았습니다.")
    return key


def _generate_json(prompt, schema):
    resp = requests.post(
        GEMINI_URL,
        params={"key": _api_key()},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        },
        timeout=30,
    )
    if resp.status_code == 429:
        raise GeminiError("무료 사용량을 초과했습니다. 잠시 후 다시 시도해주세요.")
    if resp.status_code != 200:
        raise GeminiError(f"AI 분석 요청이 실패했습니다 (코드 {resp.status_code}).")

    data = resp.json()
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        raise GeminiError("AI 응답 형식이 올바르지 않습니다.")

    return json.loads(text)


def _normalize_pct(value):
    value = float(value)
    return round(value * 100, 1) if value <= 1 else round(value, 1)


def _cache_path(cache_key):
    os.makedirs(CACHE_DIR, exist_ok=True)
    safe_key = "".join(c for c in cache_key if c.isalnum() or c in ("-", "_"))
    return os.path.join(CACHE_DIR, f"{safe_key}.json")


def _read_cache(cache_key):
    path = _cache_path(cache_key)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_cache(cache_key, entry):
    with open(_cache_path(cache_key), "w", encoding="utf-8") as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)


def _cached(cache_key, input_signature, build_result):
    """Runs build_result() unless a cache entry with the same input_signature exists,
    in which case it's reused (with a note if it's from an earlier day)."""
    cached = _read_cache(cache_key)
    today = date.today().isoformat()

    if cached and cached.get("input_signature") == input_signature:
        result = dict(cached["result"])
        if cached.get("generated_date") != today:
            result["note"] = f"{cached['generated_date']} 자료와 동일합니다 (새 소식 없음)."
        return result

    result = build_result()
    _write_cache(cache_key, {
        "generated_date": today,
        "input_signature": input_signature,
        "result": result,
    })
    return result


def get_chart_analysis(symbol, latest_price, ma20, ma50, ma200, rsi14, recent_closes):
    """Returns AI chart analysis for a symbol, using a per-day cache so unchanged
    data doesn't trigger a new API call."""
    input_signature = hashlib.sha256(
        json.dumps(
            [round(latest_price, 2), ma20, ma50, ma200, rsi14, recent_closes],
            sort_keys=True,
        ).encode()
    ).hexdigest()

    def build():
        prompt = (
            "너는 암호화폐 차트 기술적 분석 전문가야. 아래 데이터를 바탕으로 "
            "이동평균선과 RSI를 해석하는 4~6문장의 한국어 분석과, "
            "향후 롱포지션/숏포지션 확률(0~100 사이 정수, 합계 100)을 알려줘.\n\n"
            f"종목: {symbol}\n"
            f"현재가: {latest_price} USDT\n"
            f"20일 이동평균선: {ma20}\n"
            f"50일 이동평균선: {ma50}\n"
            f"200일 이동평균선: {ma200}\n"
            f"RSI(14): {rsi14}\n"
            f"최근 종가 추이: {recent_closes}\n"
        )
        parsed = _generate_json(prompt, CHART_ANALYSIS_SCHEMA)
        return {
            "analysis": parsed["analysis"],
            "long_probability": _normalize_pct(parsed["long_probability"]),
            "short_probability": _normalize_pct(parsed["short_probability"]),
            "summary_signal": parsed["summary_signal"],
            "summary_signal_label": SIGNAL_LABELS.get(parsed["summary_signal"], parsed["summary_signal"]),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    return _cached(f"chart_{symbol}", input_signature, build)


NEWS_BRIEFING_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING"},
        "key_points": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["summary", "key_points"],
}


def get_news_briefing(category_label, entries):
    """Summarizes a list of {outlet, title, link, published, summary} RSS entries
    into a Korean briefing, cached per day per unique set of headlines."""
    input_signature = hashlib.sha256(
        json.dumps(
            sorted(f"{e['outlet']}|{e['title']}" for e in entries),
        ).encode()
    ).hexdigest()

    def build():
        headlines_text = "\n".join(
            f"- [{e['outlet']}] {e['title']} — {e['summary']}" for e in entries
        )
        prompt = (
            f"너는 국제 정치 뉴스 브리핑 작가야. 아래는 오늘 '{category_label}' 관련 "
            "주요 언론사들의 헤드라인과 요약이야. 이 내용을 종합해서 한국어로 "
            "3~5문장의 전체 요약(summary)과, 3~5개의 핵심 포인트(key_points)를 만들어줘. "
            "특정 언론사 한 곳에 치우치지 말고 여러 소스에서 공통적으로 다루는 주제를 우선해줘.\n\n"
            f"{headlines_text}"
        )
        parsed = _generate_json(prompt, NEWS_BRIEFING_SCHEMA)
        return {
            "summary": parsed["summary"],
            "key_points": parsed["key_points"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    result = _cached(f"news_{category_label}", input_signature, build)
    result["sources"] = [
        {"outlet": e["outlet"], "title": e["title"], "link": e["link"]}
        for e in entries
    ]
    return result


WHALE_SIGNAL_LABELS = {
    "bullish": "매수 우세 신호",
    "bearish": "매도 우세 신호",
    "mixed": "혼조 신호",
    "neutral": "중립",
}

ONCHAIN_ANALYSIS_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "analysis": {"type": "STRING"},
        "key_points": {"type": "ARRAY", "items": {"type": "STRING"}},
        "whale_signal": {"type": "STRING", "enum": list(WHALE_SIGNAL_LABELS.keys())},
    },
    "required": ["analysis", "key_points", "whale_signal"],
}


def get_onchain_analysis(symbol, signals):
    """Interprets free Binance Futures market signals (funding rate, open interest,
    long/short ratios, taker buy/sell ratio) as a substitute for paid on-chain
    services, cached per day per symbol while the underlying signals are unchanged."""
    input_signature = hashlib.sha256(json.dumps(signals, sort_keys=True).encode()).hexdigest()

    def build():
        prompt = (
            "너는 선물시장 파생상품 데이터로 자금 흐름과 투기 심리를 분석하는 전문가야. "
            f"아래는 {symbol} 무기한 선물의 최근 데이터야 (시간순, 마지막이 최신):\n\n"
            f"펀딩비(%, 양수면 롱이 숏에게 지불): {signals['funding_rate_pct']}\n"
            f"미결제약정(계약 수): {signals['open_interest']}\n"
            f"전체 계정 롱/숏 비율 추이: {signals['global_long_short_ratio']}\n"
            f"상위 트레이더 롱/숏 포지션 비율 추이: {signals['top_trader_long_short_ratio']}\n"
            f"테이커 매수/매도 비율 추이(1보다 크면 매수 우세): {signals['taker_buy_sell_ratio']}\n\n"
            "이 데이터를 바탕으로 자금 흐름과 포지션 쏠림(과열 매수/과열 매도, 롱숏 스퀴즈 위험 등)을 "
            "해석하는 4~6문장의 한국어 분석(analysis)과, 3~4개의 핵심 포인트(key_points)를 알려줘."
        )
        parsed = _generate_json(prompt, ONCHAIN_ANALYSIS_SCHEMA)
        return {
            "analysis": parsed["analysis"],
            "key_points": parsed["key_points"],
            "whale_signal": parsed["whale_signal"],
            "whale_signal_label": WHALE_SIGNAL_LABELS.get(parsed["whale_signal"], parsed["whale_signal"]),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    return _cached(f"onchain_{symbol}", input_signature, build)


YOUTUBE_SUMMARY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING"},
        "key_points": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["summary", "key_points"],
}


def get_youtube_summary(videos):
    """Summarizes the latest videos (with transcripts, when available) from a list
    of crypto analyst YouTube channels into a Korean briefing, cached per day per
    unique set of videos."""
    input_signature = hashlib.sha256(
        json.dumps(sorted(v["video_id"] for v in videos)).encode()
    ).hexdigest()

    def build():
        videos_text = "\n\n".join(
            f"[{v['channel']}] {v['title']}\n"
            f"내용: {v['transcript'] or v['description'] or '(자막/설명 없음, 제목만 참고)'}"
            for v in videos
        )
        prompt = (
            "너는 암호화폐 유튜브 분석가들의 최신 영상을 요약하는 전문가야. "
            "아래는 주요 크립토 분석가들의 최신 영상 제목과 내용(자막 일부)이야. "
            "이걸 종합해서 한국어로 3~5문장의 전체 요약(summary)과, "
            "분석가별 핵심 의견을 담은 3~5개의 핵심 포인트(key_points, 가능하면 어느 분석가의 의견인지 표기)를 만들어줘.\n\n"
            f"{videos_text}"
        )
        parsed = _generate_json(prompt, YOUTUBE_SUMMARY_SCHEMA)
        return {
            "summary": parsed["summary"],
            "key_points": parsed["key_points"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    result = _cached("youtube_analysts", input_signature, build)
    result["sources"] = [
        {"channel": v["channel"], "title": v["title"], "url": v["url"]}
        for v in videos
    ]
    return result


VERDICT_LABELS = {
    "strong_buy": "적극 매수 우위",
    "buy": "매수 우위",
    "neutral": "중립 · 관망",
    "sell": "매도 우위",
    "strong_sell": "적극 매도 우위",
}

FINAL_VERDICT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "advice": {"type": "STRING"},
        "key_factors": {"type": "ARRAY", "items": {"type": "STRING"}},
        "buy_probability": {"type": "NUMBER"},
        "sell_probability": {"type": "NUMBER"},
        "verdict": {"type": "STRING", "enum": list(VERDICT_LABELS.keys())},
    },
    "required": ["advice", "key_factors", "buy_probability", "sell_probability", "verdict"],
}


def get_final_verdict(symbol, chart_analysis_text, onchain_analysis_text, macro_snapshot):
    """Synthesizes the coin's chart analysis, futures/whale signals, and broad
    macro context (stocks, gold, dollar, yields, VIX) into one buy/sell verdict
    with actionable advice. Cached per day while the inputs are unchanged."""
    input_signature = hashlib.sha256(
        json.dumps(
            [chart_analysis_text, onchain_analysis_text, macro_snapshot],
            sort_keys=True,
        ).encode()
    ).hexdigest()

    def build():
        macro_text = "\n".join(
            f"- {m['name']}: {m['price']} ({m['change_pct']:+.2f}%, 최근 거래일 대비)"
            for m in macro_snapshot
        )
        prompt = (
            "너는 암호화폐/주식/원자재/금리를 아우르는 멀티에셋 시장 전략가야. "
            f"아래 {symbol}에 대한 차트 기술적 분석, 선물시장 자금흐름 분석, 그리고 "
            "현재 전반적인 거시경제·증시 상황을 종합해서 "
            "지금 시점에서의 매수 타점 확률과 매도 타점 확률(0~100 정수, 합계 100), "
            "그리고 4~6문장의 구체적인 한국어 조언(advice), "
            "판단 근거가 된 핵심 요인 3~5개(key_factors)를 알려줘. "
            "매크로 지표(증시, 금, 달러, 금리, VIX)가 암호화폐 시장 심리에 미치는 영향까지 고려해줘.\n\n"
            f"[{symbol} 차트 기술적 분석]\n{chart_analysis_text}\n\n"
            f"[{symbol} 선물시장 자금흐름 분석]\n{onchain_analysis_text}\n\n"
            f"[현재 거시경제·증시 스냅샷]\n{macro_text}\n"
        )
        parsed = _generate_json(prompt, FINAL_VERDICT_SCHEMA)
        return {
            "advice": parsed["advice"],
            "key_factors": parsed["key_factors"],
            "buy_probability": _normalize_pct(parsed["buy_probability"]),
            "sell_probability": _normalize_pct(parsed["sell_probability"]),
            "verdict": parsed["verdict"],
            "verdict_label": VERDICT_LABELS.get(parsed["verdict"], parsed["verdict"]),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    result = _cached(f"verdict_{symbol}", input_signature, build)
    result["macro_snapshot"] = macro_snapshot
    return result
