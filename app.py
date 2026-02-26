"""
수요예측 vs 실수주 대시보드
─────────────────────────────
▶ 실행:  streamlit run app.py
▶ 데이터: data/ 폴더에 CSV 파일 추가만 하면 자동 반영
▶ CSV 컬럼: 연월, 브랜드, 시리즈, 단품코드, 단품명칭, 실수주량, 차이량(실-예측)
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path

# ── 페이지 설정 ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="수요예측 대시보드",
    page_icon="📊",
    layout="wide",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background: linear-gradient(180deg,#070a14 0%,#0b1020 40%,#070a14 100%); }
    [data-testid="metric-container"] {
        background: rgba(18,26,51,.92);
        border: 1px solid rgba(38,49,86,.9);
        border-radius: 16px;
        padding: 16px 20px;
        box-shadow: 0 10px 30px rgba(0,0,0,.25);
    }
    [data-testid="metric-container"] label { color:#9aa3b2 !important; font-size:13px; }
    [data-testid="stSidebar"] { background:#0d1428; }
    section[data-testid="stSidebar"] * { color:#c8d0e0; }
    div[data-testid="stDataFrame"] { border-radius:12px; overflow:hidden; }
</style>
""", unsafe_allow_html=True)

# ── 데이터 로드 ───────────────────────────────────────────────────────────────
@st.cache_data
def load_all_data():
    data_dir = Path("data")
    if not data_dir.exists():
        return pd.DataFrame()

    frames = []
    for csv_file in sorted(data_dir.glob("*.csv")):
        try:
            df = pd.read_csv(csv_file, encoding="utf-8-sig")
            frames.append(df)
        except Exception as e:
            st.warning(f"⚠️ {csv_file.name} 로드 실패: {e}")

    if not frames:
        return pd.DataFrame()

    df = pd.concat(frames, ignore_index=True)

    # 컬럼 정리
    df["실수주량"]       = pd.to_numeric(df["실수주량"], errors="coerce").fillna(0)
    df["차이량(실-예측)"] = pd.to_numeric(df["차이량(실-예측)"], errors="coerce").fillna(0)
    df["예측수요"]        = df["실수주량"] - df["차이량(실-예측)"]
    df["연월"]            = df["연월"].astype(str)
    df["브랜드"]          = df["브랜드"].fillna("미분류")
    df["시리즈"]          = df["시리즈"].fillna("미분류")
    df["단품명칭"]        = df["단품명칭"].fillna("")
    df["단품코드"]        = df["단품코드"].fillna("")

    return df

df_all = load_all_data()

# 데이터 없을 때
if df_all.empty:
    st.error("📂 `data/` 폴더에 CSV 파일이 없습니다. 파일을 추가해주세요.")
    st.code("""
# data/ 폴더 구조 예시
data/
  2025_01.csv
  2025_02.csv   ← 매달 이것만 추가!
  2025_03.csv
    """)
    st.stop()

# ── 사이드바 ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ 필터 / 옵션")
    st.divider()

    # 월 선택
    all_months = sorted(df_all["연월"].unique(), reverse=True)
    month_options = ["전체 (누적)"] + all_months
    selected_month = st.selectbox("📅 조회 월", month_options)

    # 비교 모드
    if len(all_months) >= 2:
        compare_mode = st.toggle("📈 전월 비교 보기", value=False)
    else:
        compare_mode = False

    st.divider()

    # 브랜드
    brand_opts = ["전체"] + sorted(df_all["브랜드"].unique().tolist())
    brand = st.selectbox("🏷 브랜드", brand_opts)

    # 보기 기준
    group_map = {
        "시리즈별":             "시리즈",
        "품목명(단품명칭)별":   "단품명칭",
        "품목코드(단품코드)별": "단품코드",
    }
    group_label = st.selectbox("📐 보기 기준", list(group_map.keys()))
    group_key   = group_map[group_label]

    # 정렬
    sort_map = {
        "차이량(|실-예측|) 큰 순": "abs_diff",
        "차이량(실-예측) 큰 순":   "차이량",
        "실수주량 큰 순":           "실수주량",
        "예측수요 큰 순":           "예측수요",
        "달성률 큰 순":             "달성률",
    }
    sort_label = st.selectbox("↕ 정렬 지표", list(sort_map.keys()))
    sort_key   = sort_map[sort_label]

    top_n  = st.slider("📊 차트 Top N", 5, 50, 20)
    search = st.text_input("🔍 테이블 검색", placeholder="시리즈명 / 단품코드 / 브랜드")

    st.divider()
    st.caption("※ 예측수요 = 실수주 − (실-예측) 역산")
    st.caption(f"📁 로드된 데이터: {len(all_months)}개월 / {len(df_all):,}건")

