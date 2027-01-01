import streamlit as st
import feedparser
import urllib.parse
import yfinance as yf
import plotly.graph_objects as go
import pandas as pd
from datetime import date, datetime
from deep_translator import GoogleTranslator

# 1. 페이지 기본 설정
st.set_page_config(page_title="MacroPulse AI | 통합 대시보드", page_icon="📊", layout="wide")

# 서버 공용 저장소 (분야·종목별 멀티 소통방)
@st.cache_resource
def get_shared_rooms():
    return {
        "전체·거시경제": {
            "category": "거시경제/금리",
            "creator": "관리자",
            "desc": "금리, 환율, 물가, 한은·연준 일정 이야기방",
            "messages": [
                {"user": "관리자", "time": "2027-01-02 01:00", "msg": "거시경제와 금리·환율 흐름에 대해 자유롭게 의견을 나눠보세요."}
            ]
        },
        "삼성전자 (005930)": {
            "category": "국내주식",
            "creator": "관리자",
            "desc": "삼성전자 실적, 반도체 업황, 수급 소통방",
            "messages": [
                {"user": "관리자", "time": "2027-01-02 01:00", "msg": "삼성전자 및 국내 반도체 관련 소식을 공유하는 방입니다."}
            ]
        },
        "엔비디아 (NVDA)": {
            "category": "해외주식",
            "creator": "관리자",
            "desc": "엔비디아 및 글로벌 AI 인프라 종목 소통방",
            "messages": [
                {"user": "관리자", "time": "2027-01-02 01:00", "msg": "미국 빅테크와 AI 반도체 이슈를 함께 이야기해 보세요."}
            ]
        },
        "비트코인 (BTC)": {
            "category": "가상자산",
            "creator": "관리자",
            "desc": "비트코인 및 가상자산 시황 소통방",
            "messages": [
                {"user": "관리자", "time": "2027-01-02 01:00", "msg": "가상자산 시장 흐름과 거시 지표 연관성을 논의하는 방입니다."}
            ]
        },
    }

# 2. 로그인 화면 (APP_USER / APP_PASSWORD 기반)
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False
if "selected_ticker_input" not in st.session_state:
    st.session_state["selected_ticker_input"] = "AAPL"
if "invest_memo" not in st.session_state:
    st.session_state["invest_memo"] = ""
if "acct_ledger" not in st.session_state:
    st.session_state["acct_ledger"] = []

def show_login():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        with st.container(border=True):
            st.title("📊 MacroPulse AI")
            st.caption("글로벌 주요 경제 수치 · 한/미/일 브리핑 · AI 업종 리포팅 · 소통방")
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

