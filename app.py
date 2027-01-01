import streamlit as st
import feedparser
import google.generativeai as genai
import urllib.parse
import yfinance as yf
import plotly.graph_objects as go
import re

# 1. 페이지 기본 설정
st.set_page_config(page_title="MacroPulse AI | 글로벌 증시·경제 브리핑", page_icon="📈", layout="wide")

# 2. 로그인 화면
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

def show_login():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        with st.container(border=True):
            st.title("📈 MacroPulse AI")
            st.caption("글로벌 실시간 티커 · 멀티 캔들 차트 · 핵심 경제 브리핑")
            st.divider()
            user_id = st.text_input("아이디", placeholder="user")
            user_pw = st.text_input("비밀번호", type="password", placeholder="1234")
            if st.button("로그인", type="primary", use_container_width=True):
                valid_id = st.secrets.get("APP_USER", "user")
                valid_pw = st.secrets.get("APP_PASSWORD", "1234")
                if user_id == valid_id and user_pw == valid_pw:
                    st.session_state["logged_in"] = True
                    st.rerun()
                else:
                    st.error("아이디 또는 비밀번호가 일치하지 않습니다.")
            st.caption("※ 기본 테스트 계정: `user` / `1234` (Secrets 설정 시 변경됨)")

if not st.session_state["logged_in"]:
    show_login()
    st.stop()

# 3. 데이터 수집 함수들
@st.cache_data(ttl=180)
def get_market_data(ticker, period="3mo"):
    try:
        df = yf.Ticker(ticker).history(period=period)
        if df is not None and not df.empty:
            curr = df["Close"].iloc[-1]
            prev = df["Close"].iloc[-2] if len(df) >= 2 else curr
            diff = curr - prev
            pct = (diff / prev * 100) if prev != 0 else 0
            return curr, diff, pct, df
    except Exception:
        pass
    return None, 0, 0, None

@st.cache_data(ttl=300)
def get_multi_ticker_html(symbols_list):
    tickers = [sym for _, sym in symbols_list]
    try:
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

# 4. 맨 위 2줄 흐르는 주식 티커 바 (KR / US)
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

# 5. 상단 헤더 & 로그아웃
head_left, head_right = st.columns([4, 1], vertical_alignment="center")
with head_left:
    st.title("📈 MacroPulse AI")
    st.caption("전 세계 주식 캔들·추세선 차트 & 시장 연관성 핵심 뉴스 브리핑 (투자 권유 아님 · 참고용 데이터)")
with head_right:
    if st.button("로그아웃", use_container_width=True):
        st.session_state["logged_in"] = False
        st.rerun()

# 6. RSS 뉴스 수집 (구글 로고 제외, 실제 기사 이미지 우선 추출)
@st.cache_data(ttl=300)
def fetch_rss_news(rss_urls, count=7):
    items = []
    seen = set()
    for source_name, url in rss_urls:
        feed = feedparser.parse(url)
        for entry in feed.entries:
            title = re.sub(r"\s*-\s*[^-]+$", "", entry.title).strip()
            if title in seen:
                continue
            seen.add(title)
            
            img_url = None
            if hasattr(entry, "media_content") and entry.media_content:
                candidate = entry.media_content[0].get("url", "")
                if candidate and "google" not in candidate.lower():
                    img_url = candidate
            if not img_url and hasattr(entry, "enclosures") and entry.enclosures:
                for enc in entry.enclosures:
                    href = enc.get("href", "")
                    if href and "google" not in href.lower():
                        img_url = href
                        break
            if not img_url and "summary" in entry:
                match = re.search(r'<img[^>]+src="([^"]+)"', entry.summary)
                if match and "google" not in match.group(1).lower():
                    img_url = match.group(1)

            pub = entry.get("published", "")[:16]
            items.append({
                "title": title,
                "link": entry.link,
                "source": source_name,
                "published": pub,
                "image": img_url
            })
            if len(items) >= count:
                return items
    return items

