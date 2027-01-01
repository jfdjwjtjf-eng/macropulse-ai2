import streamlit as st
import feedparser
import google.generativeai as genai
import urllib.parse

# 1. 화면 기본 설정
st.set_page_config(page_title="MacroPulse AI", page_icon="📈", layout="wide")
st.title("📈 MacroPulse AI")
st.caption("실시간 경제 뉴스 수집 및 AI 시장 방향성 분석 대시보드")

# 2. 사이드바 설정 (API 키 & 검색 키워드)
with st.sidebar:
    st.header("설정")
    api_key = st.text_input("Gemini API 키 입력", type="password", help="Google AI Studio에서 무료 발급 가능")
    keyword = st.text_input("검색 키워드", value="주식 경제 속보")
    num_news = st.slider("분석할 뉴스 개수", min_value=3, max_value=10, value=5)
    run_btn = st.button("실시간 뉴스 분석 시작", type="primary", use_container_width=True)

# 3. 구글 뉴스 RSS 수집 함수
@st.cache_data(ttl=300)  # 5분간 캐시 유지
def fetch_news(query, count):
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"
    feed = feedparser.parse(url)
    results = []
    for entry in feed.entries[:count]:
        results.append({
            "title": entry.title,
            "link": entry.link,
            "published": entry.get("published", "")
        })
    return results

# 4. Gemini AI 분석 함수
def analyze_news(news_items, key):
    genai.configure(api_key=key)
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    formatted_news = "\n".join(
        [f"{i+1}. {item['title']}" for i, item in enumerate(news_items)]
    )
    
    prompt = f"""
너는 객관적인 경제 뉴스 분석 알고리즘이야. 아래 최신 뉴스들을 각각 분석해서 투자자가 시장 방향성을 모색할 수 있도록 정리해 줘.
(주의: 특정 종목의 '매수/매도'를 직접 추천하지 말고, 객관적인 섹터 영향과 모색할 방향성만 제시해.)

[뉴스 목록]
{formatted_news}

[출력 형식 - 각 뉴스별로 번호를 맞춰서 작성]
- **감성:** 호재 / 악재 / 중립 중 택1 (중요도 10점 만점 표시)
- **연관 섹터:** 관련 산업/테마
- **1줄 요약 & 방향성:** 핵심 내용과 투자자가 체크할 포인트
"""
    response = model.generate_content(prompt)
    return response.text

# 5. 메인 실행 로직
if run_btn:
    if not api_key:
        st.warning("왼쪽 사이드바에 Gemini API 키를 먼저 입력해 주세요.")
    else:
        with st.spinner(f"'{keyword}' 최신 뉴스를 수집하고 AI로 분석 중입니다..."):
            news_list = fetch_news(keyword, num_news)
            
            if not news_list:
                st.error("뉴스를 불러오지 못했습니다. 키워드를 바꿔보세요.")
            else:
                # 원본 뉴스 목록 표시
                st.subheader(f"📰 수집된 최신 뉴스 ({len(news_list)}건)")
                for i, item in enumerate(news_list, 1):
                    st.markdown(f"**{i}. [{item['title']}]({item['link']})**  \n*{item['published']}*")
                
                st.divider()
                
                # AI 분석 리포트 표시
                st.subheader("🤖 AI 시장 방향성 리포트")
                try:
                    analysis_result = analyze_news(news_list, api_key)
                    st.markdown(analysis_result)
                except Exception as e:
                    st.error(f"AI 분석 중 오류가 발생했습니다: {e}")
else:
    st.info("왼쪽 사이드바에 Gemini API 키와 키워드(예: 반도체, 금리, 환율)를 입력하고 **[실시간 뉴스 분석 시작]** 버튼을 눌러보세요.")