# 3. 사이드바: 환율 계산기 + 메모장 + AI 업종·추세 리포팅
with st.sidebar:
    st.header("🧮 간단 환율 계산기")
    krw_input = st.number_input("금액 입력 (원, KRW)", min_value=0, value=1000000, step=100000)
    st.caption(f"입력 금액(콤마): **{krw_input:,.0f}원**")

    @st.cache_data(ttl=180)
    def get_fx_rate(pair):
        try:
            df_fx = yf.Ticker(pair).history(period="5d")
            if df_fx is not None and not df_fx.empty:
                return float(df_fx["Close"].iloc[-1])
        except Exception:
            pass
        return None

    usd_krw = get_fx_rate("KRW=X")
    jpy_krw = get_fx_rate("JPYKRW=X")
    if usd_krw:
        st.write(f"🇺🇸 달러: **${krw_input / usd_krw:,.2f}** *(1$ = {usd_krw:,.1f}원)*")
    if jpy_krw:
        st.write(f"🇯🇵 엔화: **¥{krw_input / jpy_krw:,.0f}** *(100¥ = {jpy_krw*100:,.1f}원)*")

    st.divider()
    st.header("📝 나만의 시장 메모")
    memo_text = st.text_area(
        "체크할 일정이나 아이디어를 기록하세요",
        value=st.session_state["invest_memo"],
        height=130,
        placeholder="예: 금통위 이후 환율 흐름 체크"
    )
    st.session_state["invest_memo"] = memo_text
    st.download_button(
        label="💾 메모 .txt 저장",
        data=memo_text.encode("utf-8"),
        file_name=f"macropulse_memo_{date.today().isoformat()}.txt",
        mime="text/plain",
        use_container_width=True
    )

    st.divider()
    st.header("🤖 AI 업종·추세 리포팅")
    curr_sym = st.session_state.get("selected_ticker_input", "AAPL")
    try:
        info = yf.Ticker(curr_sym).info
        sector = info.get("sector") or "글로벌/지수/자산"
        industry = info.get("industry") or "일반 시장"
        df_rep = yf.Ticker(curr_sym).history(period="3mo")
        if df_rep is not None and len(df_rep) >= 20:
            c_now = df_rep["Close"].iloc[-1]
            ma5 = df_rep["Close"].rolling(5).mean().iloc[-1]
            ma20 = df_rep["Close"].rolling(20).mean().iloc[-1]
            ret_1m = (c_now / df_rep["Close"].iloc[-20] - 1) * 100
            if c_now >= ma5 >= ma20:
                outlook = "📈 **상승 우위 (강세 흐름)**"
                comment = f"단기(5일)·중기(20일) 이평선 위에서 움직이고 있어 **{sector}** 업종 내 모멘텀이 양호합니다."
            elif c_now >= ma20:
                outlook = "🌤️ **완만한 상승·보합**"
                comment = f"20일선 지지력을 유지 중이며 **{sector}** 관련 수급 유입 여부를 점검할 구간입니다."
            else:
                outlook = "⚠️ **단기 조정·관망 우위**"
                comment = f"중기 이평선 아래에 위치해 **{sector}** 업종의 반등 신호를 확인하며 접근할 구간입니다."
            st.markdown(f"**대상:** `{curr_sym}` ({sector})")
            st.caption(f"세부 업종: {industry}")
            st.info(f"{outlook}\n\n{comment}\n\n*최근 약 1개월 등락률: **{ret_1m:+.2f}%***")
            st.caption("※ 데이터 기반 참고용 AI 리포팅이며 투자 권유가 아닙니다.")
        else:
            st.caption("차트 데이터를 충분히 불러온 뒤 표시됩니다.")
    except Exception:
        st.caption(f"`{curr_sym}` 업종 정보를 불러오는 중입니다.")

    st.divider()
    if st.button("로그아웃", use_container_width=True):
        st.session_state["logged_in"] = False
        st.rerun()

# 4. 상단 헤더 & 실시간 새로고침
head_left, head_right = st.columns([4, 1], vertical_alignment="center")
with head_left:
    st.title("📊 MacroPulse AI")
    st.caption(f"⏱️ 최종 갱신: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  |  참고용 정보 · 투자 권유 아님")
