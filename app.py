import streamlit as st
import os
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# Optional: Gemini (kept, but app works without it)
try:
    import google.generativeai as genai
except Exception:
    genai = None

# ══════════════════════════════════════════════
#  페이지 설정
# ══════════════════════════════════════════════
st.set_page_config(
    page_title="수요예측 대시보드",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════
#  전역 CSS (원본 최대한 유지)
# ══════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap');
html, body, [class*="css"] {
    font-family: 'Noto Sans KR', sans-serif;
    font-size: 15px;
}
.stApp { background-color: #EAECF4; }
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0A1628 0%, #172035 100%);
    border-right: 1px solid #2A3A52;
}
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] div,
section[data-testid="stSidebar"] label { color: #DDE3EE !important; }

section[data-testid="stSidebar"] .stSelectbox > div > div,
section[data-testid="stSidebar"] .stMultiSelect > div > div {
    background: #1C2B3F !important;
    border: 2px solid #3D5A80 !important;
    border-radius: 8px !important;
    color: #EEF2FF !important;
}

section[data-testid="stSidebar"] .stMultiSelect span[data-baseweb="tag"] {
    background: #2563EB !important; color: white !important;
    font-size: 13px !important; font-weight: 700 !important;
    border-radius: 6px !important; padding: 3px 10px !important;
}
section[data-testid="stSidebar"] .stMultiSelect span[data-baseweb="tag"] span { color: white !important; }
section[data-testid="stSidebar"] hr { border-color: #2A3A52 !important; margin: 16px 0 !important; }
section[data-testid="stSidebar"] .stSelectbox label,
section[data-testid="stSidebar"] .stMultiSelect label {
    font-size: 12px !important; font-weight: 700 !important;
    color: #93B4D8 !important; margin-bottom: 4px !important;
}
section[data-testid="stSidebar"] .stTextInput > div > div > input {
    background: #1C2B3F !important;
    border: 2px solid #3D5A80 !important;
    border-radius: 8px !important;
    color: #EEF2FF !important;
    font-size: 13px !important;
}
section[data-testid="stSidebar"] .stTextInput > div > div > input::placeholder { color: #4A6080 !important; }
section[data-testid="stSidebar"] .stTextInput label {
    font-size: 13px !important; font-weight: 700 !important;
    color: #93B4D8 !important;
}

/* 메인 필터/카드 */
.kpi-wrap {
    background: white; border-radius: 16px; padding: 24px 22px 20px 22px;
    border-left: 5px solid; box-shadow: 0 4px 16px rgba(0,0,0,0.07); height: 100%;
}
.kpi-label { font-size: 13px; color: #64748B; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; margin-bottom: 10px; }
.kpi-value { font-size: 36px; font-weight: 900; line-height: 1; letter-spacing: -0.02em; }
.kpi-sub { font-size: 13px; color: #94A3B8; margin-top: 8px; }
.filter-card {
    background: #F0F5FF; border-radius: 12px; padding: 18px 22px 14px 22px;
    border: 1.5px solid #BFDBFE; margin-bottom: 16px;
}
.section-card {
    background: white; border-radius: 16px; padding: 24px 26px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.05); margin-bottom: 16px;
}
.section-title {
    font-size: 17px; font-weight: 700; color: #0F172A; margin-bottom: 18px;
    padding-bottom: 12px; border-bottom: 2px solid #EFF6FF; letter-spacing: -0.01em;
}

.stDownloadButton > button {
    background:#1D4ED8 !important;color:white !important;border:none !important;
    border-radius:8px !important;font-size:15px !important;font-weight:600 !important;padding:10px 24px !important;
}
.stDownloadButton > button:hover { background:#1E40AF !important; }
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════
#  데이터 로드 (원본 로직 유지 + 약간 정리)
# ══════════════════════════════════════════════
def _csv_mtime():
    """파일 수정시각 기반 캐시 키 — csv 변경 시 자동 갱신"""
    _candidates = [
        os.path.dirname(os.path.abspath(__file__)),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs"),
        "/mnt/user-data/outputs",
    ]
    def _find(fname):
        for d in _candidates:
            p = os.path.join(d, fname)
            if os.path.exists(p):
                return p
        return None
    t = 0
    for fname in ["forecast_data.csv", "actual_data.csv"]:
        p = _find(fname)
        if p:
            t += int(os.path.getmtime(p))
    return t

@st.cache_data(show_spinner=False)
def load_data(_mtime=0):
    """
    기대 컬럼
    - forecast_data.csv : ym, brand, series, combo, name, supply, forecast
    - actual_data.csv   : ym, combo, actual (+가능하면 brand/series/name/supply)
    """
    try:
        _dir = os.path.dirname(os.path.abspath(__file__))
        _candidates = [
            _dir,
            os.path.join(_dir, "outputs"),
            "/mnt/user-data/outputs",
        ]
        def _find(fname):
            for d in _candidates:
                p = os.path.join(d, fname)
                if os.path.exists(p):
                    return p
            raise FileNotFoundError(fname)

        f = pd.read_csv(_find("forecast_data.csv"), dtype={"combo": str})
        a = pd.read_csv(_find("actual_data.csv"),   dtype={"combo": str})
    except Exception:
        # 샘플 데이터
        np.random.seed(7)
        dates  = ["2025-06","2025-07","2025-08","2025-10","2025-11","2025-12","2026-01","2026-02","2026-03"]
        brands = ["데스커","일룸","퍼시스","시디즈"]
        series_list = ["ACCESSORY","IBLE","SPOON","SODA","T60","RINGO","T20","GX","AROUND","PLT"]
        supply_pool = ['시디즈(평택)', '베트남', '외주/상품']
        rows, a_rows = [], []
        for ym in dates:
            for b in brands:
                for s in series_list:
                    sup = np.random.choice(supply_pool + [np.nan], p=[0.28,0.28,0.28,0.16])
                    rows.append({
                        'ym':ym,'brand':b,'series':s,'combo':f"{s[:6]}-{b[:2]}",
                        'name':f"{b} {s}",'forecast':int(np.random.randint(200,4000)),'supply':sup
                    })
                    # 미래월은 실적 0
                    act = 0 if ym >= "2026-03" else max(0,int(np.random.normal(1800,900)))
                    a_rows.append({'ym':ym,'combo':f"{s[:6]}-{b[:2]}",'actual':act})
        f = pd.DataFrame(rows)
        a = pd.DataFrame(a_rows)

    # 최소 컬럼 보정
    for col in ['ym','series','brand','combo','supply','name','forecast']:
        if col not in f.columns:
            f[col] = np.nan
    for col in ['ym','combo','actual']:
        if col not in a.columns:
            a[col] = np.nan

    # 문자열 정리
    for df in [f, a]:
        for col in df.select_dtypes(include=['object','string']).columns:
            df[col] = df[col].astype(str).str.strip()

    # supply 정규화(원본 유지)
    if 'supply' in f.columns:
        SUPPLY_NORM = {
            '시디즈':      '시디즈(평택)', '의자내작':    '시디즈(평택)',
            '시디즈제품':  '시디즈(평택)', '시디즈평택':  '시디즈(평택)',
            '의자평택상품':'시디즈(평택)', '의자양지상품':'시디즈(평택)',
            '제품':        '시디즈(평택)', '평택의자':    '시디즈(평택)',
            'VN의자':      '베트남',       '베트남의자':  '베트남',
            '시디즈VN':    '베트남',       '시디즈vn':    '베트남',
            'FVN2':        '베트남',       '베트남상품':  '베트남',
            '베트남제품':  '베트남',
            '의자외작':    '외주/상품',    '외주상품':    '외주/상품',
            '상품':        '외주/상품',
            '': '<NA>', 'nan': '<NA>', 'NaN': '<NA>', 'None': '<NA>',
        }
        f['supply'] = f['supply'].astype(str).str.strip().replace(SUPPLY_NORM)
        _valid = {'시디즈(평택)', '베트남', '외주/상품', '<NA>'}
        f['supply'] = f['supply'].apply(lambda v: v if v in _valid else '<NA>')

    # 숫자화
    f["forecast"] = pd.to_numeric(f["forecast"], errors="coerce").fillna(0).astype(int)
    a["actual"]   = pd.to_numeric(a["actual"],   errors="coerce").fillna(0).astype(int)

    # 최소 데이터 필터(원본과 유사)
    f = f.dropna(subset=['series','brand','combo'])
    f = f[~f['series'].astype(str).str.strip().isin(['nan','NaN','None',''])]
    f = f[~f['series'].astype(str).str.isnumeric()]
    f = f[f['series'].astype(str).str.len() >= 2]
    brand_values = set(f['brand'].dropna().astype(str).str.strip().unique())
    f = f[~f['series'].astype(str).isin(brand_values)]

    return f, a

f_df, a_df = load_data(_mtime=_csv_mtime())

# mg_all: forecast/actual outer merge (원본 방식)
_a_cols = ["ym","combo","brand","series","name","supply","actual"]
_a_for_merge = a_df[[c for c in _a_cols if c in a_df.columns]].copy()
mg_all = pd.merge(f_df, _a_for_merge[["ym","combo","actual"]], on=["ym","combo"], how="outer")

# outer join 누락 컬럼 보정
for _col in ["brand","series","name","supply","forecast"]:
    if _col not in mg_all.columns:
        mg_all[_col] = pd.NA

# actual에만 있는 행의 메타 채우기 (가능한 경우)
_a_meta_cols = [c for c in ["ym","combo","brand","series","name","supply"] if c in a_df.columns]
if set(["ym","combo"]).issubset(set(_a_meta_cols)) and len(_a_meta_cols) > 2:
    _a_meta = a_df[_a_meta_cols].drop_duplicates(["ym","combo"])
    mg_all = mg_all.merge(_a_meta, on=["ym","combo"], how="left", suffixes=("","_from_a"))
    for _col in ["brand","series","name","supply"]:
        _col_a = _col + "_from_a"
        if _col_a in mg_all.columns:
            mg_all[_col] = mg_all[_col].fillna(mg_all[_col_a])
            mg_all.drop(columns=[_col_a], inplace=True)

mg_all["actual"]   = pd.to_numeric(mg_all.get("actual", 0),  errors='coerce').fillna(0).astype(int)
mg_all["forecast"] = pd.to_numeric(mg_all.get("forecast",0), errors='coerce').fillna(0).astype(int)
mg_all["차이"]      = mg_all["actual"] - mg_all["forecast"]
mg_all["오차량"]    = mg_all["차이"].abs()
mg_all["달성률(%)"] = np.where(mg_all["forecast"]>0,(mg_all["actual"]/mg_all["forecast"]*100).round(1),0)

try:
    mg_all["ym_dt"] = pd.to_datetime(mg_all["ym"].astype(str)+"-01")
except Exception:
    mg_all["ym_dt"] = mg_all["ym"]

# ══════════════════════════════════════════════
#  유틸
# ══════════════════════════════════════════════
def apply_filters(df, ym=None, ym_range=None, brands=None, supply=None):
    """
    ym       : 단일 월 문자열
    ym_range : (시작월, 종료월) 튜플
    """
    d = df.copy()
    if ym_range:
        start, end = ym_range
        d = d[(d["ym"] >= start) & (d["ym"] <= end)]
    elif ym:
        d = d[d["ym"] == ym]
    if brands:
        d = d[d["brand"].isin(brands)]
    if supply and supply != "전체":
        d = d[d["supply"] == supply]
    return d

def fmt_int(v):
    try:
        return f"{int(v):,}"
    except Exception:
        return str(v)

def fmt_pct(v):
    try:
        return f"{float(v):.1f}%"
    except Exception:
        return str(v)

# ══════════════════════════════════════════════
#  (NEW) 미래 예측 적정성 점검: baseline 생성/판정
# ══════════════════════════════════════════════
def add_actual_baselines(actual_df: pd.DataFrame, meta_df: pd.DataFrame) -> pd.DataFrame:
    """
    actual_df: columns [ym, combo, actual]
    meta_df  : forecast 메타 포함 df (combo, brand, series, name, supply)
    """
    a = actual_df.copy()
    a = a.dropna(subset=["ym","combo"])
    a["ym"] = a["ym"].astype(str).str.strip()
    a["combo"] = a["combo"].astype(str).str.strip()
    a["actual"] = pd.to_numeric(a["actual"], errors="coerce").fillna(0).astype(int)
    a["ym_dt"] = pd.to_datetime(a["ym"] + "-01")

    meta = (meta_df[["combo","brand","series","name","supply"]]
            .dropna(subset=["combo"])
            .drop_duplicates("combo"))
    a = a.merge(meta, on="combo", how="left")

    a = a.sort_values(["combo","ym_dt"])
    g = a.groupby("combo", group_keys=False)

    # 직전 3개월 평균을 기준으로 보려면 shift(1) 후 rolling
    a["ma3_actual"] = g["actual"].shift(1).rolling(3, min_periods=1).mean().reset_index(level=0, drop=True)

    a["mean12_actual"] = g["actual"].shift(1).rolling(12, min_periods=3).mean().reset_index(level=0, drop=True)
    a["std12_actual"]  = g["actual"].shift(1).rolling(12, min_periods=3).std(ddof=0).reset_index(level=0, drop=True)

    # YoY는 12개월 전 same month (shift 12)
    a["actual_yoy"] = g["actual"].shift(12)

    return a

def forecast_sanity_check(forecast_df: pd.DataFrame,
                          baseline_df: pd.DataFrame,
                          target_ym: str,
                          low_th: float = 0.8,
                          high_th: float = 1.3,
                          z_th: float = 2.0) -> pd.DataFrame:
    """
    forecast_df: columns [ym, combo, forecast, brand, series, name, supply]
    baseline_df: add_actual_baselines 결과
    """
    f = forecast_df.copy()
    f = f.dropna(subset=["ym","combo"])
    f["ym"] = f["ym"].astype(str).str.strip()
    f["combo"] = f["combo"].astype(str).str.strip()
    f["forecast"] = pd.to_numeric(f.get("forecast",0), errors="coerce").fillna(0).astype(int)

    f_t = f[f["ym"] == target_ym].copy()
    if f_t.empty:
        return pd.DataFrame(columns=["ym","brand","series","combo","name","supply","forecast",
                                     "ma3_actual","actual_yoy","ratio_ma3","ratio_yoy","z","판정"])

    b = baseline_df.copy()
    b_t = b[b["ym"] == target_ym][["ym","combo","ma3_actual","actual_yoy","mean12_actual","std12_actual"]].copy()

    out = f_t.merge(b_t, on=["ym","combo"], how="left")

    out["ratio_ma3"] = np.where(out["ma3_actual"] > 0, out["forecast"] / out["ma3_actual"], np.nan)
    out["ratio_yoy"] = np.where(out["actual_yoy"]  > 0, out["forecast"] / out["actual_yoy"],  np.nan)
    out["z"] = np.where(out["std12_actual"] > 0,
                        (out["forecast"] - out["mean12_actual"]) / out["std12_actual"],
                        np.nan)

    def judge(r):
        low_flag  = (pd.notna(r["ratio_ma3"]) and r["ratio_ma3"] < low_th) or (pd.notna(r["ratio_yoy"]) and r["ratio_yoy"] < low_th)
        high_flag = (pd.notna(r["ratio_ma3"]) and r["ratio_ma3"] > high_th) or (pd.notna(r["z"]) and r["z"] > z_th)
        if low_flag and high_flag:
            return "⚠️ 양쪽 신호(확인)"
        if low_flag:
            return "🔻 너무 낮음"
        if high_flag:
            return "🔺 너무 높음"
        return "✅ 적정"

    out["판정"] = out.apply(judge, axis=1)

    cols = ["ym","brand","series","combo","name","supply","forecast",
            "ma3_actual","actual_yoy","ratio_ma3","ratio_yoy","z","판정"]
    for c in cols:
        if c not in out.columns:
            out[c] = np.nan

    # 정렬: 문제 먼저
    order = {"🔻 너무 낮음": 0, "⚠️ 양쪽 신호(확인)": 1, "🔺 너무 높음": 2, "✅ 적정": 3}
    out["_ord"] = out["판정"].map(order).fillna(9)
    out = out.sort_values(["_ord","forecast"], ascending=[True, False]).drop(columns=["_ord"])
    return out[cols]

# ══════════════════════════════════════════════
#  사이드바
# ══════════════════════════════════════════════
with st.sidebar:
    st.markdown("""
    <div style="padding:20px 4px 4px 4px">
        <div style="font-size:17px;font-weight:900;color:#F8FAFC;letter-spacing:-0.02em;">📦 수요예측 모니터링</div>
        <div style="font-size:12px;color:#64748B;margin-top:4px;">Demand Forecast Dashboard</div>
    </div>""", unsafe_allow_html=True)
    st.markdown("---")

    # 조회 방식
    st.markdown("""
    <style>
    section[data-testid="stSidebar"] .stRadio > div {
        gap: 6px !important;
        flex-direction: row !important;
    }
    section[data-testid="stSidebar"] .stRadio > div > label {
        background: #1C2B3F !important;
        border: 1.5px solid #3D5A80 !important;
        border-radius: 7px !important;
        padding: 4px 8px !important;
        font-size: 11px !important;
        font-weight: 600 !important;
        color: #93C5FD !important;
        cursor: pointer !important;
        flex: 1 !important;
        text-align: center !important;
        white-space: nowrap !important;
    }
    section[data-testid="stSidebar"] .stRadio > div > label:has(input:checked) {
        background: #2563EB !important;
        border-color: #60A5FA !important;
        color: white !important;
        box-shadow: 0 2px 8px rgba(37,99,235,0.35) !important;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<div style="font-size:12px;font-weight:700;color:#93B4D8;margin-bottom:5px;">📅 조회 방식</div>', unsafe_allow_html=True)
    view_mode = st.radio("조회 방식", ["단일 월", "기간 범위"], horizontal=True, label_visibility="collapsed")

    # "모니터링(실적)" 기준 월 옵션: 실적이 있는 월만
    _yms_with_actual = set(mg_all[mg_all["actual"] > 0]["ym"].dropna().astype(str).unique())
    ym_options = sorted(_yms_with_actual)
    ym_options_desc = list(reversed(ym_options))

    sel_ym = None
    sel_ym_range = None

    if view_mode == "단일 월":
        if ym_options_desc:
            sel_ym = st.selectbox("기준 월 선택", ym_options_desc, label_visibility="collapsed")
        else:
            # 실적이 없으면 전체 ym 중 마지막을 잡음
            all_yms = sorted(mg_all["ym"].dropna().astype(str).unique())
            sel_ym = st.selectbox("기준 월 선택", list(reversed(all_yms)), label_visibility="collapsed")
        sel_ym_range = None
        period_label = sel_ym.replace("-","년 ") + "월"
        n_months = 1
    else:
        if not ym_options:
            all_yms = sorted(mg_all["ym"].dropna().astype(str).unique())
            ym_options = all_yms
        col_s, col_e = st.columns(2)
        with col_s:
            start_ym = st.selectbox("시작 월", ym_options, index=0, label_visibility="visible")
        with col_e:
            end_default = len(ym_options)-1
            end_ym = st.selectbox("종료 월", ym_options, index=end_default, label_visibility="visible")
        if start_ym > end_ym:
            st.warning("⚠️ 시작 월이 종료 월보다 늦습니다.")
            start_ym, end_ym = end_ym, start_ym
        sel_ym_range = (start_ym, end_ym)
        sel_ym = end_ym
        period_label = f"{start_ym} ~ {end_ym}"
        n_months = ym_options.index(end_ym) - ym_options.index(start_ym) + 1

    st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
    all_brands = sorted([b for b in mg_all["brand"].dropna().unique()])
    sel_brand_single = st.selectbox("🏷️ 브랜드", ["전체"] + all_brands)
    sel_brands = all_brands if sel_brand_single == "전체" else [sel_brand_single]

    st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
    _known_supply = ['시디즈(평택)', '베트남', '외주/상품']
    supply_vals = [v for v in _known_supply if v in set(mg_all["supply"].dropna().unique())]
    sel_supply = st.selectbox("🏭 공급단", ["전체"] + supply_vals)

    st.markdown("---")
    st.markdown(f"""<div style="font-size:13px;color:#94A3B8;line-height:2.2;">
        📆 전체 기간: <b style="color:#CBD5E1">{str(mg_all['ym'].min())} ~ {str(mg_all['ym'].max())}</b><br>
        🔢 총 콤보 수: <b style="color:#CBD5E1">{mg_all['combo'].nunique():,}개</b>
    </div>""", unsafe_allow_html=True)

    # (옵션) 사이드바 챗봇: 원본 유지 (genai 없으면 자동 비활성)
    st.markdown("---")
    st.markdown('<div style="font-size:12px;font-weight:700;color:#93B4D8;margin-bottom:4px;">🤖 AI 분석(선택)</div>', unsafe_allow_html=True)

    api_key = st.text_input("Gemini API Key", type="password", placeholder="AIza...", label_visibility="collapsed", key="gemini_api_key")
    if not api_key:
        st.caption("API 키가 없어도 모든 분석은 사용 가능합니다. (AI 답변만 비활성)")

# ══════════════════════════════════════════════
#  탭
# ══════════════════════════════════════════════
tab1, tab2, tab3, tab4, tab_fc = st.tabs([
    "  📊 개요  ","  📈 월별 추이  ","  🔎 시리즈 분석  ","  📋 상세 데이터  ","  ✅ 예측 점검  "
])

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  탭1: 개요
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab1:
    df_ov = apply_filters(mg_all, ym=sel_ym if not sel_ym_range else None, ym_range=sel_ym_range, brands=sel_brands, supply=sel_supply)
    if df_ov.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다."); st.stop()

    month_label = period_label

    t_f=int(df_ov["forecast"].sum()); t_a=int(df_ov["actual"].sum())
    t_d=t_a-t_f; t_r=round(t_a/t_f*100,1) if t_f>0 else 0.0

    c1,c2,c3,c4=st.columns(4)
    for col,color,label,value,sub in [
        (c1,"#3B82F6","예측 수요",fmt_int(t_f),f"{month_label}"),
        (c2,"#10B981","실 수주",fmt_int(t_a),f"{month_label} 실수주 합계"),
        (c3,"#F59E0B" if t_d>=0 else "#EF4444","예측 오차",("▲ +" if t_d>=0 else "▼ ")+fmt_int(abs(t_d)),"실수주 − 예측"),
        (c4,"#8B5CF6","달성률",fmt_pct(t_r),"실수주 ÷ 예측 × 100"),
    ]:
        with col:
            st.markdown(f"""<div class="kpi-wrap" style="border-left-color:{color}">
                <div class="kpi-label">{label}</div>
                <div class="kpi-value" style="color:{color}">{value}</div>
                <div class="kpi-sub">{sub}</div></div>""", unsafe_allow_html=True)

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    brand_agg=df_ov.groupby("brand").agg(forecast=("forecast","sum"),actual=("actual","sum")).reset_index()
    brand_agg["달성률"]=np.where(brand_agg["forecast"]>0,(brand_agg["actual"]/brand_agg["forecast"]*100).round(1),0)

    col_l,col_r=st.columns([3,2])
    with col_l:
        st.markdown('<div class="section-card"><div class="section-title">브랜드별 예측 vs 실수주</div>', unsafe_allow_html=True)
        fig_bar=go.Figure()
        fig_bar.add_trace(go.Bar(name="예측 수요",x=brand_agg["brand"],y=brand_agg["forecast"],marker_color="#93C5FD",text=brand_agg["forecast"].apply(fmt_int),textposition="outside"))
        fig_bar.add_trace(go.Bar(name="실 수주",x=brand_agg["brand"],y=brand_agg["actual"],marker_color="#34D399",text=brand_agg["actual"].apply(fmt_int),textposition="outside"))
        fig_bar.update_layout(barmode="group",template="plotly_white",height=320,margin=dict(l=0,r=0,t=10,b=0),
                              font=dict(size=14),legend=dict(orientation="h",yanchor="bottom",y=1.02),
                              yaxis=dict(showgrid=True,gridcolor="#F3F4F6"))
        st.plotly_chart(fig_bar,use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with col_r:
        st.markdown('<div class="section-card"><div class="section-title">브랜드별 달성률</div>', unsafe_allow_html=True)
        bar_colors=["#22C55E" if v>=95 else "#F59E0B" if v>=80 else "#EF4444" for v in brand_agg["달성률"]]
        fig_rate=go.Figure(go.Bar(x=brand_agg["달성률"],y=brand_agg["brand"],orientation="h",marker_color=bar_colors,
                                  text=[f"{v:.1f}%" for v in brand_agg["달성률"]],textposition="outside"))
        fig_rate.add_vline(x=100,line_dash="dot",line_color="#94A3B8",annotation_text="100%",annotation_font_size=13)
        fig_rate.update_layout(template="plotly_white",height=320,margin=dict(l=0,r=50,t=10,b=0),
                               font=dict(size=14),xaxis=dict(range=[0,max(135,brand_agg["달성률"].max()+20)]))
        st.plotly_chart(fig_rate,use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  탭2: 월별 추이
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab2:
    df_ts=apply_filters(mg_all, ym_range=sel_ym_range, brands=sel_brands, supply=sel_supply)
    if view_mode == "단일 월":
        st.info(f"📌 현재 **단일 월({sel_ym})** 조회 중입니다. 기간 범위로 전환하면 여러 달 추이를 비교할 수 있습니다.")
        df_ts = apply_filters(mg_all, brands=sel_brands, supply=sel_supply)  # 전체 기간 추이

    if df_ts.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        st.markdown('<div class="filter-card">', unsafe_allow_html=True)
        fc1,fc2=st.columns([1,4])
        with fc1:
            ts_mode=st.radio("📐 집계 기준",["브랜드별","시리즈별"],horizontal=False)
        with fc2:
            group_col="brand" if ts_mode=="브랜드별" else "series"
            choices=sorted([c for c in df_ts[group_col].dropna().unique()])
            default_c=choices[:4] if len(choices)>4 else choices
            ts_sel=st.multiselect(f"📌 표시할 {ts_mode[:-1]} 선택",choices,default=default_c)
        st.markdown('</div>', unsafe_allow_html=True)

        if not ts_sel:
            st.info(f"위에서 {ts_mode[:-1]}을 하나 이상 선택하세요.")
        else:
            agg_ts=(df_ts[df_ts[group_col].isin(ts_sel)]
                    .groupby(["ym_dt",group_col])
                    .agg(forecast=("forecast","sum"),actual=("actual","sum"))
                    .reset_index().sort_values("ym_dt"))

            st.markdown('<div class="section-card"><div class="section-title">월별 예측 vs 실수주 추이</div>', unsafe_allow_html=True)
            fig_ts=go.Figure()
            for item in ts_sel:
                d=agg_ts[agg_ts[group_col]==item].sort_values("ym_dt")
                fig_ts.add_trace(go.Scatter(x=d["ym_dt"],y=d["forecast"],name=f"{item} 예측",mode="lines+markers",line=dict(dash="dot",width=2)))
                fig_ts.add_trace(go.Scatter(x=d["ym_dt"],y=d["actual"],name=f"{item} 실적",mode="lines+markers",line=dict(width=2.5)))
            fig_ts.update_layout(template="plotly_white",height=380,margin=dict(l=0,r=0,t=10,b=0),
                                 font=dict(size=14),xaxis=dict(title="기준월",showgrid=False),
                                 yaxis=dict(title="수량",showgrid=True,gridcolor="#F3F4F6"),
                                 legend=dict(orientation="h",yanchor="bottom",y=1.02),
                                 hovermode="x unified")
            st.plotly_chart(fig_ts,use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)

            st.markdown('<div class="section-card"><div class="section-title">월별 달성률 추이</div>', unsafe_allow_html=True)
            rate_ts=agg_ts.copy()
            rate_ts["달성률"]=np.where(rate_ts["forecast"]>0,(rate_ts["actual"]/rate_ts["forecast"]*100).round(1),0)
            fig_rt=go.Figure()
            for item in ts_sel:
                d=rate_ts[rate_ts[group_col]==item].sort_values("ym_dt")
                fig_rt.add_trace(go.Scatter(x=d["ym_dt"],y=d["달성률"],name=item,mode="lines+markers",line=dict(width=2.5)))
            fig_rt.add_hline(y=100,line_dash="dot",line_color="#94A3B8",annotation_text="100% 기준",annotation_font_size=13)
            fig_rt.update_layout(template="plotly_white",height=280,margin=dict(l=0,r=0,t=10,b=0),
                                 font=dict(size=14),xaxis=dict(title="기준월",showgrid=False),
                                 yaxis=dict(title="달성률 (%)",showgrid=True,gridcolor="#F3F4F6"),
                                 legend=dict(orientation="h",yanchor="bottom",y=1.02),
                                 hovermode="x unified")
            st.plotly_chart(fig_rt,use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  탭3: 시리즈 분석
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab3:
    df_sr=apply_filters(mg_all,ym=sel_ym if not sel_ym_range else None,ym_range=sel_ym_range,brands=sel_brands,supply=sel_supply)
    if df_sr.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        st.markdown('<div class="filter-card">', unsafe_allow_html=True)
        sf1,sf2,sf3=st.columns([1,1,2])
        with sf1:
            top_n=st.slider("📊 Top N",5,30,20,key="sr_topn")
        with sf2:
            sr_sort=st.selectbox("🔃 정렬 기준",["차이량(실-예측) 큰 순","예측수요 큰 순","실수주 큰 순","달성률 높은 순","달성률 낮은 순"],key="sr_sort")
        with sf3:
            st.markdown(f"<div style='padding-top:36px;font-size:15px;color:#1D4ED8;font-weight:600'>상위 <b style='font-size:20px'>{top_n}</b>개 시리즈 · 정렬: <b>{sr_sort}</b></div>",unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        sr_agg=df_sr.groupby("series").agg(forecast=("forecast","sum"),actual=("actual","sum")).reset_index()
        sr_agg["차이량"]=sr_agg["actual"]-sr_agg["forecast"]
        sr_agg["오차량"]=sr_agg["차이량"].abs()
        sr_agg["달성률(%)"]=np.where(sr_agg["forecast"]>0,(sr_agg["actual"]/sr_agg["forecast"]*100).round(1),0)

        sr_sort_map={
            "차이량(실-예측) 큰 순":("오차량",False),
            "예측수요 큰 순":("forecast",False),
            "실수주 큰 순":("actual",False),
            "달성률 높은 순":("달성률(%)",False),
            "달성률 낮은 순":("달성률(%)",True)
        }
        ss_col,ss_asc=sr_sort_map[sr_sort]
        sr_top=sr_agg.sort_values(ss_col,ascending=ss_asc).head(top_n)
        sr_plot=sr_top.sort_values("forecast",ascending=True)
        chart_h=max(420,top_n*32)

        col_l,col_r=st.columns(2)
        with col_l:
            st.markdown(f'<div class="section-card"><div class="section-title">예측/실적/차이 (Top {top_n})</div>', unsafe_allow_html=True)
            fig_3bar=go.Figure()
            fig_3bar.add_trace(go.Bar(y=sr_plot["series"],x=sr_plot["forecast"],name="예측수요",orientation="h",marker_color="#5B8DEF"))
            fig_3bar.add_trace(go.Bar(y=sr_plot["series"],x=sr_plot["actual"],name="실수주",orientation="h",marker_color="#34D399"))
            diff_colors=["#60A5FA" if v>=0 else "#F87171" for v in sr_plot["차이량"]]
            fig_3bar.add_trace(go.Bar(y=sr_plot["series"],x=sr_plot["차이량"],name="차이량(실-예측)",orientation="h",marker_color=diff_colors))
            fig_3bar.update_layout(barmode="group",template="plotly_white",height=chart_h,margin=dict(l=0,r=20,t=10,b=0),
                                   font=dict(size=13),xaxis=dict(showgrid=True,gridcolor="#F3F4F6"))
            st.plotly_chart(fig_3bar,use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)

        with col_r:
            st.markdown(f'<div class="section-card"><div class="section-title">달성률 (Top {top_n})</div>', unsafe_allow_html=True)
            rate_colors=["#34D399" if v>=100 else "#FBBF24" if v>=90 else "#F87171" for v in sr_plot["달성률(%)"]]
            fig_rate=go.Figure(go.Bar(y=sr_plot["series"],x=sr_plot["달성률(%)"],orientation="h",marker_color=rate_colors,
                                      text=[f"{v:.1f}%" for v in sr_plot["달성률(%)"]],textposition="outside"))
            fig_rate.add_vline(x=100,line_dash="dash",line_color="#94A3B8",annotation_text="100%")
            x_max=max(150,float(sr_plot["달성률(%)"].max())+30)
            fig_rate.update_layout(template="plotly_white",height=chart_h,margin=dict(l=0,r=40,t=10,b=0),
                                   font=dict(size=13),xaxis=dict(range=[0,x_max],showgrid=True,gridcolor="#F3F4F6"))
            st.plotly_chart(fig_rate,use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="section-card"><div class="section-title">시리즈별 상세 테이블</div>', unsafe_allow_html=True)
        disp=sr_top.rename(columns={"series":"시리즈","forecast":"예측수요","actual":"실수주","차이량":"차이량(실-예측)","달성률(%)":"달성률(%)"})[
            ["시리즈","예측수요","실수주","차이량(실-예측)","달성률(%)"]
        ].copy()
        st.dataframe(disp, use_container_width=True, height=340)
        st.markdown('</div>', unsafe_allow_html=True)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  탭4: 상세 데이터
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab4:
    df_det=apply_filters(mg_all,ym=sel_ym if not sel_ym_range else None,ym_range=sel_ym_range,brands=sel_brands,supply=sel_supply)
    if df_det.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        st.markdown('<div class="filter-card">', unsafe_allow_html=True)
        dc1,dc2,dc3=st.columns([2,2,1])
        with dc1:
            search=st.text_input("🔍 검색",placeholder="콤보코드 / 시리즈명 / 품목명...")
        with dc2:
            sort_by=st.selectbox("🔃 정렬 기준",["오차량 큰 순","예측수요 큰 순","실수주 큰 순","달성률 높은 순","달성률 낮은 순"])
        with dc3:
            show_n=st.slider("📋 표시 행 수",10,300,50)
        st.markdown('</div>', unsafe_allow_html=True)

        sort_map={"오차량 큰 순":("오차량",False),"예측수요 큰 순":("forecast",False),"실수주 큰 순":("actual",False),"달성률 높은 순":("달성률(%)",False),"달성률 낮은 순":("달성률(%)",True)}
        sc,sa=sort_map[sort_by]
        df_det2=df_det.sort_values(sc,ascending=sa)
        if search:
            mask=(df_det2["combo"].astype(str).str.contains(search,case=False,na=False)|
                  df_det2["series"].astype(str).str.contains(search,case=False,na=False)|
                  df_det2["name"].astype(str).str.contains(search,case=False,na=False))
            df_det2=df_det2[mask]

        cols_show=["ym","brand","series","combo","name","supply","forecast","actual","차이","달성률(%)"]
        display_det=df_det2[cols_show].head(show_n).copy()
        st.dataframe(display_det, use_container_width=True, height=520)

        csv_data=df_det2[cols_show].to_csv(index=False,encoding="utf-8-sig")
        st.download_button("⬇️ CSV 다운로드",data=csv_data,file_name=f"forecast_detail_{period_label.replace(' ','').replace('~','_')}.csv",mime="text/csv")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  (NEW) 탭5: 예측 점검 (미래 예측 적정성)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with tab_fc:
    st.markdown('<div class="section-card"><div class="section-title">✅ 미래 예측 적정성 점검 (실적 기반)</div>', unsafe_allow_html=True)

    # 대상 월: forecast_data에 존재하는 월 전체(미래 포함)
    forecast_months = sorted([m for m in f_df["ym"].dropna().astype(str).unique()], reverse=True)
    if not forecast_months:
        st.warning("forecast_data.csv에 ym이 없습니다.")
        st.stop()

    # 기본은 sel_ym가 forecast_months에 있으면 그걸, 없으면 최신 forecast_month
    default_idx = 0
    if sel_ym in forecast_months:
        default_idx = forecast_months.index(sel_ym)

    colA, colB, colC, colD = st.columns([1.3, 1, 1, 1])
    with colA:
        target_ym = st.selectbox("점검할 예측 월", options=forecast_months, index=default_idx)
    with colB:
        low_th  = st.slider("🔻 낮음 기준(3M/YoY 비율)", 0.30, 1.00, 0.80, 0.05)
    with colC:
        high_th = st.slider("🔺 높음 기준(3M 비율)",     1.00, 3.00, 1.30, 0.05)
    with colD:
        z_th    = st.slider("📈 z-score 기준",           0.50, 5.00, 2.00, 0.10)

    # 기준선 계산(실적 기반)
    baseline = add_actual_baselines(a_df[["ym","combo","actual"]], f_df)

    # 선택월 필터(브랜드/공급단)도 반영
    f_for_check = f_df.copy()
    if sel_brands:
        f_for_check = f_for_check[f_for_check["brand"].isin(sel_brands)]
    if sel_supply and sel_supply != "전체":
        f_for_check = f_for_check[f_for_check["supply"] == sel_supply]

    chk = forecast_sanity_check(f_for_check, baseline, target_ym, low_th, high_th, z_th)

    if chk.empty:
        st.info("선택한 조건/월에 점검할 예측 데이터가 없습니다.")
        st.markdown('</div>', unsafe_allow_html=True)
        st.stop()

    # KPI
    c1,c2,c3,c4 = st.columns(4)
    with c1:
        st.metric("점검 품목 수", f"{len(chk):,}")
    with c2:
        st.metric("🔻 너무 낮음", f"{int((chk['판정']=='🔻 너무 낮음').sum()):,}")
    with c3:
        st.metric("⚠️ 양쪽 신호", f"{int((chk['판정'].astype(str).str.contains('양쪽')).sum()):,}")
    with c4:
        st.metric("🔺 너무 높음", f"{int((chk['판정']=='🔺 너무 높음').sum()):,}")

    # 브랜드 요약
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    brand_sum = (chk.groupby("brand", dropna=False)
                 .agg(예측=("forecast","sum"),
                      낮음=("판정", lambda s: int((s=="🔻 너무 낮음").sum())),
                      높음=("판정", lambda s: int((s=="🔺 너무 높음").sum())),
                      점검수=("판정","count"))
                 .reset_index())
    brand_sum["낮음비중(%)"] = np.where(brand_sum["점검수"]>0, (brand_sum["낮음"]/brand_sum["점검수"]*100).round(1), 0)

    colL, colR = st.columns([2,3])
    with colL:
        st.markdown('<div class="section-card"><div class="section-title">브랜드별 점검 요약</div>', unsafe_allow_html=True)
        st.dataframe(brand_sum.sort_values(["낮음비중(%)","예측"], ascending=[False, False]),
                     use_container_width=True, height=320)
        st.markdown("</div>", unsafe_allow_html=True)

    with colR:
        st.markdown('<div class="section-card"><div class="section-title">판정 분포</div>', unsafe_allow_html=True)
        dist = chk["판정"].value_counts().reset_index()
        dist.columns = ["판정","건수"]
        fig = go.Figure(go.Bar(x=dist["판정"], y=dist["건수"], text=dist["건수"], textposition="outside"))
        fig.update_layout(template="plotly_white", height=320, margin=dict(l=0,r=0,t=10,b=0))
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # 상세 테이블
    st.markdown('<div class="section-card"><div class="section-title">품목별 점검 결과 (실적 기반)</div>', unsafe_allow_html=True)

    show_cols = ["ym","brand","series","combo","name","supply","forecast","ma3_actual","actual_yoy","ratio_ma3","ratio_yoy","z","판정"]
    out = chk[show_cols].copy()

    # 포맷
    def _fmt_ratio(x):
        return "" if pd.isna(x) else f"{x:.2f}x"
    def _fmt_z(x):
        return "" if pd.isna(x) else f"{x:.2f}"
    out["ratio_ma3"] = out["ratio_ma3"].apply(_fmt_ratio)
    out["ratio_yoy"] = out["ratio_yoy"].apply(_fmt_ratio)
    out["z"]         = out["z"].apply(_fmt_z)

    st.dataframe(out, use_container_width=True, height=520)

    csv_chk = chk.to_csv(index=False, encoding="utf-8-sig")
    st.download_button("⬇️ 점검 결과 CSV 다운로드", data=csv_chk,
                       file_name=f"forecast_sanity_{target_ym}.csv", mime="text/csv")
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("""
    <div style="font-size:13px;color:#64748B;line-height:1.9;margin-top:8px">
    <b>판정 기준</b><br>
    - 🔻 너무 낮음: (예측 / 직전3개월 실적평균) &lt; 기준 또는 (예측 / 전년동월 실적) &lt; 기준<br>
    - 🔺 너무 높음: (예측 / 직전3개월 실적평균) &gt; 기준 또는 z-score &gt; 기준<br>
    - ⚠️ 양쪽 신호: 낮음/높음 신호가 동시에 발생 (데이터 공백/급변 가능) — 원인 확인 권장
    </div>
    """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────
# 하단 안내
# ─────────────────────────────────────────────
st.caption("📌 CSV 파일을 app.py와 같은 폴더(또는 outputs/)에 두면 자동 로드됩니다. forecast_data.csv / actual_data.csv")
