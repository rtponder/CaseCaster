"""
casecaster_app.py

Restyled Streamlit dashboard for the CaseCaster demo — dark navy header and
sidebar, teal accents, card-based metrics, and a carrier intelligence panel.
Runs entirely against the synthetic CSVs in /data, so it works with no
Snowflake account or credentials.

Usage:
    streamlit run app/casecaster_app.py
"""

import os

import pandas as pd
import streamlit as st

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

TIER_ORDER = ["SPECIFIC", "TYPE_SEV_LIAB", "TYPE_SEVERITY", "TYPE_ONLY"]
TIER_BADGE_LABELS = {
    "SPECIFIC": "TYPE • SEV • LIABILITY • PLAINTIFF",
    "TYPE_SEV_LIAB": "TYPE • SEV • LIABILITY",
    "TYPE_SEVERITY": "TYPE • SEVERITY",
    "TYPE_ONLY": "TYPE ONLY",
}

# ---------------------------------------------------------------------------
# Page config + theme
# ---------------------------------------------------------------------------
st.set_page_config(page_title="CaseCaster", page_icon="⚖️", layout="wide")

NAVY = "#0f1f3d"
NAVY_DARK = "#0a1730"
TEAL = "#2dd4da"
ORANGE = "#e08a3c"
CARD_BG = "#ffffff"
PAGE_BG = "#f4f6f9"
TEXT_DARK = "#14213d"
TEXT_MUTED = "#6b7688"