with head_right:
    if st.button("🔄 실시간 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# 5. 시장 데이터 수집 함수 (분/시간봉 interval 지원)
@st.cache_data(ttl=60)
def get_market_data(ticker, period="3mo", interval="1d"):
    try:
        df = yf.Ticker(ticker).history(period=period, interval=interval)
        if df is not None and not df.empty:
            curr = df["Close"].iloc[-1]
            prev = df["Close"].iloc[-2] if len(df) >= 2 else curr
            diff = curr - prev
            pct = (diff / prev * 100) if prev != 0 else 0
            return curr, diff, pct, df
    except Exception:
        pass
    return None, 0, 0, None

# 6. 시장 심리 · 위험도 신호등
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
# [구역 1] 상단: 주요 수치 10개 & 해설 + D-Day 캘린더 + 자산 비교
# ==========================================
st.subheader("📌 주요 경제 · 시장 핵심 수치 및 해설")

key_indicators = [
    ("코스피 (KOSPI)", "^KS11", "pt", "국내 유가증권시장 대표 지수. 한국 대형 상장기업 전반의 체력을 보여줍니다."),
    ("코스닥 (KOSDAQ)", "^KQ11", "pt", "국내 중소·벤처·기술주 중심 지수. 성장주 투자 심리에 민감합니다."),
    ("나스닥 (NASDAQ)", "^IXIC", "pt", "미국 빅테크·기술주 중심 지수. 글로벌 AI·반도체 흐름의 선행 지표입니다."),
    ("S&P 500", "^GSPC", "pt", "미국 대표 500대 기업 지수. 전 세계 자산 시장의 기준점 역할을 합니다."),
    ("원/달러 환율", "KRW=X", "원", "1달러당 원화 가치. 상승 시 수출에 우호적이나 외국인 이탈·물가 부담이 커집니다."),
    ("미국 10년물 국채금리", "^TNX", "%", "글로벌 시장금리 기준. 오르면 기술주 할인율 부담이 커지고 달러 강세로 이어지기 쉽습니다."),
    ("WTI 국제유가", "CL=F", "$", "글로벌 원유 가격 기준. 급등하면 에너지 비용과 소비자물가(인플레이션)를 자극합니다."),
    ("국제 금 선물 (Gold)", "GC=F", "$", "대표 안전자산. 실질금리 하락, 지정학적 불안, 달러 약세 국면에서 강세를 보입니다."),
    ("달러 인덱스 (DXY)", "DX-Y.NYB", "pt", "주요 6개국 통화 대비 달러 가치. 높을수록 신흥국 증시·원자재에 부담이 됩니다."),
    ("변동성 지수 (VIX)", "^VIX", "pt", "일명 '공포지수'. 20 이하 안정, 30 이상이면 시장 불안과 급등락 가능성을 시사합니다."),
]

for row_start in range(0, len(key_indicators), 5):
    cols = st.columns(5)
    for col, (name, ticker, unit, desc) in zip(cols, key_indicators[row_start:row_start+5]):
        curr, _, pct, _ = get_market_data(ticker, period="5d")
        with col:
            with st.container(border=True):
                if curr is not None:
                    val_str = f"{curr:,.2f}{unit}" if unit in ["%", "$", "원"] else f"{curr:,.2f}"
                    st.metric(label=name, value=val_str, delta=f"{pct:+.2f}%")
                else:
                    st.metric(label=name, value="-", delta="수신 지연")
                st.caption(desc)

cal_col, perf_col = st.columns([1.1, 1], gap="large")
with cal_col:
    with st.container(border=True):
        st.subheader("📅 주요 경제지표 발표 캘린더 (D-Day)")
        today = date.today()
        econ_events = [
            ("한국 소비자물가 발표", "2027-01-05", "통계청"),
            ("미국 비농업 고용보고서", "2027-01-08", "미국 노동부"),
            ("미국 소비자물가지수 (CPI)", "2027-01-13", "미국 노동부"),
            ("한국은행 금융통화위원회", "2027-01-14", "한국은행"),
            ("미국 연준 FOMC 회의", "2027-01-27", "미국 연준"),
        ]
        for title, dt_str, agency in sorted(econ_events, key=lambda x: x[1]):
            event_date = date.fromisoformat(dt_str)
            diff_days = (event_date - today).days
            if diff_days < 0:
                dday = f"종료 ({abs(diff_days)}일 전)"
            elif diff_days == 0:
                dday = "🔥 D-DAY"
            else:
                dday = f"D-{diff_days}"
            st.markdown(f"**{dt_str}** | `{dday}` | **{title}** *({agency})*")

with perf_col:
    with st.container(border=True):
        st.subheader("🔥 자산군 최근 1개월 수익률 비교")
        asset_list = [
            ("코스피", "^KS11"), ("나스닥", "^IXIC"), ("S&P 500", "^GSPC"),
            ("금 선물", "GC=F"), ("WTI 유가", "CL=F"), ("달러 인덱스", "DX-Y.NYB"), ("비트코인", "BTC-USD"),
        ]
        names, returns, colors = [], [], []
        for a_name, a_sym in asset_list:
            _, _, _, a_df = get_market_data(a_sym, period="1mo")
            if a_df is not None and len(a_df) >= 2:
                r = (a_df["Close"].iloc[-1] / a_df["Close"].iloc[0] - 1) * 100
                names.append(a_name)
                returns.append(round(float(r), 2))
                colors.append("#FF4B4B" if r >= 0 else "#3B82F6")
        if names:
            fig_bar = go.Figure(go.Bar(
                x=returns, y=names, orientation="h",
                marker_color=colors, text=[f"{v:+.2f}%" for v in returns], textposition="auto"
            ))
            fig_bar.update_layout(
                template="plotly_dark", height=220, margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor="#11161F", plot_bgcolor="#11161F", xaxis_title="1개월 수익률 (%)"
            )
            st.plotly_chart(fig_bar, use_container_width=True, config={"displaylogo": False})

st.divider()

# ==========================================
# [구역 2] 중간: 공공기관/한·미·일 뉴스 + 회계 입력기 + 종목·분야별 소통 라운지
# ==========================================
tab_news, tab_acct, tab_chat = st.tabs([
    "🏛️ 공공기관 · 한/미/일 뉴스",
    "🧾 회계 분류 · 콤마 숫자 입력기",
    "💬 종목·분야별 소통 라운지"
])

# 탭 1: 한국 공공기관 + 한국 신문사 + 미국/일본 뉴스 (자동 번역 지원)
with tab_news:
    news_filter = st.text_input("🔎 한국 브리핑 키워드 필터 (예: 금리, 물가, 환율, 반도체)", value="").strip()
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
                "title": title, "source": source, "link": entry.link,
                "published": entry.get("published", "")[:16], "image": default_img
            })
            if len(items) >= count:
                break
        return items

    @st.cache_data(ttl=300)
    def fetch_global_news(query, hl, gl, ceid, count=6):
        encoded = urllib.parse.quote(query)
        url = f"https://news.google.com/rss/search?q={encoded}&hl={hl}&gl={gl}&ceid={ceid}"
        feed = feedparser.parse(url)
        items = []
        seen = set()
        for entry in feed.entries:
            parts = entry.title.rsplit(" - ", 1)
            title = parts[0].strip()
            source = parts[1].strip() if len(parts) > 1 else "Global Source"
            if title in seen:
                continue
            seen.add(title)
            items.append({
                "title": title, "source": source,
                "link": entry.link, "published": entry.get("published", "")[:16]
            })
            if len(items) >= count:
                break
        return items

    @st.cache_data(ttl=3600)
    def translate_to_ko(text, src_lang):
        try:
            return GoogleTranslator(source=src_lang, target="ko").translate(text)
        except Exception:
            return text

    t_bok, t_kostat, t_fss, t_press, t_us, t_jp = st.tabs([
        "🏦 한국은행", "📊 통계청", "🛡️ 금융감독원", "📰 한국 신문사", "🇺🇸 미국 뉴스", "🇯🇵 일본 뉴스"
    ])

    for tab, query, img_url in [
        (t_bok, "한국은행 기준금리 통화신용정책 경제전망 보도자료", IMG_MAP["한국은행"]),
        (t_kostat, "통계청 OR 국가데이터처 소비자물가 고용동향 산업활동동향", IMG_MAP["통계청"]),
        (t_fss, "금융감독원 보도자료 공시 가계부채 증시안정", IMG_MAP["금융감독원"]),
        (t_press, "한국경제 OR 매일경제 OR 서울경제 OR 연합뉴스 경제 증시 금리 환율", IMG_MAP["신문사"]),
    ]:
        with tab:
            news_list = fetch_safe_news(query, img_url, count=6)
            if news_filter:
                news_list = [n for n in news_list if news_filter.lower() in n["title"].lower()]
            for item in news_list:
                with st.container(border=True):
                    img_col, txt_col = st.columns([1, 4], vertical_alignment="center")
                    with img_col:
                        st.image(item["image"], use_container_width=True)
                    with txt_col:
                        st.markdown(f"**[{item['title']}]({item['link']})**")
                        st.caption(f"출처: {item['source']}  ·  {item['published']}  ·  클릭 시 원문 이동")

    with t_us:
        auto_tr_us = st.checkbox("🌐 영어 제목 한국어로 자동 번역하기", value=True, key="tr_us")
        us_news = fetch_global_news("US stock market economy Fed inflation", "en-US", "US", "US:en", count=6)
        for item in us_news:
            display_title = translate_to_ko(item["title"], "en") if auto_tr_us else item["title"]
            with st.container(border=True):
                st.markdown(f"**[{display_title}]({item['link']})**")
                if auto_tr_us:
                    st.caption(f"원문: {item['title']}")
                st.caption(f"출처: {item['source']}  ·  {item['published']}  ·  클릭 시 원문 이동")

    with t_jp:
        auto_tr_jp = st.checkbox("🌐 일본어 제목 한국어로 자동 번역하기", value=True, key="tr_jp")
        jp_news = fetch_global_news("日本 経済 株式 日銀 為替", "ja", "JP", "JP:ja", count=6)
        for item in jp_news:
            display_title = translate_to_ko(item["title"], "ja") if auto_tr_jp else item["title"]
            with st.container(border=True):
                st.markdown(f"**[{display_title}]({item['link']})**")
                if auto_tr_jp:
                    st.caption(f"원문: {item['title']}")
                st.caption(f"출처: {item['source']}  ·  {item['published']}  ·  클릭 시 원문 이동")

