const fmtUSD = (n) =>
  n >= 1 ? n.toLocaleString("en-US", { maximumFractionDigits: 2 }) : n.toPrecision(4);

const fmtMarketCap = (n) => {
  if (n >= 1e12) return (n / 1e12).toFixed(2) + "조";
  if (n >= 1e8) return (n / 1e8).toFixed(0) + "억";
  return n.toLocaleString("en-US");
};

async function loadTop10() {
  const tbody = document.getElementById("top10-body");
  try {
    const res = await fetch("/api/top10");
    const coins = await res.json();
    if (!res.ok) throw new Error(coins.error || "불러오기 실패");

    tbody.innerHTML = coins
      .map((c) => {
        const changeClass = c.change_24h >= 0 ? "up" : "down";
        const changeSign = c.change_24h >= 0 ? "+" : "";
        return `
        <tr>
          <td>${c.rank}</td>
          <td>
            <div class="coin-cell">
              <img src="${c.image}" alt="${c.symbol}" />
              <span>${c.name}</span>
              <span class="coin-symbol">${c.symbol}</span>
            </div>
          </td>
          <td>$${fmtUSD(c.price)}</td>
          <td class="${changeClass}">${changeSign}${c.change_24h.toFixed(2)}%</td>
          <td>$${fmtMarketCap(c.market_cap)}</td>
        </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5">${err.message}</td></tr>`;
  }
}

async function loadBriefingSection(fetchUrl, sectionId, toSourceItem) {
  const content = document.querySelector(`#${sectionId} .news-content`);
  try {
    const res = await fetch(fetchUrl);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "불러오지 못했습니다.");

    const noteHtml = data.note ? `<p class="cache-note">${data.note}</p>` : "";
    const keyPointsHtml = data.key_points.map((p) => `<li>${p}</li>`).join("");
    const sourcesHtml = data.sources
      .map((s) => {
        const { label, title, href } = toSourceItem(s);
        return `<li><span class="source-outlet">[${label}]</span><a href="${href}" target="_blank" rel="noopener">${title}</a></li>`;
      })
      .join("");

    content.innerHTML = `
      <p>${data.summary}</p>
      <ul class="key-points">${keyPointsHtml}</ul>
      ${noteHtml}
      <details>
        <summary>원문 출처 보기 (${data.sources.length}건)</summary>
        <ul class="source-list">${sourcesHtml}</ul>
      </details>
    `;
  } catch (err) {
    content.innerHTML = `<p class="error">${err.message}</p>`;
  }
}

function loadNewsSection(category, sectionId) {
  return loadBriefingSection(`/api/news/${category}`, sectionId, (s) => ({
    label: s.outlet,
    title: s.title,
    href: s.link,
  }));
}

function loadYoutubeSection(sectionId) {
  return loadBriefingSection("/api/youtube-analysis", sectionId, (s) => ({
    label: s.channel,
    title: s.title,
    href: s.url,
  }));
}

let priceChart, rsiChart;

function buildLineData(times, values) {
  const data = [];
  for (let i = 0; i < times.length; i++) {
    if (values[i] !== null) data.push({ time: times[i], value: values[i] });
  }
  return data;
}

function renderChart(data) {
  const times = data.candles.map((c) => c.time);

  const chartContainer = document.getElementById("chart-container");
  const rsiContainer = document.getElementById("rsi-container");
  chartContainer.innerHTML = "";
  rsiContainer.innerHTML = "";

  const chartOptions = {
    layout: { background: { color: "#1a2233" }, textColor: "#e5e9f0" },
    grid: { vertLines: { color: "#2a3550" }, horzLines: { color: "#2a3550" } },
    timeScale: { timeVisible: false },
  };

  priceChart = LightweightCharts.createChart(chartContainer, {
    ...chartOptions,
    width: chartContainer.clientWidth,
    height: 320,
  });

  const candleSeries = priceChart.addCandlestickSeries({
    upColor: "#26a69a",
    downColor: "#ef5350",
    borderVisible: false,
    wickUpColor: "#26a69a",
    wickDownColor: "#ef5350",
  });
  candleSeries.setData(data.candles);

  const ma20Series = priceChart.addLineSeries({ color: "#f0b90b", lineWidth: 1 });
  ma20Series.setData(buildLineData(times, data.ma20));

  const ma50Series = priceChart.addLineSeries({ color: "#4f8cff", lineWidth: 1 });
  ma50Series.setData(buildLineData(times, data.ma50));

  const ma200Series = priceChart.addLineSeries({ color: "#c084fc", lineWidth: 1 });
  ma200Series.setData(buildLineData(times, data.ma200));

  rsiChart = LightweightCharts.createChart(rsiContainer, {
    ...chartOptions,
    width: rsiContainer.clientWidth,
    height: 120,
  });
  const rsiSeries = rsiChart.addLineSeries({ color: "#4f8cff", lineWidth: 1 });
  rsiSeries.setData(buildLineData(times, data.rsi14));
  rsiSeries.createPriceLine({ price: 70, color: "#ef5350", lineStyle: 2, lineWidth: 1 });
  rsiSeries.createPriceLine({ price: 30, color: "#26a69a", lineStyle: 2, lineWidth: 1 });

  priceChart.timeScale().subscribeVisibleLogicalRangeChange(() => {
    rsiChart.timeScale().setVisibleLogicalRange(priceChart.timeScale().getVisibleLogicalRange());
  });
}

function renderSignal(data) {
  document.getElementById("detail-title").textContent =
    `${data.symbol} — 현재가 $${fmtUSD(data.latest_price)}`;
  document.getElementById("signal-bias").textContent = `종합 신호: ${data.signal.bias}`;
  document.getElementById("signal-long").style.width = `${data.signal.long_pct}%`;
  document.getElementById("signal-short").style.width = `${data.signal.short_pct}%`;
  document.getElementById("signal-reasons").innerHTML = data.signal_reasons
    .map((r) => `<li>${r}</li>`)
    .join("");
}

async function loadAiAnalysis(ticker) {
  const content = document.getElementById("ai-analysis-content");
  content.innerHTML = `<p class="loading">AI가 분석 중입니다...</p>`;

  try {
    const res = await fetch(`/api/coin/${encodeURIComponent(ticker)}/analysis`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "AI 분석 실패");

    const noteHtml = data.note ? `<p class="cache-note">${data.note}</p>` : "";
    content.innerHTML = `
      <p><strong>${data.summary_signal_label}</strong></p>
      <div id="ai-signal-bar">
        <div class="long" style="width:${data.long_probability}%"></div>
        <div class="short" style="width:${data.short_probability}%"></div>
      </div>
      <p>롱 ${data.long_probability}% / 숏 ${data.short_probability}%</p>
      <p>${data.analysis}</p>
      ${noteHtml}
    `;
  } catch (err) {
    content.innerHTML = `<p class="error">${err.message}</p>`;
  }
}

async function loadOnchainAnalysis(ticker) {
  const content = document.getElementById("onchain-content");
  content.innerHTML = `<p class="loading">분석 중입니다...</p>`;

  try {
    const res = await fetch(`/api/coin/${encodeURIComponent(ticker)}/onchain`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "자금흐름 분석 실패");

    const noteHtml = data.note ? `<p class="cache-note">${data.note}</p>` : "";
    const keyPointsHtml = data.key_points.map((p) => `<li>${p}</li>`).join("");

    content.innerHTML = `
      <p class="signal-label">${data.whale_signal_label}</p>
      <p>${data.analysis}</p>
      <ul class="key-points">${keyPointsHtml}</ul>
      ${noteHtml}
    `;
  } catch (err) {
    content.innerHTML = `<p class="error">${err.message}</p>`;
  }
}

async function loadVerdict(ticker) {
  const content = document.getElementById("verdict-content");
  content.innerHTML = `<p class="loading">종합 분석 중입니다 (조금 걸릴 수 있어요)...</p>`;

  try {
    const res = await fetch(`/api/coin/${encodeURIComponent(ticker)}/verdict`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "종합 판단 실패");

    const noteHtml = data.note ? `<p class="cache-note">${data.note}</p>` : "";
    const keyFactorsHtml = data.key_factors.map((f) => `<li>${f}</li>`).join("");
    const macroHtml = data.macro_snapshot
      .map((m) => {
        const cls = m.change_pct >= 0 ? "up" : "down";
        const sign = m.change_pct >= 0 ? "+" : "";
        return `<span class="macro-item">${m.name} ${m.price} <span class="${cls}">${sign}${m.change_pct}%</span></span>`;
      })
      .join("");

    content.innerHTML = `
      <p class="verdict-label">${data.verdict_label}</p>
      <div id="verdict-bar">
        <div class="buy" style="width:${data.buy_probability}%"></div>
        <div class="sell" style="width:${data.sell_probability}%"></div>
      </div>
      <p>매수 ${data.buy_probability}% / 매도 ${data.sell_probability}%</p>
      <p>${data.advice}</p>
      <ul class="key-points">${keyFactorsHtml}</ul>
      ${noteHtml}
      <div class="macro-snapshot">${macroHtml}</div>
    `;
  } catch (err) {
    content.innerHTML = `<p class="error">${err.message}</p>`;
  }
}

async function searchTicker(ticker) {
  const errorEl = document.getElementById("search-error");
  const detailSection = document.getElementById("detail-section");
  errorEl.textContent = "";

  try {
    const res = await fetch(`/api/coin/${encodeURIComponent(ticker)}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "검색 실패");

    detailSection.hidden = false;
    renderChart(data);
    renderSignal(data);
    loadAiAnalysis(ticker);
    loadOnchainAnalysis(ticker);
    loadVerdict(ticker);
  } catch (err) {
    detailSection.hidden = true;
    errorEl.textContent = err.message;
  }
}

document.getElementById("search-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const ticker = document.getElementById("ticker-input").value.trim();
  if (ticker) searchTicker(ticker);
});

loadTop10();
loadNewsSection("us", "news-us-section");
loadNewsSection("world", "news-world-section");
loadNewsSection("fed", "news-fed-section");
loadYoutubeSection("youtube-section");