def run_ai_brief(category_name, news_items):
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        return "⚠️ Streamlit 설정(Secrets)에 `GEMINI_API_KEY`를 등록하면 자동 AI 요약이 활성화됩니다."
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-2.5-flash")
    titles = "\n".join([f"{i+1}. [{n['source']}] {n['title']}" for i, n in enumerate(news_items[:6])])
    prompt = f"""
너는 한국경제·매일경제 수준의 시장 분석 AI야. 아래 [{category_name}] 최신 기사들 중 **주식/금융 시장과 연관성이 높은 핵심 이슈만** 추려서 투자자가 방향성을 파악할 수 있게 정리해 줘.
(특정 종목 매수/매도 추천은 절대 금지)

[기사 목록]
{titles}

[출력 형식]
- **오늘의 핵심 흐름 (2줄 요약)**
- **시장 영향도:** 호재 / 악재 / 중립
- **주목할 섹터·지표:** 관련 산업, 환율, 금리 등 1~2줄
"""
    return model.generate_content(prompt).text

# 7. 상단 핵심 시장 지표 전광판 (5개)
indices = [
    ("코스피", "^KS11"),
    ("코스닥", "^KQ11"),
    ("나스닥", "^IXIC"),
    ("S&P 500", "^GSPC"),
    ("원/달러 환율", "KRW=X"),
]
metric_cols = st.columns(len(indices))
for col, (name, ticker) in zip(metric_cols, indices):
    curr, _, pct, _ = get_market_data(ticker, period="5d")
    with col:
        with st.container(border=True):
            if curr is not None:
                st.metric(label=name, value=f"{curr:,.2f}", delta=f"{pct:+.2f}%")
            else:
                st.metric(label=name, value="-", delta="로딩 실패")

st.divider()

# 8. 전 세계 주식 통합 차트 (직접 그리기 · 추세선 지원)
st.subheader("🌍 전 세계 주식 통합 차트 (직접 그리기 · 추세선 지원)")

ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2, 1, 1, 1])
with ctrl1:
    custom_ticker = st.text_input(
        "종목 티커 직접 입력 (전 세계 모든 종목)",
        value="AAPL",
        help="예: AAPL(애플), TSLA(테슬라), NVDA(엔비디아), 005930.KS(삼성전자), 000660.KS(SK하이닉스), BTC-USD(비트코인), ^KS11(코스피)"
    ).strip().upper()
with ctrl2:
    chart_type = st.selectbox("차트 종류", ["캔들스틱", "라인", "영역(Area)"])
with ctrl3:
    period = st.selectbox("기간", ["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)
with ctrl4:
    show_ma = st.checkbox("이동평균선 (MA5/20)", value=True)

curr, diff, pct, df = get_market_data(custom_ticker, period=period)
if df is not None and not df.empty:
    st.metric(f"{custom_ticker} 현재가", f"{curr:,.2f}", f"{diff:+,.2f} ({pct:+.2f}%)")
    fig = go.Figure()

    if chart_type == "캔들스틱":
        fig.add_trace(go.Candlestick(
            x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
            name=custom_ticker,
            increasing_line_color="#FF4B4B",
            decreasing_line_color="#3B82F6"
        ))
    elif chart_type == "라인":
        fig.add_trace(go.Scatter(
            x=df.index, y=df["Close"], mode="lines", name=custom_ticker,
            line=dict(color="#38BDF8", width=2)
        ))
    else:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["Close"], mode="lines", name=custom_ticker,
            line=dict(color="#38BDF8", width=2),
            fill="tozeroy", fillcolor="rgba(56,189,248,0.15)"
        ))

    if show_ma and len(df) >= 5:
        df["MA5"] = df["Close"].rolling(window=5).mean()
        fig.add_trace(go.Scatter(x=df.index, y=df["MA5"], mode="lines", name="MA5", line=dict(color="#FBBF24", width=1.2)))
    if show_ma and len(df) >= 20:
        df["MA20"] = df["Close"].rolling(window=20).mean()
        fig.add_trace(go.Scatter(x=df.index, y=df["MA20"], mode="lines", name="MA20", line=dict(color="#A78BFA", width=1.2)))

    fig.update_layout(
        template="plotly_dark",
        height=460,
        margin=dict(l=10, r=10, t=20, b=10),
        xaxis_rangeslider_visible=False,
        paper_bgcolor="#11161F",
        plot_bgcolor="#11161F",
        dragmode="drawline",
        newshape=dict(line_color="#FACC15", line_width=2),
    )

    plotly_config = {
        "modeBarButtonsToAdd": [
            "drawline", "drawopenpath", "drawclosedpath",
            "drawcircle", "drawrect", "eraseshape"
        ],
        "displaylogo": False
    }
    st.plotly_chart(fig, use_container_width=True, config=plotly_config)
    st.caption("💡 팁: 차트 위에서 **마우스를 드래그하면 추세선**이 그려지며, 오른쪽 위 툴바에서 사각형·원·지우개를 쓸 수 있습니다.")