# 탭 2: 회계 분류 및 천 단위 콤마 숫자 입력기
with tab_acct:
    st.subheader("🧾 회계 분류별 금액 입력 · 자동 콤마(`,`) 정리")
    st.caption("숫자를 입력하면 천 단위 콤마(`,`)가 정확하게 적용되어 분류별 합계와 장부로 관리됩니다.")

    c1, c2, c3, c4 = st.columns([1, 1.3, 1.2, 1])
    with c1:
        acct_type = st.selectbox("회계 분류", ["자산", "부채", "자본", "수익", "비용"])
    with c2:
        acct_item = st.text_input("항목명", placeholder="예: 현금, 대출금, 배당수익, 식비")
    with c3:
        raw_amount = st.text_input("금액 입력 (숫자 또는 콤마 포함)", value="1000000")
        digits_only = "".join(ch for ch in raw_amount if ch.isdigit())
        parsed_num = int(digits_only) if digits_only else 0
        st.caption(f"자동 포맷: **{parsed_num:,}원**")
    with c4:
        st.write("")
        if st.button("➕ 장부에 추가", type="primary", use_container_width=True):
            if acct_item and parsed_num > 0:
                st.session_state["acct_ledger"].append({
                    "일자": date.today().isoformat(),
                    "분류": acct_type,
                    "항목": acct_item,
                    "금액(숫자)": parsed_num,
                    "금액(표기)": f"{parsed_num:,}원"
                })
                st.rerun()
            else:
                st.warning("항목명과 0보다 큰 금액을 입력해 주세요.")

    if st.session_state["acct_ledger"]:
        df_acct = pd.DataFrame(st.session_state["acct_ledger"])
        st.dataframe(df_acct[["일자", "분류", "항목", "금액(표기)"]], use_container_width=True, hide_index=True)

        summary = df_acct.groupby("분류")["금액(숫자)"].sum()
        s_cols = st.columns(5)
        for col, cat in zip(s_cols, ["자산", "부채", "자본", "수익", "비용"]):
            with col:
                st.metric(cat, f"{int(summary.get(cat, 0)):,}원")

        col_dl, col_clr = st.columns([1, 1])
        with col_dl:
            st.download_button(
                "📥 회계 장부 CSV 다운로드",
                data=df_acct.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"accounting_ledger_{date.today().isoformat()}.csv",
                mime="text/csv",
                use_container_width=True
            )
        with col_clr:
            if st.button("🗑️ 장부 비우기", use_container_width=True):
                st.session_state["acct_ledger"] = []
                st.rerun()
    else:
        st.info("아직 입력된 회계 항목이 없습니다. 위에서 분류·항목·금액을 추가해 보세요.")