CUSTOM_CSS = f"""
<style>
    .stApp {{
        background-color: {PAGE_BG};
    }}
    #MainMenu, footer, header {{visibility: hidden;}}

    section[data-testid="stSidebar"] {{
        background-color: {NAVY};
    }}
    section[data-testid="stSidebar"] * {{
        color: #cdd6e8;
    }}
    .sidebar-eyebrow {{
        color: {ORANGE};
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        margin-bottom: 0.1rem;
    }}
    .sidebar-title {{
        color: white;
        font-size: 1.35rem;
        font-weight: 800;
        margin-bottom: 0;
    }}
    .sidebar-subtitle {{
        color: #8fa0c2;
        font-size: 0.8rem;
        margin-bottom: 1.2rem;
    }}
    .sidebar-nav-label {{
        color: #8fa0c2;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }}
    .sidebar-nav-item {{
        background-color: rgba(255,255,255,0.06);
        border-left: 3px solid {ORANGE};
        border-radius: 4px;
        padding: 0.5rem 0.7rem;
        color: white;
        font-size: 0.85rem;
        margin-bottom: 1rem;
    }}
    .sidebar-about-label {{
        color: #8fa0c2;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        margin-top: 1.5rem;
    }}
    .sidebar-about-text {{
        color: #8898b5;
        font-size: 0.78rem;
        line-height: 1.4;
        margin-top: 0.4rem;
        margin-bottom: 1rem;
    }}

    .header-banner {{
        background: linear-gradient(135deg, {NAVY} 0%, {NAVY_DARK} 100%);
        border-radius: 10px;
        padding: 1.4rem 1.8rem;
        border-bottom: 3px solid {TEAL};
        margin-bottom: 1.5rem;
    }}
    .header-title {{
        color: white;
        font-size: 1.7rem;
        font-weight: 800;
        letter-spacing: 0.02em;
        margin: 0;
    }}
    .header-subtitle {{
        color: {TEAL};
        font-size: 0.8rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        margin: 0;
    }}

    .section-label {{
        color: {TEXT_MUTED};
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        border-bottom: 2px solid {TEAL};
        display: inline-block;
        padding-bottom: 0.3rem;
        margin-bottom: 0.8rem;
        margin-top: 0.5rem;
    }}

    .prediction-card {{
        background: linear-gradient(135deg, {NAVY} 0%, {NAVY_DARK} 100%);
        border-radius: 10px;
        padding: 1.5rem 1.8rem;
        color: white;
        margin-bottom: 1rem;
    }}
    .tier-badge {{
        display: inline-block;
        background-color: rgba(45, 212, 218, 0.15);
        color: {TEAL};
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        padding: 0.25rem 0.6rem;
        border-radius: 4px;
        margin-bottom: 0.8rem;
    }}
    .confidence-badge {{
        display: inline-block;
        background-color: rgba(52, 199, 89, 0.15);
        color: #34c759;
        font-size: 0.7rem;
        font-weight: 700;
        padding: 0.25rem 0.6rem;
        border-radius: 4px;
        float: right;
    }}
    .prediction-label {{
        color: #8fa0c2;
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        margin-bottom: 0.3rem;
    }}
    .prediction-range {{
        color: {TEAL};
        font-size: 2.3rem;
        font-weight: 800;
        margin-bottom: 0.3rem;
    }}
    .prediction-meta {{
        color: #a9b6cf;
        font-size: 0.82rem;
    }}

    .metric-card {{
        background-color: {CARD_BG};
        border-radius: 8px;
        border-top: 3px solid {TEAL};
        padding: 1rem 1.2rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        margin-bottom: 1rem;
    }}
    .metric-label {{
        color: {TEXT_MUTED};
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        margin-bottom: 0.3rem;
    }}
    .metric-value {{
        color: {TEXT_DARK};
        font-size: 1.5rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }}
    .metric-sub {{
        color: {TEXT_MUTED};
        font-size: 0.75rem;
    }}

    .info-box {{
        background-color: #eaf6f7;
        border-left: 3px solid {TEAL};
        border-radius: 4px;
        padding: 0.8rem 1rem;
        font-size: 0.85rem;
        color: {TEXT_DARK};
        margin-bottom: 1rem;
    }}
    .tip-box {{
        background-color: #fff8ec;
        border-left: 3px solid {ORANGE};
        border-radius: 4px;
        padding: 0.8rem 1rem;
        font-size: 0.85rem;
        color: {TEXT_DARK};
        margin-bottom: 1rem;
    }}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
@st.cache_data
def load_fact_cases() -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA_DIR, "fact_cases.csv"))


@st.cache_data
def load_predictions() -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA_DIR, "case_predictions.csv"))


@st.cache_data
def load_carrier_stats() -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA_DIR, "carrier_stats.csv"))


def find_best_tier(predictions: pd.DataFrame, case_type: str, severity: str,
                    liability: str, plaintiff_type: str):
    """Walk fallback tiers from most to least specific; return first match."""
    filters = {
        "SPECIFIC": {
            "CASE_TYPE": case_type, "INJURY_SEVERITY": severity,
            "LIABILITY_STANCE": liability, "PLAINTIFF_TYPE": plaintiff_type,
        },
        "TYPE_SEV_LIAB": {
            "CASE_TYPE": case_type, "INJURY_SEVERITY": severity,
            "LIABILITY_STANCE": liability,
        },
        "TYPE_SEVERITY": {
            "CASE_TYPE": case_type, "INJURY_SEVERITY": severity,
        },
        "TYPE_ONLY": {
            "CASE_TYPE": case_type,
        },
    }
    for tier in TIER_ORDER:
        subset = predictions[predictions["TIER"] == tier]
        for col, val in filters[tier].items():
            subset = subset[subset[col] == val]
        if not subset.empty:
            return tier, subset.iloc[0]
    return None, None


def metric_card(label: str, value: str, sub: str = ""):
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="sidebar-eyebrow">TEST LAW FIRM</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">CaseCaster</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-subtitle">Intake Prediction</div>', unsafe_allow_html=True)

    st.markdown('<div class="sidebar-nav-label">NAVIGATION</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-nav-item">⚖️&nbsp;&nbsp;Intake Predictor</div>', unsafe_allow_html=True)

    st.markdown('<div class="sidebar-about-label">ABOUT</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sidebar-about-text">Predictions are based on resolved cases. '
        'Settlement ranges reflect historical outcomes and should be used as a '
        'reference, not a guarantee.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sidebar-about-text">Match tiers indicate how closely the '
        'historical pool aligns with the current case profile.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sidebar-about-text" style="opacity:0.6;">Demo build — '
        'synthetic data only.</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="header-banner">
        <div class="header-title">⚖️ CASE CASTER</div>
        <div class="header-subtitle">INTAKE PREDICTION TOOL &nbsp;·&nbsp; TEST LAW FIRM</div>
    </div>
    """,
    unsafe_allow_html=True,
)

