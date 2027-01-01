import streamlit as st
import feedparser
import google.generativeai as genai
import urllib.parse
import yfinance as yf
import plotly.graph_objects as go

# 1. 페이지 기본 설정
st.set_page_config(page_title="MacroPulse AI | 공공데이터·글로벌 차트", page_icon="📊", layout="wide")

# 2. 로그인 화면
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

def show_login():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        with st.container(border=True):
            st.title("📊 MacroPulse AI")
            st.caption("공공기관(한국은행·통계청·금감원) 브리핑 & 전 세계 기업 통합 차트")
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

# 3. 상단 헤더 & 로그아웃 (티커 바 제거)
head_left, head_right = st.columns([4, 1], vertical_alignment="center")
with head_left:
    st.title("📊 MacroPulse AI")
    st.caption("공공데이터 기반 AI 시장 브리핑 & 글로벌 전 종목 차트 (투자 권유 아님 · 참고용 정보)")
with head_right:
    if st.button("로그아웃", use_container_width=True):
        st.session_state["logged_in"] = False
        st.rerun()

# 4. 데이터 수집 함수들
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

# 공공기관별 안전 이미지 (Unsplash 무료 상업적 라이선스 이미지)
IMG_MAP = {
    "한국은행": "https://images.unsplash.com/photo-1541354329998-f4d9a9f9297f?w=400&q=80",
    "통계청·국가데이터처": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=400&q=80",
    "금융감독원": "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=400&q=80",
    "종합 경제·정책": "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&q=80",
}

@st.cache_data(ttl=300)
def fetch_public_news(query, default_img, count=6):
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
    feed = feedparser.parse(url)
    items = []
    seen = set()
    for entry in feed.entries:
        raw_title = entry.title
        parts = raw_title.rsplit(" - ", 1)
        title = parts[0].strip()
        source = parts[1].strip() if len(parts) > 1 else "공공·언론 원문"
        if title in seen:
            continue
        seen.add(title)
        pub = entry.get("published", "")[:16]
        items.append({
            "title": title,
            "source": source,
            "link": entry.link,
            "published": pub,
            "image": default_img
        })
        if len(items) >= count:
            break
    return items

def run_ai_public_analysis(category_name, news_items):
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        return "⚠️ Streamlit 설정(Secrets)에 `GEMINI_API_KEY`를 등록하면 자동 AI 분석이 활성화됩니다."
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-2.5-flash")
    titles = "\n".join([f"- {n['title']}" for n in news_items[:6]])
    prompt = f"""
너는 거시경제 및 공공데이터 분석 AI야. 아래 [{category_name}] 관련 최신 발표·보도자료 헤드라인을 종합해서 시장에 미치는 영향을 분석해 줘.
(특정 종목 매수/매도 추천은 절대 금지)

[자료 목록]
{titles}

[출력 형식]
1. **핵심 키워드 3개:** (#키워드)
2. **정책·지표 핵심 요약:** 2줄
3. **시장 영향도:** 긍정 / 부정 / 중립 (이유 1줄)
4. **체크할 섹터 및 지표:** 금리·환율·물가·관련 산업 1~2줄
"""
    return model.generate_content(prompt).text

# 5. 상단 핵심 시장 지표 전광판 (5개)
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

# 6. 공공기관 소식 & 이미지 브리핑 (한국은행 · 통계청 · 금감원)
st.subheader("🏛️ 공공기관 공식 발표 · 경제 브리핑")

tab_bok, tab_kostat, tab_fss, tab_all = st.tabs([
    "🏦 한국은행",
    "📊 통계청(국가데이터처)",
    "🛡️ 금융감독원",
    "🌐 종합 경제·정책"
])

public_categories = [
    (tab_bok, "한국은행", "한국은행 기준금리 통화신용정책 보도자료", IMG_MAP["한국은행"]),
    (tab_kostat, "통계청·국가데이터처", "통계청 OR 국가데이터처 소비자물가 고용 산업활동동향", IMG_MAP["통계청·국가데이터처"]),
    (tab_fss, "금융감독원", "금융감독원 보도자료 공시 증시 금융안정", IMG_MAP["금융감독원"]),
    (tab_all, "종합 경제·정책", "기획재정부 경제정책방향 한국은행 금감원 발표", IMG_MAP["종합 경제·정책"]),
]

for tab, cat_name, query, img_url in public_categories:
    with tab:
        news_list = fetch_public_news(query, img_url, count=6)
        if st.button(f"🤖 [{cat_name}] AI 핵심 영향 분석 보기", key=f"ai_{cat_name}", type="primary", use_container_width=True):
            with st.spinner(f"{cat_name} 자료를 AI로 분석 중입니다..."):
                st.info(run_ai_public_analysis(cat_name, news_list))

        for item in news_list:
            with st.container(border=True):
                img_col, txt_col = st.columns([1, 4], vertical_alignment="center")
                with img_col:
                    st.image(item["image"], use_container_width=True)
                with txt_col:
                    st.markdown(f"**[{item['title']}]({item['link']})**")
                    st.caption(f"출처: {item['source']}  ·  {item['published']}  ·  클릭 시 원문 이동")

st.divider()

# 7. 맨 밑: 전 세계 모든 나라 차트 & 회사명 통합 검색
st.subheader("🌍 전 세계 모든 나라 주식 차트 · 회사명 통합 검색")

