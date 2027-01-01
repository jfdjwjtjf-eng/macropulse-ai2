import streamlit as st
import feedparser
import urllib.parse
import yfinance as yf
import plotly.graph_objects as go

# 1. 페이지 기본 설정
st.set_page_config(page_title="MacroPulse AI | 주요 지표·공공데이터·글로벌 차트", page_icon="📊", layout="wide")

# 2. 로그인 화면 (APP_USER / APP_PASSWORD 기반)
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False
if "selected_ticker_input" not in st.session_state:
    st.session_state["selected_ticker_input"] = "AAPL"

def show_login():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        with st.container(border=True):
            st.title("📊 MacroPulse AI")
            st.caption("글로벌 주요 경제 수치 · 공공기관/언론 브리핑 · 전 세계 차트")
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

# 3. 상단 헤더 & 로그아웃
head_left, head_right = st.columns([4, 1], vertical_alignment="center")
with head_left:
    st.title("📊 MacroPulse AI")
    st.caption("핵심 거시·시장 수치 해설 · 공공기관/주요 언론 브리핑 · 전 세계 기업 통합 차트 (참고용 정보 · 투자 권유 아님)")
with head_right:
    if st.button("로그아웃", use_container_width=True):
        st.session_state["logged_in"] = False
        st.rerun()

# 4. 시장 데이터 수집 함수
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

# ==========================================
# [추가 기능 1] 시장 심리 · 위험도 신호등
# ==========================================
vix_curr, _, _, _ = get_market_data("^VIX", period="5d")
fx_curr, _, _, _ = get_market_data("KRW=X", period="5d")
tnx_curr, _, _, _ = get_market_data("^TNX", period="5d")

risk_score = 0
risk_reasons = []
if vix_curr is not None:
    if vix_curr >= 30:
        risk_score += 2
        risk_reasons.append(f"VIX 공포지수 높음({vix_curr:.1f})")
    elif vix_curr >= 20:
        risk_score += 1
        risk_reasons.append(f"VIX 약간 높음({vix_curr:.1f})")
if fx_curr is not None and fx_curr >= 1400:
    risk_score += 1
    risk_reasons.append(f"원/달러 고환율 부담({fx_curr:,.1f}원)")
if tnx_curr is not None and tnx_curr >= 4.5:
    risk_score += 1
    risk_reasons.append(f"미 10년물 금리 높음({tnx_curr:.2f}%)")

if risk_score >= 3:
    st.error(f"🔴 **시장 위험도 신호등: 변동성 확대 (주의)** — {', '.join(risk_reasons) if risk_reasons else '단기 급등락 경계'}")
elif risk_score >= 1:
    st.warning(f"🟡 **시장 위험도 신호등: 주의 (중립)** — {', '.join(risk_reasons) if risk_reasons else '일부 지표 경계 필요'}")
else:
    st.success("🟢 **시장 위험도 신호등: 안정** — VIX·환율·미 국채금리가 모두 안정 범위 내에 있습니다.")

# ==========================================
# [구역 1] 상단: 주요 수치 및 해설
# ==========================================
st.subheader("📌 주요 경제 · 시장 핵심 수치 및 해설")

key_indicators = [
    ("코스피 (KOSPI)", "^KS11", "pt", "국내 유가증권시장 대표 지수. 한국 대형 상장기업 전반의 체력을 보여줍니다."),
    ("코스닥 (KOSDAQ)", "^KQ11", "pt", "국내 중소·벤처·기술주 중심 지수. 성장주 투자 심리에 민감합니다."),
    ("나스닥 (NASDAQ)", "^IXIC", "pt", "미국 빅테크·기술주 중심 지수. 글로벌 AI·반도체 흐름의 선행 지표입니다."),
    ("S&P 500", "^GSPC", "pt", "미국 대표 500대 기업 지수. 전 세계 자산 시장의 기준점 역할을 합니다."),
    ("원/달러 환율", "KRW=X", "원", "1달러당 원화 가치. 상승 시 수출 기업에 우호적이나 외국인 자금 이탈·물가 상승 부담이 커집니다."),
    ("미국 10년물 국채금리", "^TNX", "%", "글로벌 시장금리의 기준. 오르면 주식(특히 기술주) 할인율 부담이 커지고 달러 강세로 이어지기 쉽습니다."),
    ("WTI 국제유가", "CL=F", "$", "글로벌 원유 가격 기준. 급등하면 에너지·운송 비용과 소비자물가(인플레이션)를 자극합니다."),
    ("국제 금 선물 (Gold)", "GC=F", "$", "대표 안전자산. 실질금리 하락, 지정학적 불안, 달러 약세 국면에서 강세를 보입니다."),
    ("달러 인덱스 (DXY)", "DX-Y.NYB", "pt", "주요 6개국 통화 대비 달러 가치. 높을수록 신흥국 증시와 원자재 가격에 부담이 됩니다."),
    ("변동성 지수 (VIX)", "^VIX", "pt", "일명 '공포지수'. 20 이하이면 안정, 30 이상이면 시장 불안과 급등락 가능성을 시사합니다."),
]

