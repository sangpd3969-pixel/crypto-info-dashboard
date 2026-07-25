from flask import Flask, render_template, jsonify
import requests
from dotenv import load_dotenv

from indicators import compute_indicators
import gemini_client
from gemini_client import GeminiError
import news_fetcher
from onchain_fetcher import fetch_futures_signals, OnchainDataError
import youtube_fetcher
from youtube_fetcher import YoutubeFetchError
import macro_fetcher

load_dotenv()

app = Flask(__name__)

COINGECKO_MARKETS_URL = "https://api.coingecko.com/api/v3/coins/markets"
BINANCE_KLINES_URL = "https://data-api.binance.vision/api/v3/klines"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/sw.js")
def service_worker():
    return app.send_static_file("sw.js")


@app.route("/api/_debug/fapi")
def debug_fapi():
    r = requests.get(
        "https://fapi.binance.com/fapi/v1/premiumIndex",
        params={"symbol": "BTCUSDT"},
        timeout=10,
    )
    return jsonify({"status_code": r.status_code, "body": r.text[:500]})


@app.route("/api/top10")
def top10():
    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": 10,
        "page": 1,
        "price_change_percentage": "24h",
    }
    try:
        resp = requests.get(COINGECKO_MARKETS_URL, params=params, timeout=10)
        resp.raise_for_status()
    except requests.RequestException:
        return jsonify({"error": "시세 정보를 가져오지 못했습니다. 잠시 후 다시 시도해주세요."}), 502

    coins = [
        {
            "rank": c["market_cap_rank"],
            "symbol": c["symbol"].upper(),
            "name": c["name"],
            "image": c["image"],
            "price": c["current_price"],
            "market_cap": c["market_cap"],
            "change_24h": c["price_change_percentage_24h"],
        }
        for c in resp.json()
    ]
    return jsonify(coins)


def _fetch_indicators(ticker):
    """Returns (result_dict, error_response) — exactly one of the two is set."""
    symbol = ticker.upper() + "USDT"
    params = {"symbol": symbol, "interval": "1d", "limit": 200}
    try:
        resp = requests.get(BINANCE_KLINES_URL, params=params, timeout=10)
    except requests.RequestException:
        return None, (jsonify({"error": "바이낸스 서버에 연결하지 못했습니다."}), 502)

    if resp.status_code != 200:
        return None, (jsonify({"error": f"'{ticker.upper()}' 종목을 바이낸스에서 찾을 수 없습니다."}), 404)

    klines = resp.json()
    if not klines:
        return None, (jsonify({"error": f"'{ticker.upper()}' 종목의 차트 데이터가 없습니다."}), 404)

    result = compute_indicators(klines)
    result["symbol"] = ticker.upper()
    return result, None


@app.route("/api/coin/<ticker>")
def coin_detail(ticker):
    result, error = _fetch_indicators(ticker)
    if error:
        return error
    return jsonify(result)


@app.route("/api/coin/<ticker>/analysis")
def coin_analysis(ticker):
    result, error = _fetch_indicators(ticker)
    if error:
        return error

    recent_closes = [c["close"] for c in result["candles"][-5:]]
    try:
        analysis = gemini_client.get_chart_analysis(
            symbol=result["symbol"],
            latest_price=result["latest_price"],
            ma20=result["ma20"][-1],
            ma50=result["ma50"][-1],
            ma200=result["ma200"][-1],
            rsi14=result["rsi14"][-1],
            recent_closes=recent_closes,
        )
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    return jsonify(analysis)


@app.route("/api/coin/<ticker>/onchain")
def coin_onchain(ticker):
    symbol = ticker.upper() + "USDT"
    try:
        signals = fetch_futures_signals(symbol)
        analysis = gemini_client.get_onchain_analysis(symbol, signals)
    except OnchainDataError as e:
        return jsonify({"error": str(e)}), 404
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    analysis["signals"] = signals
    return jsonify(analysis)


@app.route("/api/coin/<ticker>/verdict")
def coin_verdict(ticker):
    result, error = _fetch_indicators(ticker)
    if error:
        return error

    recent_closes = [c["close"] for c in result["candles"][-5:]]
    try:
        chart_analysis = gemini_client.get_chart_analysis(
            symbol=result["symbol"],
            latest_price=result["latest_price"],
            ma20=result["ma20"][-1],
            ma50=result["ma50"][-1],
            ma200=result["ma200"][-1],
            rsi14=result["rsi14"][-1],
            recent_closes=recent_closes,
        )
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    try:
        signals = fetch_futures_signals(result["symbol"] + "USDT")
        onchain_analysis = gemini_client.get_onchain_analysis(result["symbol"] + "USDT", signals)
        onchain_text = onchain_analysis["analysis"]
    except OnchainDataError:
        onchain_text = "이 종목은 바이낸스 선물시장에 상장되어 있지 않아 자금흐름 데이터가 없습니다."
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    macro_snapshot = macro_fetcher.fetch_macro_snapshot()

    try:
        verdict = gemini_client.get_final_verdict(
            symbol=result["symbol"],
            chart_analysis_text=chart_analysis["analysis"],
            onchain_analysis_text=onchain_text,
            macro_snapshot=macro_snapshot,
        )
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    return jsonify(verdict)


@app.route("/api/news/<category>")
def news_briefing(category):
    if category not in news_fetcher.CATEGORY_LABELS:
        return jsonify({"error": "알 수 없는 뉴스 카테고리입니다."}), 404

    entries = news_fetcher.fetch_category(category)
    if not entries:
        return jsonify({"error": "뉴스 소스를 가져오지 못했습니다. 잠시 후 다시 시도해주세요."}), 502

    try:
        briefing = gemini_client.get_news_briefing(
            news_fetcher.CATEGORY_LABELS[category], entries
        )
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    return jsonify(briefing)


@app.route("/api/youtube-analysis")
def youtube_analysis():
    try:
        videos = youtube_fetcher.fetch_latest_videos()
    except YoutubeFetchError as e:
        return jsonify({"error": str(e)}), 502

    if not videos:
        return jsonify({"error": "유튜브 영상 정보를 가져오지 못했습니다."}), 502

    try:
        summary = gemini_client.get_youtube_summary(videos)
    except GeminiError as e:
        return jsonify({"error": str(e)}), 502

    return jsonify(summary)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