# 전 세계 주요 기업·지수 프리셋 (회사명 한글/영문으로 바로 선택 가능)
GLOBAL_STOCKS = {
    "직접 입력 (전 세계 모든 티커/회사명 검색)": None,
    "[미국] 애플 (Apple) - AAPL": "AAPL",
    "[미국] 엔비디아 (NVIDIA) - NVDA": "NVDA",
    "[미국] 테슬라 (Tesla) - TSLA": "TSLA",
    "[미국] 마이크로소프트 (Microsoft) - MSFT": "MSFT",
    "[미국] 아마존 (Amazon) - AMZN": "AMZN",
    "[미국] 구글 (Alphabet) - GOOGL": "GOOGL",
    "[미국] 메타 (Meta) - META": "META",
    "[한국] 삼성전자 - 005930.KS": "005930.KS",
    "[한국] SK하이닉스 - 000660.KS": "000660.KS",
    "[한국] 현대차 - 005380.KS": "005380.KS",
    "[한국] LG에너지솔루션 - 373220.KS": "373220.KS",
    "[한국] NAVER - 035420.KS": "035420.KS",
    "[한국] 코스피 지수 - ^KS11": "^KS11",
    "[한국] 코스닥 지수 - ^KQ11": "^KQ11",
    "[일본] 도요타 (Toyota) - 7203.T": "7203.T",
    "[일본] 소니 (Sony) - 6758.T": "6758.T",
    "[일본] 닛케이 225 - ^N225": "^N225",
    "[중국] 알리바바 (Alibaba) - BABA": "BABA",
    "[중국] 상하이 종합 - 000001.SS": "000001.SS",
    "[홍콩] 텐센트 (Tencent) - 0700.HK": "0700.HK",
    "[홍콩] 항셍 지수 - ^HSI": "^HSI",
    "[대만] TSMC - 2330.TW": "2330.TW",
    "[독일] SAP - SAP.DE": "SAP.DE",
    "[독일] DAX 지수 - ^GDAXI": "^GDAXI",
    "[프랑스] LVMH - MC.PA": "MC.PA",
    "[영국] FTSE 100 - ^FTSE": "^FTSE",
    "[인도] 릴라이언스 - RELIANCE.NS": "RELIANCE.NS",
    "[원자재] 금 선물 (Gold) - GC=F": "GC=F",
    "[원자재] WTI 유가 - CL=F": "CL=F",
    "[환율] 원/달러 (USD/KRW) - KRW=X": "KRW=X",
    "[가상자산] 비트코인 (Bitcoin) - BTC-USD": "BTC-USD",
}

sel_col, search_col = st.columns([1.2, 1.3])
with sel_col:
    selected_label = st.selectbox("국가별 대표 기업 / 지수 빠른 선택", list(GLOBAL_STOCKS.keys()), index=1)
with search_col:
    default_val = GLOBAL_STOCKS[selected_label] if GLOBAL_STOCKS[selected_label] else "AAPL"
    user_query = st.text_input(
        "또는 전 세계 회사명·티커 직접 검색 (예: 005930.KS, MSFT, 7203.T, TSLA)",
        value=default_val
    ).strip()

# 회사명/키워드 → 티커 자동 변환 (yfinance Search 활용)
@st.cache_data(ttl=600)
def resolve_ticker(q):
    if not q:
        return "AAPL", "Apple Inc."
    try:
        search = yf.Search(q, max_results=1)
        if search.quotes:
            item = search.quotes[0]
            return item.get("symbol", q.upper()), item.get("longname") or item.get("shortname") or q.upper()
    except Exception:
        pass
    return q.upper(), q.upper()

target_ticker, target_name = resolve_ticker(user_query)

ctrl1, ctrl2, ctrl3 = st.columns([1, 1, 1])
with ctrl1:
    chart_type = st.selectbox("차트 종류", ["캔들스틱", "라인", "영역(Area)"])
with ctrl2:
    period = st.selectbox("기간", ["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)
with ctrl3:
    show_ma = st.checkbox("이동평균선 (MA5/20)", value=True)

curr, diff, pct, df = get_market_data(target_ticker, period=period)
if df is not None and not df.empty:
    st.metric(f"{target_name} ({target_ticker})", f"{curr:,.2f}", f"{diff:+,.2f} ({pct:+.2f}%)")
    fig = go.Figure()

    if chart_type == "캔들스틱":
        fig.add_trace(go.Candlestick(
            x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
            name=target_ticker,
            increasing_line_color="#FF4B4B",
            decreasing_line_color="#3B82F6"
        ))
    elif chart_type == "라인":
        fig.add_trace(go.Scatter(
            x=df.index, y=df["Close"], mode="lines", name=target_ticker,
            line=dict(color="#38BDF8", width=2)
        ))
    else:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["Close"], mode="lines", name=target_ticker,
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
        height=480,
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
    st.warning(f"'{user_query}' 데이터를 찾을 수 없습니다. 정확한 영문 회사명 또는 티커(예: 한국 주식은 `.KS`/`.KQ`, 일본 `.T`, 홍콩 `.HK`)를 입력해 보세요.")

st.divider()
st.caption("※ 본 서비스는 투자 권유·자문을 목적으로 하지 않으며, 공공기관 발표(한국은행·통계청/국가데이터처·금융감독원) 및 공개 시장 데이터를 바탕으로 한 참고용 정보 도구입니다.")