# 탭 3: 종목·분야별 멀티 소통방 (직접 방 개설 및 선택 입장)
with tab_chat:
    st.subheader("💬 종목 · 분야별 소통 라운지")
    st.caption("원하는 분야·종목 방을 직접 만들거나, 이미 열린 방에 들어가 소통하세요.")

    shared_rooms = get_shared_rooms()
    room_categories = ["전체", "국내주식", "해외주식", "거시경제/금리", "가상자산", "부동산/채권", "자유주제"]

    with st.expander("➕ 새 종목·분야 방 만들기"):
        with st.form("create_room_form", clear_on_submit=True):
            rc1, rc2, rc3 = st.columns([1.2, 1, 1.5])
            with rc1:
                new_room_name = st.text_input("방 이름 (종목명/티커 등)", placeholder="예: SK하이닉스 (000660), 테슬라")
            with rc2:
                new_room_cat = st.selectbox("분야 선택", room_categories[1:])
            with rc3:
                new_room_desc = st.text_input("방 한 줄 소개", placeholder="예: 실적 발표와 업황 정보 공유")
            new_room_creator = st.text_input("개설자 닉네임", value="익명", max_chars=15)
            create_btn = st.form_submit_button("방 개설하기", type="primary", use_container_width=True)
            if create_btn:
                r_name = new_room_name.strip()
                if not r_name:
                    st.warning("방 이름을 입력해 주세요.")
                elif r_name in shared_rooms:
                    st.warning("이미 같은 이름의 방이 존재합니다. 아래 목록에서 입장해 주세요.")
                else:
                    shared_rooms[r_name] = {
                        "category": new_room_cat,
                        "creator": new_room_creator.strip() or "익명",
                        "desc": new_room_desc.strip() or f"{new_room_cat} 관련 자유 소통방",
                        "messages": [
                            {"user": "시스템", "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                             "msg": f"'{new_room_creator.strip() or '익명'}'님이 [{new_room_cat}] 방을 개설했습니다."}
                        ]
                    }
                    st.success(f"'{r_name}' 방이 개설되었습니다!")
                    st.rerun()

    f_col, r_col = st.columns([1, 2])
    with f_col:
        selected_cat_filter = st.selectbox("📂 분야별 보기", room_categories, index=0)
    filtered_room_names = [
        name for name, info in shared_rooms.items()
        if selected_cat_filter == "전체" or info["category"] == selected_cat_filter
    ]

    if not filtered_room_names:
        st.info("해당 분야에 아직 개설된 방이 없습니다. 위에서 새 방을 만들어 보세요!")
    else:
        with r_col:
            active_room_name = st.selectbox(
                "🚪 입장할 방 선택",
                filtered_room_names,
                format_func=lambda n: f"[{shared_rooms[n]['category']}] {n} ({len(shared_rooms[n]['messages'])}개)"
            )

        active_room = shared_rooms[active_room_name]
        st.info(f"**[{active_room['category']}] {active_room_name}** — {active_room['desc']} *(개설: {active_room['creator']})*")

        chat_box = st.container(height=300, border=True)
        with chat_box:
            for msg in active_room["messages"]:
                st.markdown(f"**{msg['user']}** *({msg['time']})*  \n{msg['msg']}")
                st.divider()

        with st.form(f"msg_form_{active_room_name}", clear_on_submit=True):
            mc1, mc2 = st.columns([1, 3])
            with mc1:
                nickname = st.text_input("닉네임", value="익명", max_chars=15, key=f"nick_{active_room_name}")
            with mc2:
                new_msg = st.text_input("메시지 입력", placeholder=f"'{active_room_name}' 방에 의견을 남겨보세요.", key=f"txt_{active_room_name}")
            if st.form_submit_button("전송", type="primary", use_container_width=True) and new_msg.strip():
                active_room["messages"].append({
                    "user": nickname.strip() or "익명",
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "msg": new_msg.strip()
                })
                st.rerun()

st.divider()

# ==========================================
# [구역 3] 맨 밑: 전 세계 모든 나라 차트 (분·시간·일 단위 지원)
# ==========================================
st.subheader("🌍 전 세계 모든 나라 주식 차트 · 분/시간 단위 조회")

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
    "[한국] 삼성전자 - 005930.KS": "005930.KS",
    "[한국] SK하이닉스 - 000660.KS": "000660.KS",
    "[한국] 코스피 지수 - ^KS11": "^KS11",
    "[일본] 도요타 (Toyota) - 7203.T": "7203.T",
    "[대만] TSMC - 2330.TW": "2330.TW",
    "[원자재] 금 선물 (Gold) - GC=F": "GC=F",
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
    compare_query = st.text_input("⚖️ 비교 종목 추가 (선택)", value="").strip()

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

def calculate_rsi(series, window=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window=window).mean()
    loss = (-delta.clip(upper=0)).rolling(window=window).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1]) if not rsi.empty and rsi.iloc[-1] == rsi.iloc[-1] else None