for row_start in range(0, len(key_indicators), 5):
    cols = st.columns(5)
    for col, (name, ticker, unit, desc) in zip(cols, key_indicators[row_start:row_start+5]):
        curr, diff, pct, _ = get_market_data(ticker, period="5d")
        with col:
            with st.container(border=True):
                if curr is not None:
                    val_str = f"{curr:,.2f}{unit}" if unit in ["%", "$", "원"] else f"{curr:,.2f}"
                    st.metric(label=name, value=val_str, delta=f"{pct:+.2f}%")
                else:
                    st.metric(label=name, value="-", delta="수신 지연")
                st.caption(desc)

with st.expander("📖 주요 거시경제 수치 한눈에 읽기 (금리 · 물가 · 환율 · 성장률 해설)", expanded=False):
    st.markdown("""
    * **기준금리 (한국은행 / 미국 연준):** 중앙은행이 시중 은행에 적용하는 정책금리. 금리를 올리면 물가 안정·달러/원화 가치 방어에 도움이 되지만, 대출 이자 부담이 늘어 증시·부동산에는 부담이 됩니다.
    * **소비자물가지수 (CPI / 통계청·국가데이터처):** 가계가 소비하는 상품·서비스의 가격 변동을 나타낸 지표. 예상치보다 높게 나오면 금리 인하가 늦어질 수 있어 시장이 민감하게 반응합니다.
    * **고용·실업률 (통계청 / 미국 노동부):** 경기 과열 또는 침체 여부를 판단하는 핵심 지표. 너무 뜨거우면 물가 압력이 커지고, 급격히 악화되면 경기 침체 우려가 부각됩니다.
    * **장단기 금리차 (미국 10년물 - 2년물):** 장기금리가 단기금리보다 낮아지는 역전 현상 이후 정상화되는 시기는 전통적으로 경기 둔화 여부를 점검하는 중요한 신호로 활용됩니다.
    * **기업 공시·실적 (금융감독원 DART / 미국 SEC):** 상장기업의 매출·영업이익·유상증자·지분 변동 등 펀더멘털을 확인하는 가장 정확한 1차 자료입니다.
    """)

# [추가 기능 2] 주요 경제 지표 발표 체크리스트 (캘린더)
with st.expander("📅 주요 경제 지표 발표 정례 일정 (월간 체크포인트)", expanded=False):
    st.markdown("""
    * **한국은행 금융통화위원회 (기준금리):** 연 8회 개최 (주로 목요일 오전 발표)
    * **미국 연준 FOMC (기준금리·점도표):** 연 8회 개최 (한국시간 목요일 새벽 발표)
    * **미국 소비자물가지수 (CPI):** 매월 중순 발표 (인플레이션 및 금리 방향의 핵심 변수)
    * **미국 비농업 고용보고서 (NFP):** 매월 첫째 주 금요일 밤 발표 (경기 침체·과열 판단)
    * **한국 통계청 소비자물가·고용동향:** 매월 초·중순 발표
    """)

st.divider()

# ==========================================
# [구역 2] 중간: 발간지 · 공공기관(한국은행·통계청·금감원) & 여러 신문사 브리핑
# ==========================================
st.subheader("🏛️ 발간지 · 공공기관 · 주요 신문사 브리핑 (원문 이동형)")

