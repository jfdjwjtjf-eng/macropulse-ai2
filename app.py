@st.cache_data(ttl=300)
def get_multi_ticker_html(symbols_list):
    tickers = [sym for _, sym in symbols_list]
    try:
        # 한 번에 여러 종목 시세를 묶어서 빠르게 다운로드
        data = yf.download(tickers, period="5d", progress=False)["Close"]
    except Exception:
        return ""

    items = []
    for label, sym in symbols_list:
        try:
            series = data[sym].dropna() if sym in data else None
            if series is not None and len(series) >= 2:
                curr = series.iloc[-1]
                prev = series.iloc[-2]
                pct = ((curr - prev) / prev * 100) if prev != 0 else 0
                color = "#FF5A5F" if pct >= 0 else "#3B82F6"
                arrow = "▲" if pct >= 0 else "▼"
                items.append(
                    f'<span style="margin-right:30px; font-weight:700; font-size:13px;">'
                    f'<span style="color:#E5E9F0;">{label}</span> '
                    f'<span style="color:#94A3B8;">{curr:,.2f}</span> '
                    f'<span style="color:{color};">{arrow} {pct:+.2f}%</span>'
                    f'</span>'
                )
        except Exception:
            continue
    return "".join(items)

# 한국 대표 종목 리스트 (원하시는 종목을 더 추가하셔도 됩니다)
kr_symbols = [
    ("KOSPI", "^KS11"), ("KOSDAQ", "^KQ11"),
    ("삼성전자", "005930.KS"), ("SK하이닉스", "000660.KS"),
    ("LG에너지솔루션", "373220.KS"), ("삼성바이오로직스", "207940.KS"),
    ("현대차", "005380.KS"), ("기아", "000270.KS"),
    ("셀트리온", "068270.KS"), ("KB금융", "105560.KS"),
    ("NAVER", "035420.KS"), ("카카오", "035720.KS"),
    ("POSCO홀딩스", "005490.KS"), ("한화에어로스페이스", "012450.KS"),
    ("원/달러 환율", "KRW=X"),
]

# 미국 대표 종목 리스트
us_symbols = [
    ("NASDAQ", "^IXIC"), ("S&P 500", "^GSPC"),
    ("APPLE", "AAPL"), ("NVIDIA", "NVDA"),
    ("MICROSOFT", "MSFT"), ("TESLA", "TSLA"),
    ("AMAZON", "AMZN"), ("GOOGLE", "GOOGL"),
    ("META", "META"), ("AMD", "AMD"),
    ("BROADCOM", "AVGO"), ("NETFLIX", "NFLX"),
    ("TSMC", "TSM"), ("BITCOIN", "BTC-USD"),
]

kr_html = get_multi_ticker_html(kr_symbols)
us_html = get_multi_ticker_html(us_symbols)

st.markdown(f"""
<style>
.ticker-wrap {{
    width: 100%;
    overflow: hidden;
    background-color: #0F141D;
    border-top: 1px solid #252E3E;
    border-bottom: 1px solid #252E3E;
    padding: 8px 0;
    margin-bottom: 4px;
    white-space: nowrap;
    box-sizing: border-box;
}}
.ticker-label {{
    display: inline-block;
    background-color: #1E293B;
    color: #38BDF8;
    font-size: 11px;
    font-weight: 800;
    padding: 2px 8px;
    border-radius: 4px;
    margin-right: 12px;
    vertical-align: middle;
}}
.ticker-move-kr {{
    display: inline-block;
    padding-left: 100%;
    animation: ticker-scroll 45s linear infinite;
}}
.ticker-move-us {{
    display: inline-block;
    padding-left: 100%;
    animation: ticker-scroll 42s linear infinite;
}}
.ticker-wrap:hover .ticker-move-kr,
.ticker-wrap:hover .ticker-move-us {{
    animation-play-state: paused;
}}
@keyframes ticker-scroll {{
    0%   {{ transform: translate3d(0, 0, 0); }}
    100% {{ transform: translate3d(-100%, 0, 0); }}
}}
</style>

<div class="ticker-wrap">
    <div class="ticker-move-kr"><span class="ticker-label">KR</span>{kr_html}{kr_html}</div>
</div>
<div class="ticker-wrap" style="margin-bottom: 16px;">
    <div class="ticker-move-us"><span class="ticker-label">US</span>{us_html}{us_html}</div>
</div>
""", unsafe_allow_html=True)