target_ticker, target_name = resolve_ticker(user_query)

interval_map = {
    "1분봉 (최근 5일)": ("1m", "5d"),
    "5분봉 (최근 5일)": ("5m", "5d"),
    "15분봉 (최근 1개월)": ("15m", "1mo"),
    "30분봉 (최근 1개월)": ("30m", "1mo"),
    "1시간봉 (최근 3개월)": ("1h", "3mo"),
    "일봉 (최근 3개월)": ("1d", "3mo"),
    "일봉 (최근 1년)": ("1d", "1y"),
    "주봉 (최근 2년)": ("1wk", "2y"),
    "월봉 (최근 5년)": ("1mo", "5y"),
}

ctrl1, ctrl2, ctrl3 = st.columns([1.2, 1.2, 0.8])
with ctrl1:
    chart_type = st.selectbox("차트 종류", ["캔들스틱", "라인", "영역(Area)"])
with ctrl2:
    selected_interval_label = st.selectbox("⏱️ 시간 단위 (분·시간·일)", list(interval_map.keys()), index=5)
    interval_code, period_code = interval_map[selected_interval_label]
with ctrl3:
    show_ma = st.checkbox("이동평균선 (MA5/20)", value=True)

curr, diff, pct, df = get_market_data(target_ticker, period=period_code, interval=interval_code)
if df is not None and not df.empty:
    m_col, dl_col = st.columns([3, 1], vertical_alignment="center")
    with m_col:
        st.metric(f"{target_name} ({target_ticker}) — {selected_interval_label}", f"{curr:,.2f}", f"{diff:+,.2f} ({pct:+.2f}%)")
    with dl_col:
        st.download_button(
            label="📥 주가 데이터 CSV 저장",
            data=df.to_csv().encode("utf-8-sig"),
            file_name=f"{target_ticker}_{interval_code}.csv",
            mime="text/csv",
            use_container_width=True
        )

    if compare_query:
        cmp_ticker, cmp_name = resolve_ticker(compare_query)
        _, _, _, cmp_df = get_market_data(cmp_ticker, period=period_code, interval=interval_code)
        if cmp_df is not None and not cmp_df.empty:
            base_ret = (df["Close"] / df["Close"].iloc[0] - 1) * 100
            cmp_ret = (cmp_df["Close"] / cmp_df["Close"].iloc[0] - 1) * 100
            fig_cmp = go.Figure()
            fig_cmp.add_trace(go.Scatter(x=df.index, y=base_ret, mode="lines", name=target_ticker, line=dict(color="#38BDF8", width=2.2)))
            fig_cmp.add_trace(go.Scatter(x=cmp_df.index, y=cmp_ret, mode="lines", name=cmp_ticker, line=dict(color="#F59E0B", width=2.2)))
            fig_cmp.update_layout(
                title=f"수익률(%) 비교: {target_ticker} vs {cmp_ticker} ({selected_interval_label})",
                yaxis_title="등락률 (%)", template="plotly_dark", height=440,
                margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="#11161F", plot_bgcolor="#11161F",
            )
            st.plotly_chart(fig_cmp, use_container_width=True, config={"displaylogo": False})
    else:
        fig = go.Figure()
        if chart_type == "캔들스틱":
            fig.add_trace(go.Candlestick(
                x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
                name=target_ticker, increasing_line_color="#FF4B4B", decreasing_line_color="#3B82F6"
            ))
        elif chart_type == "라인":
            fig.add_trace(go.Scatter(
                x=df.index, y=df["Close"], mode="lines", name=target_ticker, line=dict(color="#38BDF8", width=2)
            ))
        else:
            fig.add_trace(go.Scatter(
                x=df.index, y=df["Close"], mode="lines", name=target_ticker,
                line=dict(color="#38BDF8", width=2), fill="tozeroy", fillcolor="rgba(56,189,248,0.15)"
            ))

        if show_ma and len(df) >= 5:
            df["MA5"] = df["Close"].rolling(window=5).mean()
            fig.add_trace(go.Scatter(x=df.index, y=df["MA5"], mode="lines", name="MA5", line=dict(color="#FBBF24", width=1.2)))
        if show_ma and len(df) >= 20:
            df["MA20"] = df["Close"].rolling(window=20).mean()
            fig.add_trace(go.Scatter(x=df.index, y=df["MA20"], mode="lines", name="MA20", line=dict(color="#A78BFA", width=1.2)))

        fig.update_layout(
            template="plotly_dark", height=480, margin=dict(l=10, r=10, t=20, b=10),
            xaxis_rangeslider_visible=False, paper_bgcolor="#11161F", plot_bgcolor="#11161F",
            dragmode="drawline", newshape=dict(line_color="#FACC15", line_width=2),
        )
        plotly_config = {
            "modeBarButtonsToAdd": ["drawline", "drawopenpath", "drawclosedpath", "drawcircle", "drawrect", "eraseshape"],
            "displaylogo": False
        }
        st.plotly_chart(fig, use_container_width=True, config=plotly_config)
        st.caption("💡 팁: 차트 위에서 **마우스를 드래그하면 추세선**이 그려지며, 오른쪽 위 툴바에서 도형·지우개를 쓸 수 있습니다.")

    period_high = float(df["High"].max())
    period_low = float(df["Low"].min())
    period_avg = float(df["Close"].mean())
    period_ret = float((df["Close"].iloc[-1] / df["Close"].iloc[0] - 1) * 100)
    rsi_val = calculate_rsi(df["Close"]) if len(df) >= 15 else None

    s1, s2, s3, s4, s5 = st.columns(5)
    with s1: st.metric("기간 최고가", f"{period_high:,.2f}")
    with s2: st.metric("기간 최저가", f"{period_low:,.2f}")
    with s3: st.metric("기간 평균가", f"{period_avg:,.2f}")
    with s4: st.metric("기간 누적 수익률", f"{period_ret:+.2f}%")
    with s5:
        if rsi_val is not None:
            rsi_state = "과매수" if rsi_val >= 70 else ("과매도" if rsi_val <= 30 else "중립")
            st.metric("RSI (14)", f"{rsi_val:.1f}", rsi_state)
        else:
            st.metric("RSI (14)", "-", "데이터 부족")
else:
    st.warning(f"'{user_query}' 데이터를 찾을 수 없습니다. 티커 또는 시간 단위를 확인해 주세요.")

st.divider()
st.caption("※ 본 서비스는 투자 권유·자문을 목적으로 하지 않으며, 공공기관 발표 및 공개 시장 데이터를 바탕으로 한 참고용 정보 도구입니다.")
