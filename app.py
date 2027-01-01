import streamlit as st
import feedparser
import google.generativeai as genai
import urllib.parse
import yfinance as yf
import plotly.graph_objects as go
import requests
from bs4 import BeautifulSoup
import re

# 1. 화면 기본 설정 & 커스텀 CSS (카드 디자인)
st.set_page_config(page_title="MacroPulse AI", page_icon="📈", layout="wide")

st.markdown("""
<style>
.news-card {
    background-color: #1E222A;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 12px;
    border: 1px solid #2E3440;
}
.news-title {
    font-size: 16px;
    font-weight: 700;
    color: #E5E9F0;
    text-decoration: none;
}
.news-title:hover { color: #88C0D0; }
.news-meta {
    font-size: 12px;
    color: #81A1C1;
    margin-top: 6px;
}
</style>
""", unsafe_allow_html=True)

st.title("📈 MacroPulse AI")
st.caption("정책 · 경제 · 정치 실시간 뉴스 및 AI 시장 방향성 대시보드")

# 2. 사이드바 설정
with st.sidebar:
    st.header("⚙️ 설정")
    api_key = st.text_input("Gemini API 키 입력", type="password", help="Google AI Studio 무료 발급")
    num_news = st.slider("카테고리별 뉴스 개수", min_value=3, max_value=8, value=5)
    
    st.divider()
    st.subheader("📊 차트 종목 선택")
    ticker_map = {
        "코스피 (KOSPI)": "^KS11",
        "코스닥 (KOSDAQ)": "^KQ11",
        "삼성전자": "005930.KS",
        "나스닥 (NASDAQ)": "^IXIC",
        "S&P 500": "^GSPC",
        "엔비디아 (NVDA)": "NVDA",
        "원/달러 환율": "KRW=X"
    }
    selected_name = st.selectbox("보고 싶은 지수/종목", list(ticker_map.keys()))
    selected_ticker = ticker_map[selected_name]
    chart_period = st.select_slider("차트 기간", options=["5d", "1mo", "3mo", "6mo", "1y"], value="1mo")
    
    run_ai = st.button("🤖 AI 리포트 생성하기", type="primary", use_container_width=True)

# 3. 유틸 함수: 썸네일 이미지 추출 (실패 시 기본 이미지)
FALLBACK_IMG = "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&q=80"

@st.cache_data(ttl=600)
def get_thumbnail(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get(url, headers=headers, timeout=2.5, allow_redirects=True)
        soup = BeautifulSoup(res.text, "html.parser")
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            return og_img["content"]
    except Exception:
        pass
    return FALLBACK_IMG

# 4. 구글 뉴스 RSS 수집 함수
@st.cache_data(ttl=300)
def fetch_news(query, count):
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
    feed = feedparser.parse(url)
    results = []
    for entry in feed.entries[:count]:
        # summary 안에 이미지 태그가 있으면 먼저 사용
        img_url = None
        if "summary" in entry:
            match = re.search(r'<img[^>]+src="([^"]+)"', entry.summary)
            if match:
                img_url = match.group(1)
        if not img_url:
            img_url = get_thumbnail(entry.link)
        
        results.append({
            "title": entry.title,
            "link": entry.link,
            "published": entry.get("published", "")[:16],
            "image": img_url
        })
    return results

# 5. 주식 차트 그리기 함수
@st.cache_data(ttl=300)
def fetch_stock_data(ticker, period):
    df = yf.Ticker(ticker).history(period=period)
    return df

# 6. Gemini AI 분석 함수
def analyze_news(category_name, news_items, key):
    genai.configure(api_key=key)
    model = genai.GenerativeModel("gemini-2.5-flash")
    formatted = "\n".join([f"{i+1}. {item['title']}" for i, item in enumerate(news_items)])
    prompt = f"""
너는 객관적인 거시경제/시장 분석 AI야. 아래 [{category_name}] 분야 최신 뉴스들을 분석해서 투자자가 시장 방향성을 모색할 수 있도록 정리해 줘.
(주의: 특정 종목의 매수/매도를 직접 추천하지 말고, 객관적인 영향과 방향성만 제시해.)

[뉴스 목록]
{formatted}

[출력 형식]
- **핵심 흐름 요약 (2줄)**
- **시장 영향:** 호재 / 악재 / 중립 중 택1
- **연관 섹터 및 체크포인트:** 관련 산업·지표
"""
    return model.generate_content(prompt).text

# 7. 메인 레이아웃: 왼쪽(뉴스+카테고리) / 오른쪽(실시간 차트)
left_col, right_col = st.columns([1.35, 1], gap="large")

with left_col:
    tab_policy, tab_econ, tab_pol = st.tabs(["🏛️ 정책", "💰 경제", "🗳️ 정치"])
    
    categories = [
        (tab_policy, "정책", "한국 경제 정책 정부 발표"),
        (tab_econ, "경제", "한국 주식 경제 금리 환율"),
        (tab_pol, "정치", "한국 정치 국회 주요 뉴스")
    ]
    
    for tab, cat_name, query in categories:
        with tab:
            news_list = fetch_news(query, num_news)
            if not news_list:
                st.info("뉴스를 불러오지 못했습니다.")
                continue
            
            # AI 리포트 버튼 클릭 시 분석 출력
            if run_ai:
                if not api_key:
                    st.warning("왼쪽 사이드바에 Gemini API 키를 먼저 입력해 주세요.")
                else:
                    with st.spinner(f"[{cat_name}] 뉴스를 AI로 분석 중..."):
                        try:
                            report = analyze_news(cat_name, news_list, api_key)
                            with st.expander(f"🤖 AI {cat_name} 시장 방향성 리포트", expanded=True):
                                st.markdown(report)
                        except Exception as e:
                            st.error(f"AI 분석 오류: {e}")
            
            # 뉴스 카드 렌더링 (이미지 + 제목)
            for item in news_list:
                st.markdown('<div class="news-card">', unsafe_allow_html=True)
                img_col, txt_col = st.columns([1, 2.5], vertical_alignment="center")
                with img_col:
                    st.image(item["image"], use_container_width=True)
                with txt_col:
                    st.markdown(f'<a class="news-title" href="{item["link"]}" target="_blank">{item["title"]}</a>', unsafe_allow_html=True)
                    st.markdown(f'<div class="news-meta">🕒 {item["published"]}</div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)

with right_col:
    st.subheader(f"📊 {selected_name} 차트")
    df = fetch_stock_data(selected_ticker, chart_period)
    
    if not df.empty:
        latest = df["Close"].iloc[-1]
        prev = df["Close"].iloc[-2] if len(df) > 1 else latest
        diff = latest - prev
        pct = (diff / prev * 100) if prev != 0 else 0
        
        st.metric(
            label=f"현재가 ({selected_ticker})",
            value=f"{latest:,.2f}",
            delta=f"{diff:+,.2f} ({pct:+.2f}%)"
        )
        
        # 인터랙티브 캔들스틱 차트
        fig = go.Figure(data=[go.Candlestick(
            x=df.index,
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            increasing_line_color="#FF4B4B",  # 한국식 상승=빨강
            decreasing_line_color="#3B82F6"   # 한국식 하락=파랑
        )])
        fig.update_layout(
            template="plotly_dark",
            height=420,
            margin=dict(l=10, r=10, t=20, b=10),
            xaxis_rangeslider_visible=False,
            paper_bgcolor="#1E222A",
            plot_bgcolor="#1E222A"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("차트 데이터를 불러오지 못했습니다.")