else:
    st.warning(f"'{custom_ticker}' 데이터를 찾을 수 없습니다. 티커 철자를 확인해 주세요. (예: 한국 주식은 뒤에 `.KS` 또는 `.KQ` 붙이기)")

st.divider()

# 9. 하단 뉴스 브리핑 (실제 언론사 이미지 포함)
st.subheader("📰 시장 핵심 뉴스 브리핑")
tab_econ, tab_policy, tab_pol = st.tabs(["💰 경제·증시", "🏛️ 정책·금리", "🗳️ 정치·대외"])

categories = [
    (tab_econ, "경제·증시", [
        ("매일경제", "https://www.mk.co.kr/rss/30100041/"),
        ("한국경제", "https://www.hankyung.com/feed/finance"),
        ("구글경제", f"https://news.google.com/rss/search?q={urllib.parse.quote('코스피 증시 환율 반도체')}&hl=ko&gl=KR&ceid=KR:ko"),
    ]),
    (tab_policy, "정책·금리", [
        ("매일경제", "https://www.mk.co.kr/rss/30000001/"),
        ("한국경제", "https://www.hankyung.com/feed/economy"),
        ("구글정책", f"https://news.google.com/rss/search?q={urllib.parse.quote('한국은행 금리 정부 경제정책')}&hl=ko&gl=KR&ceid=KR:ko"),
    ]),
    (tab_pol, "정치·대외", [
        ("한국경제", "https://www.hankyung.com/feed/politics"),
        ("구글정치", f"https://news.google.com/rss/search?q={urllib.parse.quote('국회 경제법안 관세 무역')}&hl=ko&gl=KR&ceid=KR:ko"),
    ]),
]

for tab, cat_name, urls in categories:
    with tab:
        news_list = fetch_rss_news(urls, count=7)
        if st.button(f"🤖 [{cat_name}] AI 핵심 요약 보기", key=f"ai_{cat_name}", type="primary", use_container_width=True):
            with st.spinner("시장 연관성 높은 이슈를 분석 중입니다..."):
                st.info(run_ai_brief(cat_name, news_list))

        for item in news_list:
            with st.container(border=True):
                if item["image"]:
                    img_col, txt_col = st.columns([1, 4], vertical_alignment="center")
                    with img_col:
                        st.image(item["image"], use_container_width=True)
                    with txt_col:
                        st.markdown(f"**[{item['title']}]({item['link']})**")
                        st.caption(f"🏷️ {item['source']}  ·  🕒 {item['published']}")
                else:
                    st.markdown(f"**[{item['title']}]({item['link']})**")
                    st.caption(f"🏷️ {item['source']}  ·  🕒 {item['published']}")