# ── 데이터 필터 ───────────────────────────────────────────────────────────────
if selected_month == "전체 (누적)":
    df = df_all.copy()
else:
    df = df_all[df_all["연월"] == selected_month].copy()

if brand != "전체":
    df = df[df["브랜드"] == brand]

# 전월 데이터 (비교용)
if compare_mode and selected_month != "전체 (누적)":
    idx      = all_months.index(selected_month)
    prev_month = all_months[idx + 1] if idx + 1 < len(all_months) else None
    df_prev  = df_all[df_all["연월"] == prev_month].copy() if prev_month else pd.DataFrame()
    if brand != "전체" and not df_prev.empty:
        df_prev = df_prev[df_prev["브랜드"] == brand]
else:
    prev_month = None
    df_prev    = pd.DataFrame()

# ── 집계 함수 ─────────────────────────────────────────────────────────────────
def aggregate(data, key):
    if data.empty or key not in data.columns:
        return pd.DataFrame()
    data = data[data[key].notna() & (data[key].astype(str).str.strip() != "")]
    agg = (
        data.groupby(key, as_index=False)
        .agg(
            브랜드   = ("브랜드",           lambda x: x.iloc[0]),
            시리즈   = ("시리즈",           lambda x: x.iloc[0]),
            예측수요 = ("예측수요",         "sum"),
            실수주량 = ("실수주량",         "sum"),
            차이량   = ("차이량(실-예측)",  "sum"),
        )
    )
    agg.rename(columns={key: "구분"}, inplace=True)
    agg["abs_diff"] = agg["차이량"].abs()
    agg["달성률"]   = agg.apply(
        lambda r: r["실수주량"] / r["예측수요"] if r["예측수요"] != 0 else float("nan"), axis=1
    )
    return agg

agg      = aggregate(df, group_key)
agg_prev = aggregate(df_prev, group_key) if not df_prev.empty else pd.DataFrame()

# ── 헤더 ─────────────────────────────────────────────────────────────────────
month_label = selected_month if selected_month != "전체 (누적)" else "전체 누적"
st.markdown(f"# 📊 수요예측 vs 실수주 대시보드 — {month_label}")
st.caption("사이드바에서 월·브랜드·보기 기준을 변경하세요.")
st.divider()

if agg.empty:
    st.warning("해당 조건에 맞는 데이터가 없습니다.")
    st.stop()

# ── KPI 카드 ──────────────────────────────────────────────────────────────────
total_forecast = agg["예측수요"].sum()
total_actual   = agg["실수주량"].sum()
total_diff     = agg["차이량"].sum()
total_ach      = (total_actual / total_forecast * 100) if total_forecast != 0 else float("nan")
neg_cnt        = (agg["차이량"] < 0).sum()
pos_cnt        = (agg["차이량"] > 0).sum()

# 전월 델타
def delta_str(curr, prev):
    if pd.isna(prev) or prev == 0:
        return None
    diff = curr - prev
    return f"{diff:+,.0f} (전월 대비)"

prev_forecast = agg_prev["예측수요"].sum() if not agg_prev.empty else None
prev_actual   = agg_prev["실수주량"].sum() if not agg_prev.empty else None
prev_ach      = (prev_actual / prev_forecast * 100) if (prev_forecast and prev_forecast != 0) else None

k1, k2, k3, k4 = st.columns(4)
k1.metric("📦 예측수요 합계", f"{total_forecast:,.0f}",
          delta=delta_str(total_forecast, prev_forecast) if compare_mode else None)
k2.metric("🛒 실수주량 합계", f"{total_actual:,.0f}",
          delta=delta_str(total_actual, prev_actual) if compare_mode else None)
k3.metric("📉 차이량 합계",   f"{total_diff:+,.0f}",
          delta=f"예측초과 {pos_cnt} / 예측미달 {neg_cnt}")
k4.metric("🎯 전체 달성률",
          f"{total_ach:.1f}%" if not pd.isna(total_ach) else "-",
          delta=f"{total_ach - prev_ach:+.1f}%p (전월)" if (compare_mode and prev_ach) else None)

st.divider()