IMG_MAP = {
    "한국은행": "https://images.unsplash.com/photo-1541354329998-f4d9a9f9297f?w=400&q=80",
    "통계청": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=400&q=80",
    "금융감독원": "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=400&q=80",
    "신문사": "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&q=80",
}

@st.cache_data(ttl=300)
def fetch_safe_news(query, default_img, count=6):
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
    feed = feedparser.parse(url)
    items = []
    seen = set()
    for entry in feed.entries:
        parts = entry.title.rsplit(" - ", 1)
        title = parts[0].strip()
        source = parts[1].strip() if len(parts) > 1 else "원문 출처"
        if title in seen:
            continue
        seen.add(title)
        items.append({
            "title": title,
            "source": source,
            "link": entry.link,
            "published": entry.get("published", "")[:16],
            "image": default_img
        })
        if len(items) >= count:
            break
    return items

tab_bok, tab_kostat, tab_fss, tab_press = st.tabs([
    "🏦 한국은행",
    "📊 통계청 (국가데이터처)",
    "🛡️ 금융감독원",
    "📰 여러 신문사 (경제·증시)"
])

feed_configs = [
    (tab_bok, "한국은행 기준금리 통화신용정책 경제전망 보도자료", IMG_MAP["한국은행"]),
    (tab_kostat, "통계청 OR 국가데이터처 소비자물가 고용동향 산업활동동향", IMG_MAP["통계청"]),
    (tab_fss, "금융감독원 보도자료 공시 가계부채 증시안정", IMG_MAP["금융감독원"]),
    (tab_press, "한국경제 OR 매일경제 OR 서울경제 OR 연합뉴스 경제 증시 금리 환율", IMG_MAP["신문사"]),
]

for tab, query, img_url in feed_configs:
    with tab:
        news_list = fetch_safe_news(query, img_url, count=6)
        if not news_list:
            st.info("최신 자료를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")
            continue
        for item in news_list:
            with st.container(border=True):
                img_col, txt_col = st.columns([1, 4], vertical_alignment="center")
                with img_col:
                    st.image(item["image"], use_container_width=True)
                with txt_col:
                    st.markdown(f"**[{item['title']}]({item['link']})**")
                    st.caption(f"출처: {item['source']}  ·  {item['published']}  ·  클릭 시 원문 이동")

with st.expander("🔗 공식 기관 원문 · 통계 발간지 바로가기"):
    l1, l2, l3, l4 = st.columns(4)
    with l1:
        st.link_button("한국은행 ECOS", "https://ecos.bok.or.kr", use_container_width=True)
    with l2:
        st.link_button("국가통계포털 KOSIS", "https://kosis.kr", use_container_width=True)
    with l3:
        st.link_button("금감원 DART 공시", "https://dart.fss.or.kr", use_container_width=True)
    with l4:
        st.link_button("미국 연준 FRED", "https://fred.stlouisfed.org", use_container_width=True)

st.divider()

# ==========================================
# [구역 3] 맨 밑: 전 세계 모든 나라 차트 · 즐겨찾기 · 두 종목 비교 · CSV 다운로드
# ==========================================
st.subheader("🌍 전 세계 모든 나라 주식 차트 · 회사명 통합 검색")

# [추가 기능 3] 관심 종목 즐겨찾기 (원클릭 전환)
st.caption("⭐ **관심 종목 즐겨찾기 (클릭 시 아래 차트로 즉시 이동)**")
fav_stocks = [
    ("애플", "AAPL"), ("엔비디아", "NVDA"), ("테슬라", "TSLA"),
    ("삼성전자", "005930.KS"), ("SK하이닉스", "000660.KS"),
    ("코스피", "^KS11"), ("금 선물", "GC=F"), ("비트코인", "BTC-USD"),
]
fav_cols = st.columns(len(fav_stocks))
for col, (label, sym) in zip(fav_cols, fav_stocks):
    with col:
        if st.button(label, key=f"fav_{sym}", use_container_width=True):
            st.session_state["selected_ticker_input"] = sym

