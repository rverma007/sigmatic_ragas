"""
dashboard.py — Sigmatic RAGAS Evaluation Dashboard
Run with: streamlit run dashboard.py
"""

import json
import os
import glob
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
from pathlib import Path

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title  = "Sigmatic · RAGAS Evaluation",
    page_icon   = "🧠",
    layout      = "wide",
    initial_sidebar_state = "expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700&family=DM+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

/* Dark sidebar */
[data-testid="stSidebar"] {
    background: #0d1117;
    border-right: 1px solid #21262d;
}
[data-testid="stSidebar"] * { color: #e6edf3 !important; }
[data-testid="stSidebar"] .stSelectbox label,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 { color: #58a6ff !important; }

/* Main background */
.main { background: #f6f8fa; }

/* Metric cards */
.metric-card {
    background: white;
    border-radius: 12px;
    padding: 24px;
    border: 1px solid #d0d7de;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    text-align: center;
    transition: transform 0.2s, box-shadow 0.2s;
}
.metric-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}
.metric-label {
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #57606a;
    margin-bottom: 8px;
}
.metric-score {
    font-size: 42px;
    font-weight: 700;
    line-height: 1;
    margin-bottom: 6px;
}
.metric-pct {
    font-size: 13px;
    color: #57606a;
    font-family: 'DM Mono', monospace;
}
.score-green  { color: #1a7f37; }
.score-yellow { color: #9a6700; }
.score-red    { color: #cf222e; }

/* Answer box */
.answer-box {
    background: white;
    border: 1px solid #d0d7de;
    border-left: 4px solid #0969da;
    border-radius: 8px;
    padding: 20px 24px;
    font-size: 15px;
    line-height: 1.7;
    color: #1f2328;
    font-family: 'DM Sans', sans-serif;
}

/* Section headers */
.section-header {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #57606a;
    margin-bottom: 16px;
    padding-bottom: 8px;
    border-bottom: 1px solid #d0d7de;
}

/* Header banner */
.header-banner {
    background: linear-gradient(135deg, #0d1117 0%, #161b22 50%, #1c2128 100%);
    border-radius: 12px;
    padding: 32px 36px;
    margin-bottom: 28px;
    border: 1px solid #30363d;
    position: relative;
    overflow: hidden;
}
.header-banner::before {
    content: '';
    position: absolute;
    top: -60px; right: -60px;
    width: 200px; height: 200px;
    background: radial-gradient(circle, rgba(88,166,255,0.12) 0%, transparent 70%);
    border-radius: 50%;
}
.header-title {
    font-size: 26px;
    font-weight: 700;
    color: #e6edf3;
    margin: 0 0 6px 0;
}
.header-sub {
    font-size: 14px;
    color: #8b949e;
    margin: 0;
}
.header-badge {
    display: inline-block;
    background: rgba(35,134,54,0.2);
    border: 1px solid rgba(35,134,54,0.4);
    color: #3fb950;
    font-size: 11px;
    font-weight: 600;
    padding: 3px 10px;
    border-radius: 20px;
    margin-top: 12px;
    letter-spacing: 0.05em;
}

/* Overall score ring section */
.overall-panel {
    background: #0d1117;
    border-radius: 12px;
    border: 1px solid #30363d;
    padding: 28px;
    text-align: center;
}
.overall-label {
    color: #8b949e;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-bottom: 4px;
}
.overall-score {
    font-size: 64px;
    font-weight: 700;
    color: #58a6ff;
    line-height: 1;
    font-family: 'DM Mono', monospace;
}
.overall-pct { color: #8b949e; font-size: 14px; margin-top: 4px; }

/* Info pill */
.info-pill {
    display: inline-block;
    background: #ddf4ff;
    border: 1px solid #54aeff;
    color: #0969da;
    border-radius: 20px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 500;
    margin: 3px;
}

/* History table */
.stDataFrame { border-radius: 8px; overflow: hidden; }

/* Hide streamlit branding */
#MainMenu { visibility: hidden; }
footer    { visibility: hidden; }
header    { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  DATA LOADING
# ══════════════════════════════════════════════════════════════════════════════

# Reports are stored in the reports/ sub-folder
REPORTS_DIR  = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_FILE = REPORTS_DIR / "ragas_history.json"

def load_report(path: str) -> dict | None:
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return None

def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text())
        except Exception:
            return []
    return []

def save_to_history(report: dict):
    history = load_history()
    # Avoid duplicates (same timestamp)
    existing_ts = {r.get("timestamp") for r in history}
    if report.get("timestamp") not in existing_ts:
        history.append(report)
        HISTORY_FILE.write_text(json.dumps(history, indent=2))

def score_color(score: float) -> str:
    if score >= 0.7:   return "score-green"
    if score >= 0.4:   return "score-yellow"
    return "score-red"

def score_icon(score: float) -> str:
    if score >= 0.7:   return "🟢"
    if score >= 0.4:   return "🟡"
    return "🔴"

def score_hex(score: float) -> str:
    if score >= 0.7:   return "#1a7f37"
    if score >= 0.4:   return "#9a6700"
    return "#cf222e"


METRIC_LABELS = {
    "faithfulness":      "Faithfulness",
    "answer_relevancy":  "Answer Relevancy",
    "context_recall":    "Context Recall",
    "context_precision": "Context Precision",
}

METRIC_DESC = {
    "faithfulness":      "Are all claims grounded in retrieved context? High = no hallucinations.",
    "answer_relevancy":  "Does the answer directly address the question? High = on-topic.",
    "context_recall":    "Does the context cover the ground truth? High = complete coverage.",
    "context_precision": "Is the context free of noise? High = clean, relevant retrieval.",
}


# ══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("## 🧠 Sigmatic RAGAS")
    st.markdown("---")

    st.markdown("### 📂 Load Report")
    report_files = glob.glob(str(REPORTS_DIR / "ragas_report*.json")) + [str(REPORTS_DIR / "ragas_report.json")]
    report_files = sorted(set(f for f in report_files if Path(f).exists()))

    if report_files:
        selected_file = st.selectbox("Select report file", report_files)
    else:
        selected_file = None

    uploaded = st.file_uploader("Or upload a JSON report", type="json")

    st.markdown("---")
    st.markdown("### ℹ️ About")
    st.markdown("""
    This dashboard visualises RAGAS evaluation results for the **Sigmatic Smart Assistance** AI.

    **Metrics scored:**
    - 🔵 Faithfulness
    - 🔵 Answer Relevancy
    - 🔵 Context Recall
    - 🔵 Context Precision

    **Score guide:**
    - 🟢 ≥ 0.70 · Good
    - 🟡 ≥ 0.40 · Needs work
    - 🔴 < 0.40 · Poor
    """)


# ══════════════════════════════════════════════════════════════════════════════
#  LOAD DATA
# ══════════════════════════════════════════════════════════════════════════════

report = None

if uploaded:
    try:
        report = json.load(uploaded)
        save_to_history(report)
        st.sidebar.success("✅ Report loaded from upload.")
    except Exception as e:
        st.sidebar.error(f"Could not parse file: {e}")
elif selected_file:
    report = load_report(selected_file)
    if report:
        save_to_history(report)

history = load_history()


# ══════════════════════════════════════════════════════════════════════════════
#  HEADER
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("""
<div class="header-banner">
    <div class="header-title">🧠 Sigmatic Smart Assistance · RAGAS Evaluation</div>
    <div class="header-sub">AI response quality evaluation powered by RAGAS + OpenAI GPT-4o</div>
    <div class="header-badge">✦ PRODUCTION DASHBOARD</div>
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  NO REPORT STATE
# ══════════════════════════════════════════════════════════════════════════════

if not report:
    st.info("👈 **No report loaded yet.** Run the evaluation script first, then select `ragas_report.json` from the sidebar.")

    st.markdown("### How to generate a report")
    st.code("""
# 1. Activate your virtual environment
.venv\\Scripts\\activate.bat

# 2. Set your OpenAI key
set OPENAI_API_KEY=sk-your-key-here

# 3. Run the evaluation
python sigmatic_ragas_eval.py

# 4. Come back here — reports/ragas_report.json will appear in the sidebar
    """, language="bash")
    st.stop()


# ══════════════════════════════════════════════════════════════════════════════
#  PARSE REPORT
# ══════════════════════════════════════════════════════════════════════════════

scores      = report.get("scores", {})
question    = report.get("question", "N/A")
answer      = report.get("answer",   "N/A")
ground_truth = report.get("ground_truth", "N/A")
average     = report.get("average",  0.0)
timestamp   = report.get("timestamp", "")

try:
    ts_fmt = datetime.fromisoformat(timestamp).strftime("%d %b %Y · %H:%M:%S")
except Exception:
    ts_fmt = timestamp


# ══════════════════════════════════════════════════════════════════════════════
#  TIMESTAMP + META ROW
# ══════════════════════════════════════════════════════════════════════════════

c1, c2, c3 = st.columns([2, 2, 1])
with c1:
    st.markdown(f'<span class="info-pill">🕐 {ts_fmt}</span>', unsafe_allow_html=True)
with c2:
    st.markdown(f'<span class="info-pill">❓ {question}</span>', unsafe_allow_html=True)
with c3:
    overall_icon = score_icon(average)
    st.markdown(f'<span class="info-pill">{overall_icon} Avg: {average:.2f}</span>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  OVERALL SCORE + RADAR CHART
# ══════════════════════════════════════════════════════════════════════════════

left, right = st.columns([1, 2])

with left:
    avg_pct   = average * 100
    avg_color = score_hex(average)
    st.markdown(f"""
    <div class="overall-panel">
        <div class="overall-label">Overall Score</div>
        <div class="overall-score" style="color:{avg_color};">{average:.2f}</div>
        <div class="overall-pct">{avg_pct:.1f}% · {score_icon(average)}</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Gauge chart
    fig_gauge = go.Figure(go.Indicator(
        mode  = "gauge+number",
        value = average * 100,
        number = {"suffix": "%", "font": {"size": 28, "family": "DM Mono"}},
        gauge = {
            "axis":  {"range": [0, 100], "tickwidth": 1, "tickcolor": "#8b949e"},
            "bar":   {"color": avg_color, "thickness": 0.25},
            "bgcolor": "#161b22",
            "bordercolor": "#30363d",
            "steps": [
                {"range": [0,  40],  "color": "#3d1515"},
                {"range": [40, 70],  "color": "#3d3015"},
                {"range": [70, 100], "color": "#153d1e"},
            ],
            "threshold": {
                "line":  {"color": "#58a6ff", "width": 3},
                "thickness": 0.8,
                "value": average * 100,
            },
        },
        title = {"text": "Quality Score", "font": {"color": "#8b949e", "size": 13}},
        domain = {"x": [0, 1], "y": [0, 1]},
    ))
    fig_gauge.update_layout(
        paper_bgcolor = "#0d1117",
        font_color    = "#e6edf3",
        height        = 220,
        margin        = dict(t=40, b=10, l=20, r=20),
    )
    st.plotly_chart(fig_gauge, use_container_width=True)

with right:
    # Radar chart
    metric_keys   = list(METRIC_LABELS.keys())
    metric_labels = [METRIC_LABELS[k] for k in metric_keys]
    metric_values = [scores.get(k, 0.0) for k in metric_keys]
    metric_values_closed = metric_values + [metric_values[0]]
    metric_labels_closed = metric_labels + [metric_labels[0]]

    fig_radar = go.Figure()
    fig_radar.add_trace(go.Scatterpolar(
        r           = metric_values_closed,
        theta       = metric_labels_closed,
        fill        = "toself",
        fillcolor   = "rgba(88,166,255,0.15)",
        line        = dict(color="#58a6ff", width=2),
        marker      = dict(size=7, color="#58a6ff"),
        name        = "Score",
    ))
    fig_radar.update_layout(
        polar = dict(
            bgcolor    = "#161b22",
            radialaxis = dict(
                visible  = True,
                range    = [0, 1],
                tickvals = [0.25, 0.5, 0.75, 1.0],
                ticktext = ["0.25", "0.50", "0.75", "1.00"],
                tickfont = dict(color="#8b949e", size=10),
                gridcolor = "#30363d",
                linecolor = "#30363d",
            ),
            angularaxis = dict(
                tickfont  = dict(color="#e6edf3", size=12),
                gridcolor = "#30363d",
                linecolor = "#30363d",
            ),
        ),
        paper_bgcolor = "#0d1117",
        font_color    = "#e6edf3",
        showlegend    = False,
        height        = 380,
        margin        = dict(t=30, b=30, l=60, r=60),
        title         = dict(text="RAGAS Metric Radar", font=dict(color="#8b949e", size=13), x=0.5),
    )
    st.plotly_chart(fig_radar, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
#  METRIC CARDS (4 columns)
# ══════════════════════════════════════════════════════════════════════════════

st.markdown('<div class="section-header">INDIVIDUAL METRIC SCORES</div>', unsafe_allow_html=True)

cols = st.columns(4)
for i, (key, label) in enumerate(METRIC_LABELS.items()):
    score = scores.get(key, 0.0)
    cls   = score_color(score)
    icon  = score_icon(score)
    desc  = METRIC_DESC[key]
    with cols[i]:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-score {cls}">{score:.2f}</div>
            <div class="metric-pct">{score*100:.1f}% &nbsp; {icon}</div>
            <hr style="border:none;border-top:1px solid #d0d7de;margin:12px 0;">
            <div style="font-size:11px;color:#57606a;line-height:1.5;">{desc}</div>
        </div>
        """, unsafe_allow_html=True)


st.markdown("<br>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  BAR CHART
# ══════════════════════════════════════════════════════════════════════════════

st.markdown('<div class="section-header">SCORE COMPARISON</div>', unsafe_allow_html=True)

bar_labels = [METRIC_LABELS[k] for k in metric_keys]
bar_values = [scores.get(k, 0.0) for k in metric_keys]
bar_colors = [score_hex(v) for v in bar_values]

fig_bar = go.Figure(go.Bar(
    x           = bar_labels,
    y           = bar_values,
    marker_color = bar_colors,
    text        = [f"{v:.2f}" for v in bar_values],
    textposition = "outside",
    textfont    = dict(size=13, family="DM Mono"),
))
fig_bar.add_hline(y=0.7, line_dash="dot", line_color="#1a7f37", annotation_text="Good threshold (0.70)", annotation_font_color="#1a7f37")
fig_bar.add_hline(y=0.4, line_dash="dot", line_color="#9a6700", annotation_text="Min threshold (0.40)",  annotation_font_color="#9a6700", annotation_position="bottom right")

fig_bar.update_layout(
    paper_bgcolor = "white",
    plot_bgcolor  = "#f6f8fa",
    yaxis         = dict(range=[0, 1.15], gridcolor="#d0d7de", tickformat=".2f", title="Score"),
    xaxis         = dict(gridcolor="#d0d7de"),
    font          = dict(family="DM Sans", color="#1f2328"),
    height        = 340,
    margin        = dict(t=20, b=20, l=60, r=20),
    showlegend    = False,
)
st.plotly_chart(fig_bar, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
#  QUESTION / ANSWER / GROUND TRUTH
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("<br>", unsafe_allow_html=True)
st.markdown('<div class="section-header">EVALUATION DETAILS</div>', unsafe_allow_html=True)

qa1, qa2 = st.columns(2)

with qa1:
    st.markdown("**❓ Question Asked**")
    st.markdown(f'<div class="answer-box" style="border-left-color:#0969da;">{question}</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("**📋 Ground Truth**")
    st.markdown(f'<div class="answer-box" style="border-left-color:#1a7f37;">{ground_truth}</div>', unsafe_allow_html=True)

with qa2:
    st.markdown("**🤖 AI Answer (Captured)**")
    st.markdown(f'<div class="answer-box" style="border-left-color:#8250df;">{answer}</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  HISTORICAL TREND
# ══════════════════════════════════════════════════════════════════════════════

if len(history) > 1:
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown('<div class="section-header">HISTORICAL TREND</div>', unsafe_allow_html=True)

    rows = []
    for r in history:
        try:
            ts = datetime.fromisoformat(r["timestamp"])
        except Exception:
            ts = None
        s = r.get("scores", {})
        rows.append({
            "Run":               r.get("timestamp", "")[:19].replace("T", " "),
            "Faithfulness":      s.get("faithfulness",      0),
            "Answer Relevancy":  s.get("answer_relevancy",  0),
            "Context Recall":    s.get("context_recall",    0),
            "Context Precision": s.get("context_precision", 0),
            "Average":           r.get("average", 0),
            "_ts":               ts,
        })

    df = pd.DataFrame(rows).sort_values("_ts")

    # Line chart
    fig_line = go.Figure()
    colors_line = {
        "Faithfulness":      "#58a6ff",
        "Answer Relevancy":  "#3fb950",
        "Context Recall":    "#f78166",
        "Context Precision": "#d2a8ff",
        "Average":           "#e3b341",
    }
    for col, color in colors_line.items():
        fig_line.add_trace(go.Scatter(
            x    = df["Run"],
            y    = df[col],
            name = col,
            mode = "lines+markers",
            line = dict(color=color, width=2),
            marker = dict(size=7),
        ))

    fig_line.add_hline(y=0.7, line_dash="dot", line_color="#1a7f37", opacity=0.5)
    fig_line.update_layout(
        paper_bgcolor = "white",
        plot_bgcolor  = "#f6f8fa",
        yaxis   = dict(range=[0, 1.05], gridcolor="#d0d7de", tickformat=".2f", title="Score"),
        xaxis   = dict(gridcolor="#d0d7de", title="Evaluation Run"),
        font    = dict(family="DM Sans", color="#1f2328"),
        height  = 380,
        legend  = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin  = dict(t=40, b=40, l=60, r=20),
        hovermode = "x unified",
    )
    st.plotly_chart(fig_line, use_container_width=True)

    # History table
    st.markdown("**All Evaluation Runs**")
    display_df = df.drop(columns=["_ts"]).set_index("Run")
    display_df = display_df.style.format("{:.3f}").background_gradient(
        cmap="RdYlGn", vmin=0, vmax=1
    )
    st.dataframe(display_df, use_container_width=True)

elif len(history) == 1:
    st.markdown("<br>", unsafe_allow_html=True)
    st.info("📈 Run the evaluation **more than once** to see historical trend charts here.")


# ══════════════════════════════════════════════════════════════════════════════
#  FOOTER
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown("""
<div style="text-align:center;color:#8b949e;font-size:12px;padding:20px;border-top:1px solid #d0d7de;">
    Sigmatic RAGAS Evaluation Dashboard &nbsp;·&nbsp; Powered by RAGAS + OpenAI GPT-4o
</div>
""", unsafe_allow_html=True)