# ── 월별 추이 차트 (누적 데이터 있을 때) ──────────────────────────────────────
if selected_month == "전체 (누적)" and len(all_months) >= 2:
    st.markdown("#### 📈 월별 실수주 추이")
    monthly = (
        df_all
        .groupby("연월", as_index=False)
        .agg(예측수요=("예측수요","sum"), 실수주량=("실수주량","sum"))
        .sort_values("연월")
    )
    monthly["달성률(%)"] = monthly["실수주량"] / monthly["예측수요"] * 100

    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(
        x=monthly["연월"], y=monthly["예측수요"],
        name="예측수요", mode="lines+markers",
        line=dict(color="#6366f1", width=2),
        marker=dict(size=8),
    ))
    fig_trend.add_trace(go.Scatter(
        x=monthly["연월"], y=monthly["실수주량"],
        name="실수주량", mode="lines+markers",
        line=dict(color="#34d399", width=2),
        marker=dict(size=8),
    ))
    fig_trend.update_layout(
        plot_bgcolor="#0b1020", paper_bgcolor="#0b1020",
        font_color="#eef2ff",
        legend=dict(orientation="h", y=1.1),
        margin=dict(l=0,r=0,t=20,b=0),
        height=280,
        xaxis=dict(gridcolor="rgba(38,49,86,.5)"),
        yaxis=dict(gridcolor="rgba(38,49,86,.5)"),
    )
    st.plotly_chart(fig_trend, use_container_width=True)
    st.divider()

# ── 막대 차트 + 달성률 ────────────────────────────────────────────────────────
agg_sorted = agg.sort_values(sort_key, ascending=False, na_position="last")
top_df     = agg_sorted.head(top_n).iloc[::-1]

col_bar, col_ach = st.columns(2)

with col_bar:
    st.markdown(f"#### 예측수요 / 실수주 / 차이량 (Top {top_n})")
    fig_bar = go.Figure()
    for name, col, color in [
        ("예측수요",       "예측수요", "#6366f1"),
        ("실수주량",       "실수주량", "#34d399"),
        ("차이량(실-예측)","차이량",   "#fb7185"),
    ]:
        fig_bar.add_trace(go.Bar(
            y=top_df["구분"].astype(str).str[:18],
            x=top_df[col],
            name=name, orientation="h",
            marker_color=color,
        ))
    fig_bar.update_layout(
        barmode="group",
        plot_bgcolor="#0b1020", paper_bgcolor="#0b1020",
        font_color="#eef2ff",
        legend=dict(orientation="h", y=1.04),
        margin=dict(l=0,r=0,t=40,b=0),
        height=max(380, top_n * 26),
        xaxis=dict(gridcolor="rgba(38,49,86,.5)"),
        yaxis=dict(gridcolor="rgba(38,49,86,.5)"),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with col_ach:
    st.markdown(f"#### 달성률 (Top {top_n})")
    colors = ["#34d399" if (v >= 1.0) else "#fb7185"
              for v in top_df["달성률"].fillna(0)]
    fig_ach = go.Figure(go.Bar(
        y=top_df["구분"].astype(str).str[:18],
        x=top_df["달성률"] * 100,
        orientation="h",
        marker_color=colors,
        text=[f"{v*100:.1f}%" if not pd.isna(v) else "-" for v in top_df["달성률"]],
        textposition="outside",
        textfont=dict(color="#eef2ff", size=11),
    ))
    fig_ach.add_vline(x=100, line_dash="dash", line_color="#9aa3b2", line_width=1)
    fig_ach.update_layout(
        plot_bgcolor="#0b1020", paper_bgcolor="#0b1020",
        font_color="#eef2ff",
        margin=dict(l=0,r=60,t=40,b=0),
        height=max(380, top_n * 26),
        xaxis=dict(ticksuffix="%", gridcolor="rgba(38,49,86,.5)"),
        yaxis=dict(gridcolor="rgba(38,49,86,.5)"),
    )
    st.plotly_chart(fig_ach, use_container_width=True)

st.divider()

# ── 테이블 ────────────────────────────────────────────────────────────────────
st.markdown("#### 📋 집계 테이블")

display = agg_sorted.copy()
if search:
    mask = (
        display["구분"].astype(str).str.contains(search, case=False, na=False) |
        display["브랜드"].astype(str).str.contains(search, case=False, na=False) |
        display["시리즈"].astype(str).str.contains(search, case=False, na=False)
    )
    display = display[mask]

table_df = display[["구분","브랜드","시리즈","예측수요","실수주량","차이량","달성률"]].copy()
table_df = table_df.rename(columns={"차이량": "차이량(실-예측)"})
table_df["예측수요"]      = table_df["예측수요"].apply(lambda x: f"{x:,.0f}")
table_df["실수주량"]      = table_df["실수주량"].apply(lambda x: f"{x:,.0f}")
table_df["차이량(실-예측)"] = table_df["차이량(실-예측)"].apply(lambda x: f"{x:+,.0f}")
table_df["달성률"]        = table_df["달성률"].apply(lambda x: f"{x*100:.1f}%" if not pd.isna(x) else "-")

st.dataframe(table_df, use_container_width=True, height=500, hide_index=True)
st.caption(f"총 {len(table_df):,}건 표시 | ※ 예측수요 = 실수주 − (실-예측) 역산")