GLOBAL_STOCKS = {
    "직접 입력 / 즐겨찾기 사용": None,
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

sel_col, search_col, cmp_col = st.columns([1.1, 1.2, 1.1])
with sel_col:
    selected_label = st.selectbox("국가별 대표 기업 / 지수 빠른 선택", list(GLOBAL_STOCKS.keys()), index=0)
    if GLOBAL_STOCKS[selected_label]:
        st.session_state["selected_ticker_input"] = GLOBAL_STOCKS[selected_label]
with search_col:
    user_query = st.text_input(
        "회사명·티커 검색 (예: 005930.KS, MSFT, 7203.T)",
        value=st.session_state["selected_ticker_input"]
    ).strip()
with cmp_col:
    # [추가 기능 4] 비교 종목 입력
    compare_query = st.text_input(
        "⚖️ 비교 종목 추가 (선택, 예: 000660.KS, NVDA)",
        value=""
    ).strip()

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

ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1, 1, 1, 1])
with ctrl1:
    chart_type = st.selectbox("차트 종류", ["캔들스틱", "라인", "영역(Area)"])
with ctrl2:
    period = st.selectbox("기간", ["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)
with ctrl3:
    show_ma = st.checkbox("이동평균선 (MA5/20)", value=True)
with ctrl4:
    st.write("")  # 간격 맞춤

curr, diff, pct, df = get_market_data(target_ticker, period=period)
if df is not None and not df.empty:
    m_col, dl_col = st.columns([3, 1], vertical_alignment="center")
    with m_col:
        st.metric(f"{target_name} ({target_ticker})", f"{curr:,.2f}", f"{diff:+,.2f} ({pct:+.2f}%)")
    with dl_col:
        # [추가 기능 5] CSV 다운로드 버튼
        csv_data = df.to_csv().encode("utf-8-sig")
        st.download_button(
            label="📥 주가 데이터 CSV 저장",
            data=csv_data,
            file_name=f"{target_ticker}_{period}.csv",
            mime="text/csv",
            use_container_width=True
        )

    # 비교 종목이 입력된 경우 → 두 종목 수익률(%) 비교 차트 표시
    if compare_query:
        cmp_ticker, cmp_name = resolve_ticker(compare_query)
        _, _, _, cmp_df = get_market_data(cmp_ticker, period=period)
        if cmp_df is not None and not cmp_df.empty:
            base_ret = (df["Close"] / df["Close"].iloc[0] - 1) * 100
            cmp_ret = (cmp_df["Close"] / cmp_df["Close"].iloc[0] - 1) * 100
            fig_cmp = go.Figure()
            fig_cmp.add_trace(go.Scatter(x=df.index, y=base_ret, mode="lines", name=f"{target_name} ({target_ticker})", line=dict(color="#38BDF8", width=2.2)))
            fig_cmp.add_trace(go.Scatter(x=cmp_df.index, y=cmp_ret, mode="lines", name=f"{cmp_name} ({cmp_ticker})", line=dict(color="#F59E0B", width=2.2)))
            fig_cmp.update_layout(
                title=f"기간 내 수익률(%) 비교: {target_ticker} vs {cmp_ticker}",
                yaxis_title="시작일 대비 등락률 (%)",
                template="plotly_dark",
                height=440,
                margin=dict(l=10, r=10, t=40, b=10),
                paper_bgcolor="#11161F",
                plot_bgcolor="#11161F",
            )
            st.plotly_chart(fig_cmp, use_container_width=True, config={"displaylogo": False})
        else:
            st.warning(f"비교 종목 '{compare_query}' 데이터를 찾을 수 없습니다.")
    else:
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
    st.warning(f"'{user_query}' 데이터를 찾을 수 없습니다. 정확한 영문 회사명 또는 티커(예: 한국 `.KS`/`.KQ`, 일본 `.T`, 홍콩 `.HK`)를 입력해 보세요.")

st.divider()
st.caption("※ 본 서비스는 투자 권유·자문을 목적으로 하지 않으며, 공공기관 발표(한국은행·통계청/국가데이터처·금융감독원) 및 공개 시장 데이터를 바탕으로 한 참고용 정보 도구입니다. 모든 기사 저작권은 해당 언론사에 있습니다.")
