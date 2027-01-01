import streamlit as st
import feedparser
import google.generativeai as genai
import urllib.parse
import yfinance as yf
import plotly.graph_objects as go
import re

# 1. 페이지 기본 설정
st.set_page_config(page_title="MacroPulse AI | 경제·증시 브리핑", page_icon="📈", layout="wide")

# 2. 로그인 화면 (API 키 입력 대신 회원 로그인 방식)
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

def show_login():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        with st.container(border=True):
            st.title("📈 MacroPulse AI")
            st.caption("시장과 연관성 높은 핵심 경제·정책 뉴스 및 멀티 차트 대시보드")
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
            st.caption("※ 테스트 계정: 아이디 `user` / 비밀번호 `1234`")

if not st.session_state["logged_in"]:
    show_login()
    st.stop()

# 3. 상단 헤더 & 로그아웃
head_left, head_right = st.columns([4, 1], vertical_alignment="center")
with head_left:
    st.title("📈 MacroPulse AI")
    st.caption("시장 연관성 중심 실시간 경제·정책·정치 브리핑 (투자 권유 아님 · 참고용 데이터)")
with head_right:
    if st.button("로그아웃", use_container_width=True):
        st.session_state["logged_in"] = False
        st.rerun()

# 4. 데이터 수집 함수들
@st.cache_data(ttl=300)
def get_market_metric(ticker):
    try:
        df = yf.Ticker(ticker).history(period="5d")
        if len(df) >= 2:
            curr = df["Close"].iloc[-1]
            prev = df["Close"].iloc[-2]
            diff = curr - prev
            pct = (diff / prev) * 100
            return curr, diff, pct, df
        elif len(df) == 1:
            curr = df["Close"].iloc[-1]
            return curr, 0, 0, df
    except Exception:
        pass
    return None, 0, 0, None

@st.cache_data(ttl=300)
def fetch_rss_news(rss_urls, count=8):
    items = []
    seen = set()
    for source_name, url in rss_urls:
        feed = feedparser.parse(url)
        for entry in feed.entries:
            title = re.sub(r"\s*-\s*[^-]+$", "", entry.title).strip()
            if title in seen:
                continue
            seen.add(title)
            pub = entry.get("published", "")[:16]
            items.append({
                "title": title,
                "link": entry.link,
                "source": source_name,
                "published": pub
            })
            if len(items) >= count:
                return items
    return items

def make_mini_chart(df, title, color="#FF4B4B"):
    fig = go.Figure()
    if df is not None and not df.empty:
        is_up = df["Close"].iloc[-1] >= df["Close"].iloc[0]
        line_color = "#FF4B4B" if is_up else "#3B82F6"
        fig.add_trace(go.Scatter(
            x=df.index, y=df["Close"],
            mode="lines",
            line=dict(color=line_color, width=2),
            fill="tozeroy",
            fillcolor="rgba(255,75,75,0.12)" if is_up else "rgba(59,130,246,0.12)"
        ))
    fig.update_layout(
        title=dict(text=title, font=dict(size=13, color="#E5E9F0")),
        template="plotly_dark",
        height=175,
        margin=dict(l=8, r=8, t=30, b=8),
        paper_bgcolor="#161A22",
        plot_bgcolor="#161A22",
        xaxis=dict(showgrid=False, tickfont=dict(size=10)),
        yaxis=dict(showgrid=True, gridcolor="#252A34", tickfont=dict(size=10))
    )
    return fig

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

# 5. 상단 핵심 시장 지표 전광판 (5개 동시 표시)
indices = [
    ("코스피", "^KS11"),
    ("코스닥", "^KQ11"),
    ("나스닥", "^IXIC"),
    ("S&P 500", "^GSPC"),
    ("원/달러 환율", "KRW=X"),
]

metric_cols = st.columns(len(indices))
chart_dfs = {}
for col, (name, ticker) in zip(metric_cols, indices):
    curr, diff, pct, df = get_market_metric(ticker)
    chart_dfs[name] = (curr, pct, df)
    with col:
        with st.container(border=True):
            if curr is not None:
                st.metric(label=name, value=f"{curr:,.2f}", delta=f"{pct:+.2f}%")
            else:
                st.metric(label=name, value="-", delta="로딩 실패")

st.divider()

# 6. 메인 2단 레이아웃: 왼쪽(카테고리별 핵심 뉴스) / 오른쪽(4개 멀티 차트)
left_col, right_col = st.columns([1.3, 1.1], gap="large")

with left_col:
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
                    st.markdown(f"**[{item['title']}]({item['link']})**")
                    st.caption(f"🏷️ {item['source']}  ·  🕒 {item['published']}")

with right_col:
    st.subheader("📊 글로벌 · 국내 멀티 차트 (최근 5거래일)")
    samsung_curr, samsung_diff, samsung_pct, samsung_df = get_market_metric("005930.KS")

    r1c1, r1c2 = st.columns(2)
    with r1c1:
        st.plotly_chart(make_mini_chart(chart_dfs["코스피"][2], "코스피 (KOSPI)"), use_container_width=True)
    with r1c2:
        st.plotly_chart(make_mini_chart(chart_dfs["나스닥"][2], "나스닥 (NASDAQ)"), use_container_width=True)

    r2c1, r2c2 = st.columns(2)
    with r2c1:
        st.plotly_chart(make_mini_chart(chart_dfs["원/달러 환율"][2], "원/달러 환율 (USD/KRW)"), use_container_width=True)
    with r2c2:
        st.plotly_chart(make_mini_chart(samsung_df, "삼성전자 (005930)"), use_container_width=True)

    st.caption("※ 데이터 출처: Yahoo Finance (약간의 지연이 있을 수 있음) · 뉴스 출처: 한국경제 / 매일경제 / Google News RSS")
