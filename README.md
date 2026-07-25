# 가상자산 정보 대시보드

## 배포 주소 (어디서나 접속 가능, 안드로이드 포함)
https://crypto-info-dashboard.onrender.com

- Render 무료 티어라 한동안 접속이 없으면 서버가 잠들고, 다시 접속하면 뜨는 데 30초~1분 정도 걸릴 수 있습니다.
- Frankfurt 리전에서 호스팅 중 (바이낸스 현물 API의 미국 지역 차단 및 Render 미국 리전 공용 IP 이슈 회피 목적)

## 로컬 실행 방법 (PC)
- **디버그(콘솔 창 보임)**: `run_debug.bat` 더블클릭
- **일반 실행(콘솔 창 없음)**: `run_dashboard.vbs` 더블클릭
- 실행 후 브라우저에서 `http://127.0.0.1:5001` 접속

## 처음 실행 전 준비
```
pip install -r requirements.txt
```
- `.env` 파일에 아래 두 키가 저장되어 있어야 AI 기능이 동작합니다.
  ```
  GEMINI_API_KEY=발급받은키
  YOUTUBE_API_KEY=발급받은키
  ```

## 지금 되는 것
- **뉴스 브리핑 (Gemini 무료 API)**: 미국 정치 / 세계 정치 / 연준 뉴스를 무료 RSS 8개 소스(NPR, PBS NewsHour, Politico, RealClearPolitics, BBC World, DW, Economist, Foreign Affairs, 연준 공식 보도자료)에서 수집해 종합 요약. 원문 출처 링크 포함
  - Reuters/AP/AFP/Axios/CME FedWatch/X(트위터)는 무료 API·RSS가 없어서 제외
- **유튜브 분석가 요약 (Gemini + YouTube Data API 무료)**: Benjamin Cowen, Raoul Pal, InvestAnswers, Rekt Capital, Coin Bureau, 박작가의 크립토연구소, 타임레버리지의 최신 영상 자막을 분석해 종합 요약
  - Willy Woo는 개인 유튜브 채널이 없어 InvestAnswers(온체인 데이터 분석)로 대체
  - 자막이 없거나 유튜브 측에서 일시적으로 자막 조회가 막히면 영상 제목/설명으로 대체해서 요약 (완전히 실패하지는 않음)
- 시가총액 TOP 10 (CoinGecko, 무료 API)
- 티커 검색 → 바이낸스 일봉 차트 + 이동평균선(20/50/200) + RSI(14)
- 이동평균선/RSI 교차 기반의 **규칙 기반 참고 신호** (결정론적 계산, AI 아님)
- **AI 차트 분석 (Gemini)**: 위 지표를 바탕으로 서술형 분석 + 롱/숏 확률
- **자금흐름·포지션 쏠림 분석 (Gemini)**: 바이빗 선물 공개 데이터(펀딩비, 미결제약정 추이, 계정 롱/숏 비율 추이)로 CoinGlass·Glassnode·CryptoQuant 유료 서비스 대체
  - 해당 코인이 바이빗 선물에 상장되어 있지 않으면 안내 메시지 표시
  - 원래 바이낸스 선물 데이터를 썼으나, 미국 리전에서는 바이낸스 자체가 지역 차단되고 프랑크푸르트 리전에서는 Render 공용 IP가 다른 이용자 트래픽 때문에 종종 일시 차단(banned)되는 문제가 있어 바이빗으로 교체함
- **종합 매수·매도 판단 (Gemini)**: 위 차트 분석 + 자금흐름 분석 + 실시간 매크로 스냅샷(S&P500, 나스닥, 금, 달러인덱스, 미국 10년물 금리, VIX — Yahoo Finance 무료)을 모두 종합해서 매수/매도 확률과 구체적인 조언 제공
- 위 AI 기능들은 같은 날 데이터/헤드라인/영상이 안 바뀌었으면 캐시(`cache/` 폴더)에서 재사용하고 재호출하지 않음

## 참고
- **Gemini 모델은 `gemini-flash-lite-latest`를 사용합니다.** 처음에 `gemini-flash-latest`(현재 gemini-3.6-flash)로 만들었다가, 이 모델의 무료 일일 한도가 **20회/일**로 너무 낮아서(검색 1번에 차트분석+자금흐름+종합판단까지 최대 6번의 Gemini 호출이 발생) `gemini-flash-lite-latest`(gemini-3.5-flash-lite)로 교체했습니다. lite 모델은 무료 한도가 훨씬 넉넉합니다.
- 그래도 결제 없이 무료 API로 동작 중이므로 사용량이 많으면 일시적으로 오류가 날 수 있습니다. 오류 시 잠시 후 다시 시도해주세요.
- 나중에 유료 API(Claude, 유료 뉴스 API, CoinGlass 등)를 추가하고 싶으면 언제든 알려주세요.