fact_cases = load_fact_cases()
predictions = load_predictions()
carrier_stats = load_carrier_stats()

left_col, right_col = st.columns([1, 1.3], gap="large")

# ---------------------------------------------------------------------------
# Left column: case intake form
# ---------------------------------------------------------------------------
with left_col:
    st.markdown('<div class="section-label">CASE PROFILE</div>', unsafe_allow_html=True)

    case_type = st.selectbox("Case Type", sorted(fact_cases["CASE_TYPE"].unique()))

    c1, c2 = st.columns(2)
    with c1:
        severity = st.selectbox("Injury Severity", sorted(fact_cases["INJURY_SEVERITY"].unique()))
    with c2:
        liability = st.selectbox("Liability Clarity", sorted(fact_cases["LIABILITY_STANCE"].unique()))

    defendant_type = st.selectbox("Defendant Type", sorted(fact_cases["DEFENDANT_TYPE"].unique()))
    plaintiff_type = st.selectbox("Plaintiff Type", sorted(fact_cases["PLAINTIFF_TYPE"].dropna().unique()))

    st.markdown('<div class="section-label">CARRIER FILTER</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="info-box">Filters <b>comparable cases only</b> — the predicted '
        'settlement range always draws from the full case pool to ensure statistical '
        'reliability.</div>',
        unsafe_allow_html=True,
    )
    carrier = st.selectbox("Insurance Carrier", sorted(carrier_stats["INSURANCE_CARRIER"].unique()))

    st.markdown('<div class="section-label">FINANCIAL DETAILS</div>', unsafe_allow_html=True)
    f1, f2 = st.columns(2)
    with f1:
        medical_specials_input = st.number_input("Medical Specials ($)", min_value=0, value=5000, step=500)
    with f2:
        lost_wages_input = st.number_input("Lost Wages ($)", min_value=0, value=2500, step=500)

# ---------------------------------------------------------------------------
# Right column: prediction + carrier intelligence
# ---------------------------------------------------------------------------
with right_col:
    tier, result = find_best_tier(predictions, case_type, severity, liability, plaintiff_type)

    if result is None:
        st.warning("Not enough historical data for this case profile yet.")
    else:
        confidence_label = "High Confidence" if result["CONFIDENCE_SCORE"] >= 0.65 else "Moderate Confidence"

        # Blend the tier's historical recovery multiple with the medical
        # specials entered, so the financial details fields do something.
        blended_low = result["SETTLEMENT_RANGE_LOW"]
        blended_high = result["SETTLEMENT_RANGE_HIGH"]
        if medical_specials_input > 0 and pd.notna(result["AVG_RECOVERY_MULTIPLE"]):
            specials_estimate = medical_specials_input * result["AVG_RECOVERY_MULTIPLE"]
            blended_low = round((blended_low + specials_estimate * 0.85) / 2, -2)
            blended_high = round((blended_high + specials_estimate * 1.15) / 2, -2)

        st.markdown(
            f"""
            <div class="prediction-card">
                <span class="tier-badge">{TIER_BADGE_LABELS[tier]}</span>
                <span class="confidence-badge">● {result['CONFIDENCE_SCORE']:.1f} {confidence_label}</span>
                <div style="clear:both;"></div>
                <div class="prediction-label">PREDICTED SETTLEMENT RANGE</div>
                <div class="prediction-range">${blended_low:,.0f} &nbsp;—&nbsp; ${blended_high:,.0f}</div>
                <div class="prediction-meta">Median ${result['SETTLEMENT_MEDIAN']:,.0f} &nbsp;·&nbsp;
                Avg ${result['SETTLEMENT_AVG']:,.0f} &nbsp;·&nbsp; {int(result['CASE_COUNT'])} historical cases</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        m1, m2, m3 = st.columns(3)
        with m1:
            days_range = (
                f"P25–P75: {result['DAYS_RANGE_LOW']:.0f} mo – {result['DAYS_RANGE_HIGH']:.0f} mo"
                if pd.notna(result["DAYS_RANGE_LOW"]) else ""
            )
            metric_card("TIMELINE TO RESOLUTION",
                        f"{result['AVG_DAYS_TO_RESOLUTION']:.0f} mo" if pd.notna(result["AVG_DAYS_TO_RESOLUTION"]) else "N/A",
                        days_range)
        with m2:
            net_to_client = result["SETTLEMENT_AVG"] - (result["SETTLEMENT_AVG"] / result["AVG_RECOVERY_MULTIPLE"]) if pd.notna(result["AVG_RECOVERY_MULTIPLE"]) else None
            metric_card("RECOVERY MULTIPLE",
                        f"{result['AVG_RECOVERY_MULTIPLE']:.1f}x" if pd.notna(result["AVG_RECOVERY_MULTIPLE"]) else "N/A",
                        f"Avg net to client: ${net_to_client:,.0f}" if net_to_client else "")
        with m3:
            metric_card("WIN RATE", f"{result['WIN_RATE']:.0%}", "% of cases resolved with a win")

        st.markdown('<div class="section-label">CARRIER INTELLIGENCE</div>', unsafe_allow_html=True)

        carrier_row = carrier_stats[carrier_stats["INSURANCE_CARRIER"] == carrier]
        if carrier_row.empty:
            st.info(f"Not enough historical cases with {carrier} yet.")
        else:
            carrier_row = carrier_row.iloc[0]
            st.markdown(
                f'<div class="info-box">Based on <b>{int(carrier_row["CASE_COUNT"])} historical cases</b> '
                f'with {carrier}.</div>',
                unsafe_allow_html=True,
            )

            c1, c2, c3 = st.columns(3)
            with c1:
                metric_card("AVG SETTLEMENT", f"${carrier_row['AVG_SETTLEMENT']:,.0f}",
                            f"Median: ${carrier_row['MEDIAN_SETTLEMENT']:,.0f}")
            with c2:
                metric_card("AVG FIRST OFFER", f"${carrier_row['AVG_FIRST_OFFER']:,.0f}" if pd.notna(carrier_row["AVG_FIRST_OFFER"]) else "N/A",
                            f"Offer-to-settlement: {carrier_row['OFFER_TO_SETTLEMENT_RATIO']:.2f}x" if pd.notna(carrier_row["OFFER_TO_SETTLEMENT_RATIO"]) else "")
            with c3:
                metric_card("AVG DAYS TO RESOLUTION",
                            f"{carrier_row['AVG_DAYS_TO_RESOLUTION']:.0f} mo" if pd.notna(carrier_row["AVG_DAYS_TO_RESOLUTION"]) else "N/A",
                            f"Avg recovery multiple: {carrier_row['AVG_RECOVERY_MULTIPLE']:.2f}x" if pd.notna(carrier_row["AVG_RECOVERY_MULTIPLE"]) else "")

            st.markdown(
                '<div class="tip-box">💡 Typical negotiation pattern — expect modest '
                'movement past the first offer.</div>',
                unsafe_allow_html=True,
            )

        st.markdown('<div class="section-label">NEGOTIATION INTELLIGENCE</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="info-box">This demo runs entirely on synthetic data generated by '
            '<code>generate_synthetic_data.py</code> — no real case or client information is used.</div>',
            unsafe_allow_html=True,
        )
