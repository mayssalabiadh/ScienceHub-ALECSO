"""
dashboard.py — ScienceHub ALECSO · Dashboard Analytique v10.1
════════════════════════════════════════════════════════════
Lancement : streamlit run agents/agent3_synthesis/dashboard.py
"""
from __future__ import annotations

# ══════════════════════════════════════════════════════════════════════════════
# IMPORTS STANDARD
# ══════════════════════════════════════════════════════════════════════════════
import base64
import sys  # ← Ajouté pour manipuler sys.path
import warnings
from datetime import datetime
from pathlib import Path
from typing import Optional

# ══════════════════════════════════════════════════════════════════════════════
# IMPORTS THIRD-PARTY
# ══════════════════════════════════════════════════════════════════════════════
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
# from sciencehub_agents.outputs.agent3.dashboard.dashboard import CONFIG_GEN, PDF_OUTPUT_DIR
# ✅ APRÈS — constantes définies localement
from pathlib import Path as _Path

# Répertoires de sortie (chemins absolus, fonctionnent en local et Docker)
_OUTPUTS_ROOT = _Path(__file__).resolve().parent.parent.parent / "outputs"
PDF_OUTPUT_DIR  = _OUTPUTS_ROOT / "agent3" / "pdf"
PPTX_OUTPUT_DIR = _OUTPUTS_ROOT / "agent3" / "pptx"
PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
PPTX_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Config génération (identique à ce que charge config_loader)
CONFIG_GEN = {
    "organization":       "ALECSO",
    "report_title":       "ScienceHub ALECSO — Rapport Analytique",
    "default_language":   "fr",
}
import streamlit as st 
from plotly.subplots import make_subplots

# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION STREAMLIT 
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="ScienceHub ALECSO",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded"
)
# ══════════════════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════════════
# GESTION DU PYTHON PATH 
# ══════════════════════════════════════════════════════════════════════════════
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent.parent  # Remonte à sciencehub_agents/
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ══════════════════════════════════════════════════════════════════════════════
# IMPORTS LOCAUX 
# ══════════════════════════════════════════════════════════════════════════════

# ── Agent 3 (Dashboard) ──────────────────────────────────────────────────────
from agents.agent3_synthesis.pdf_generator import PDFGenerator
from agents.agent3_synthesis.pptx_generator import PPTXGenerator
from agents.agent3_synthesis.translator import T, translate_label, auto_translate
from agents.agent3_synthesis.executive_summary import generate_insights_templates
from agents.agent3_synthesis.synthesis_engine import SynthesisEngine, load_data_from_db, load_metadata
from agents.agent3_synthesis.config_loader import load_agent3_config  
from agents.agent3_synthesis.styles import get_css

# ── Agent 4 (ChatBot RAG) ────────────────────────────────────────────────────
from agents.agent4_chatbot.chatbot_ui import render_chatbot

# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION WARNINGS
# ══════════════════════════════════════════════════════════════════════════════
warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
warnings.filterwarnings("ignore", category=UserWarning, module="streamlit")

# ══════════════════════════════════════════════════════════════════════════════
# PALETTE ALECSO
# ══════════════════════════════════════════════════════════════════════════════
GREEN_DARK  = "#0D4F3C"
GREEN_MID   = "#1A7A5E"
GREEN_LIGHT = "#2EAA84"
GREEN_BG    = "#EAF6F2"
GOLD        = "#C8A951"
GOLD_LIGHT  = "#E8CC7A"
BLACK       = "#0D1117"
DARK        = "#1C2833"
GRAY_DARK   = "#374151"
GRAY_MID    = "#6B7280"
GRAY_LIGHT  = "#E5E7EB"
WHITE       = "#FFFFFF"
AMBER       = "#B45309"
ORANGE      = "#C4620E"
PURPLE      = "#5C3A8C"
COUNTRY_COLORS = px.colors.qualitative.Set3 + px.colors.qualitative.Pastel1
CHART_SEQ = [GREEN_DARK, GREEN_MID, GREEN_LIGHT, GOLD, GOLD_LIGHT,
             GRAY_DARK, AMBER, ORANGE, PURPLE, "#2E86C1", "#1A5276"]

REGION_COLORS = {
    "International": GREEN_DARK, "Gulf": GOLD,
    "Maghreb": GREEN_MID, "Mashreq": ORANGE, "Levant": PURPLE,
}

# ══════════════════════════════════════════════════════════════════════════════
# LOGO + FIGURES AGENT 2
# ══════════════════════════════════════════════════════════════════════════════

def get_logo_b64() -> Optional[str]:
    """Retourne le logo en base64 ou None."""
    paths = [
        PROJECT_ROOT / "utils" / "assets" / "alecso_logo.png",
        PROJECT_ROOT / "utils" / "assets" / "alecso_logo.jpg",
        PROJECT_ROOT / "assets" / "alecso_logo.png",
        CURRENT_DIR.parent / "utils" / "assets" / "alecso_logo.png",
    ]
    for p in paths:
        if p.exists():
            try:
                return base64.b64encode(p.read_bytes()).decode()
            except Exception:
                continue
    return []

FIGURE_MAP = {
    "pub_year":          "publications_per_year",
    "topic_dist":        "topics_distribution",
    "temporal_overview": "temporal_trends_overview",
    "arabic_intl_trend": "arabic_vs_international_trend",
    "region_heatmap":    "topics_by_region",
    "citation_violin":   "citation_violin_region",
    "citation_gap":      "annual_citation_gap",
    "source_dist":       "source_distribution",
}

# ══════════════════════════════════════════════════════════════════════════════
# LAYOUT PLOTLY
# ══════════════════════════════════════════════════════════════════════════════

AXIS_STYLE = dict(
    gridcolor=GRAY_LIGHT, linecolor="#9CA3AF", linewidth=1,
    showgrid=True, zeroline=False,
    tickfont=dict(color=GRAY_DARK, size=11, family="'Nunito', Arial"),
    titlefont=dict(color=GRAY_DARK, size=12, family="'Nunito', Arial"),
    showline=True, mirror=False)


def _L(h: int = 380, ml: int = 60, mr: int = 24) -> dict:
    """Layout Plotly standard."""
    return dict(
        height=h, plot_bgcolor=WHITE, paper_bgcolor=WHITE,
        font=dict(family="'Nunito', 'Segoe UI', Arial", size=12, color=DARK),
        margin=dict(l=ml, r=mr, t=52, b=44),
        legend=dict(bgcolor="rgba(255,255,255,0.95)", bordercolor=GRAY_LIGHT,
                    borderwidth=1, font=dict(size=11, color=DARK)),
        hoverlabel=dict(bgcolor=WHITE, bordercolor=GREEN_DARK,
                        font=dict(size=12, color=DARK), namelength=-1),
        xaxis=AXIS_STYLE, yaxis=AXIS_STYLE,
        title_font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"),
        title_x=0, colorway=CHART_SEQ)


# ══════════════════════════════════════════════════════════════════════════════
# GRAPHIQUES
# ══════════════════════════════════════════════════════════════════════════════

def fig_pub_year(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby(["publication_year","is_arabic_focused"]).size().reset_index(name="n")
    by["lbl"] = by["is_arabic_focused"].map(
        {True: T("lbl_arabic",lang), False: T("lbl_intl",lang)})
    fig = px.bar(by, x="publication_year", y="n", color="lbl",
                 color_discrete_map={T("lbl_arabic",lang): GOLD, T("lbl_intl",lang): GREEN_DARK},
                 barmode="stack",
                 labels={"publication_year":T("lbl_year",lang),"n":T("lbl_total",lang),"lbl":""},
                 title=T("g_pub_year",lang))
    if 2020 in df["publication_year"].values:
        fig.add_vline(x=2020, line_dash="dash", line_color=AMBER, line_width=1.5,
                      annotation_text="COVID-19", annotation_font=dict(color=AMBER,size=10),
                      annotation_position="top right")
    fig.update_layout(**_L())
    fig.update_traces(hovertemplate="<b>%{x}</b><br>%{y:,}<extra>%{fullData.name}</extra>")
    return fig


def fig_pct_arabe(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby("publication_year").agg(
        total=("id","count"), arabic=("is_arabic_focused","sum")).reset_index()
    by["pct"] = (by["arabic"]/by["total"]*100).round(1)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=by["publication_year"], y=by["pct"],
        mode="lines+markers", line=dict(color=GREEN_MID, width=2.5),
        marker=dict(size=7, color=GREEN_MID, line=dict(color=WHITE,width=2)),
        fill="tozeroy", fillcolor="rgba(26,122,94,0.10)",
        hovertemplate="<b>%{x}</b> : %{y:.1f}%<extra></extra>"))
    fig.add_hline(y=50, line_dash="dot", line_color=GOLD, line_width=1.5,
                  annotation_text="50%", annotation_font=dict(color=GOLD,size=10),
                  annotation_position="bottom right")
    layout = _L(380)
    layout.update(
        title=dict(text=T("g_pct_ar",lang), font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial")),
        showlegend=False,
        yaxis=dict(**AXIS_STYLE, title=dict(text=T("lbl_pct",lang), font=dict(size=12, color=GRAY_DARK, family="'Nunito', 'Segoe UI', Arial"))),
        xaxis=dict(**AXIS_STYLE, title=dict(text=T("lbl_year",lang), font=dict(size=12, color=GRAY_DARK, family="'Nunito', 'Segoe UI', Arial")))
    )
    fig.update_layout(**layout)
    return fig


def fig_sources(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby("source").size().reset_index(name="n").sort_values("n", ascending=False)
    fig = go.Figure(go.Pie(
        labels=by["source"], values=by["n"], hole=0.35,
        marker=dict(colors=CHART_SEQ[:len(by)]),
        textinfo="percent+label", textfont=dict(size=10,color=DARK),
        hovertemplate="<b>%{label}</b><br>%{value:,} — %{percent}<extra></extra>"))
    fig.update_layout(title=T("g_sources",lang), height=380, paper_bgcolor=WHITE,
                      margin=dict(l=10,r=10,t=52,b=10),
                      title_font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"),
                      legend=dict(font=dict(size=10,color=DARK)))
    return fig


def fig_pillar(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby(["pillar","is_arabic_focused"]).size().reset_index(name="n")
    by["lbl"] = by["is_arabic_focused"].map({True:T("lbl_arabic",lang),False:T("lbl_intl",lang)})
    fig = px.bar(by, x="pillar", y="n", color="lbl",
                 color_discrete_map={T("lbl_arabic",lang):GOLD,T("lbl_intl",lang):GREEN_DARK},
                 barmode="group",
                 labels={"pillar":T("lbl_pillar",lang),"n":T("lbl_total",lang),"lbl":""},
                 title=T("g_pillar",lang))
    fig.update_layout(**_L(380))
    return fig


def fig_region_multi(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby("region").agg(total=("id","count"),
        avg_cit=("citations_count","mean"), arabic=("is_arabic_focused","sum")).reset_index()
    by["pct"] = (by["arabic"]/by["total"]*100).round(1)
    by = by.sort_values("total", ascending=True)
    colors = [REGION_COLORS.get(r, GREEN_MID) for r in by["region"]]
    by["region_label"] = by["region"].apply(lambda r: translate_label(r, lang))
    fig = make_subplots(rows=1, cols=3,
        subplot_titles=(T("lbl_total",lang),T("lbl_cit_moy",lang),T("lbl_pct",lang)),
        horizontal_spacing=0.08)
    for ci, xcol in enumerate(["total","avg_cit","pct"],1):
        fig.add_trace(go.Bar(y=by["region_label"], x=by[xcol], orientation="h",
            marker_color=colors, showlegend=False,
            hovertemplate="<b>%{y}</b>  %{x:,.1f}<extra></extra>"), row=1, col=ci)
    fig.update_layout(title=T("g_region",lang), height=320,
        plot_bgcolor=WHITE, paper_bgcolor=WHITE,
        font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"),
        margin=dict(l=90,r=24,t=60,b=30),
        title_font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"))
    for ax in fig.layout:
        if ax.startswith("xaxis") or ax.startswith("yaxis"):
            fig.update_layout(**{ax: dict(gridcolor=GRAY_LIGHT,zeroline=False,
                tickfont=dict(color=GRAY_DARK,size=10),showline=True,linecolor="#9CA3AF")})
    return fig


def fig_heatmap(df: pd.DataFrame, lang: str) -> go.Figure:
    pivot = df.groupby(["primary_topic","region"]).size().unstack(fill_value=0)
    pct = pivot.div(pivot.sum(axis=1),axis=0).mul(100).round(1)
    pct.index   = [translate_label(t, lang) for t in pct.index]
    pct.columns = [translate_label(r, lang) for r in pct.columns]
    pivot.index, pivot.columns = pct.index, pct.columns
    fig = go.Figure(go.Heatmap(
        z=pct.values, x=pct.columns.tolist(), y=pct.index.tolist(),
        colorscale=[[0,"#f0faf6"],[0.4,GREEN_BG],[0.7,GREEN_MID],[1.0,GREEN_DARK]],
        text=pivot.values, texttemplate="%{text}",
        textfont=dict(color=DARK,size=10),
        hovertemplate="<b>%{y}</b> × <b>%{x}</b><br>%{z:.1f}%<extra></extra>",
        colorbar=dict(title=dict(text="%",font=dict(color=DARK)),
                      tickfont=dict(color=DARK),thickness=14)))
    fig.update_layout(title=T("g_heatmap",lang),
        xaxis=dict(**AXIS_STYLE,title=dict(text=T("lbl_region",lang), font=dict(size=12, color=GRAY_DARK, family="'Nunito', 'Segoe UI', Arial"))),
        yaxis=dict(**AXIS_STYLE),
        height=420, plot_bgcolor=WHITE, paper_bgcolor=WHITE,
        font=dict(family="'Nunito',Arial",color=DARK),
        margin=dict(l=200,r=80,t=52,b=40),
        title_font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"))
    return fig


def fig_region_evo(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby(["publication_year","region"]).size().reset_index(name="n")
    by["region_label"] = by["region"].apply(lambda r: translate_label(r, lang))
    colors_map = {translate_label(k, lang): v for k, v in REGION_COLORS.items()}
    fig = px.line(by, x="publication_year", y="n", color="region_label",
        color_discrete_map=colors_map, markers=True,
        labels={"publication_year":T("lbl_year",lang),"n":T("lbl_total",lang),"region_label":T("lbl_region",lang)},
        title=T("g_region_evo",lang))
    fig.update_traces(line_width=2, marker_size=5)
    fig.update_layout(**_L(420))
    fig.update_layout(legend=dict(title=dict(text=T("lbl_region",lang), font=dict(size=12, color=GRAY_DARK, family="'Nunito', 'Segoe UI', Arial"))))
    return fig


def fig_topic_bubble(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby("primary_topic").agg(
        total=("id","count"), arabic=("is_arabic_focused","sum"),
        avg_cit=("citations_count","mean")).reset_index()
    by["pct"] = (by["arabic"]/by["total"]*100).round(1)
    by["label"] = by["primary_topic"].apply(lambda t: translate_label(t, lang))
    fig = px.scatter(by, x="avg_cit", y="pct", size="total", color="pct",
        text="label",
        color_continuous_scale=[[0,GREEN_DARK],[0.5,GREEN_LIGHT],[1,GOLD]],
        size_max=65,
        labels={"avg_cit":T("lbl_cit_moy",lang),"pct":T("lbl_pct",lang),"total":T("lbl_total",lang)},
        title=T("g_topic_bub",lang))
    fig.update_traces(textposition="top center", textfont=dict(size=9,color=DARK))
    fig.update_coloraxes(showscale=False)
    fig.update_layout(**_L(420))
    return fig


def fig_topic_bars(df: pd.DataFrame, lang: str):
    by = df.groupby("primary_topic").agg(
        total=("id","count"), arabic=("is_arabic_focused","sum")).reset_index()
    by["pct"] = (by["arabic"]/by["total"]*100).round(1)
    by["label"] = by["primary_topic"].apply(lambda t: translate_label(t, lang))
    f1 = px.bar(by.sort_values("total",ascending=True), y="label", x="total",
        orientation="h", color="total",
        color_continuous_scale=[[0,GREEN_BG],[1,GREEN_DARK]],
        labels={"label":"","total":T("lbl_total",lang)}, title=T("g_topic_vol",lang))
    f1.update_coloraxes(showscale=False); f1.update_layout(**_L(380,ml=185))
    f2 = px.bar(by.sort_values("pct",ascending=True), y="label", x="pct",
        orientation="h", color="pct",
        color_continuous_scale=[[0,GREEN_DARK],[0.5,GREEN_LIGHT],[1,GOLD]],
        labels={"label":"","pct":T("lbl_pct",lang)}, title=T("g_topic_pct",lang))
    f2.add_vline(x=50, line_dash="dot", line_color=GOLD, line_width=1.5,
                 annotation_text="50%", annotation_font=dict(color=GOLD,size=10))
    f2.update_coloraxes(showscale=False); f2.update_layout(**_L(380,ml=185))
    return f1, f2


def fig_topic_evo(df: pd.DataFrame, lang: str) -> go.Figure:
    top_n = min(6, df["primary_topic"].nunique())
    top_t = df["primary_topic"].value_counts().head(top_n).index.tolist()
    by = (df[df["primary_topic"].isin(top_t)]
          .groupby(["publication_year","primary_topic"]).size().reset_index(name="n"))
    by["label"] = by["primary_topic"].apply(lambda t: translate_label(t, lang))
    fig = px.area(by, x="publication_year", y="n", color="label",
        color_discrete_sequence=CHART_SEQ,
        labels={"publication_year":T("lbl_year",lang),"n":T("lbl_total",lang),"label":T("lbl_topic",lang)},
        title=T("g_topic_evo",lang))
    fig.update_layout(**_L(380))
    fig.update_layout(legend=dict(title=dict(text=T("lbl_topic",lang), font=dict(size=12, color=GRAY_DARK, family="'Nunito', 'Segoe UI', Arial")), font=dict(size=11, color=GRAY_DARK)))
    return fig


def fig_cit_gap(df: pd.DataFrame, lang: str) -> go.Figure:
    by = df.groupby(["publication_year","is_arabic_focused"]).agg(
        med=("citations_count","median")).reset_index()
    by["lbl"] = by["is_arabic_focused"].map({True:T("lbl_arabic",lang),False:T("lbl_intl",lang)})
    fig = px.line(by, x="publication_year", y="med", color="lbl",
        color_discrete_map={T("lbl_arabic",lang):GOLD,T("lbl_intl",lang):GREEN_DARK},
        markers=True,
        labels={"publication_year":T("lbl_year",lang),"med":T("lbl_cit_med",lang),"lbl":""},
        title=T("g_cit_gap",lang))
    fig.update_traces(line_width=2.5, marker_size=6)
    fig.update_layout(**_L(380))
    return fig


def fig_cit_box(df: pd.DataFrame, lang: str) -> go.Figure:
    p99 = df["citations_count"].quantile(0.99)
    df2 = df[df["citations_count"] <= p99].copy()
    df2["lbl"] = df2["is_arabic_focused"].map({True:T("lbl_arabic",lang),False:T("lbl_intl",lang)})
    df2["t_label"] = df2["primary_topic"].apply(lambda t: translate_label(t, lang))
    order = (df2.groupby("t_label")["citations_count"].median()
             .sort_values(ascending=False).index.tolist())
    fig = px.box(df2, x="t_label", y="citations_count", color="lbl",
        color_discrete_map={T("lbl_arabic",lang):GOLD,T("lbl_intl",lang):GREEN_DARK},
        points=False,
        labels={"t_label":"","citations_count":"Citations","lbl":""},
        title=T("g_cit_box",lang), category_orders={"t_label":order})
    fig.update_layout(**_L(400)); fig.update_xaxes(tickangle=25)
    return fig


def fig_cit_hist(df: pd.DataFrame, lang: str) -> go.Figure:
    cited = df[df["citations_count"] > 0]["citations_count"]
    if cited.empty: return go.Figure()
    cap=cited.quantile(0.99); med=cited.median(); mean=cited.mean()
    zero_p=(df["citations_count"]==0).mean()*100
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=cited.clip(upper=cap), nbinsx=55,
        marker=dict(color=GREEN_MID,opacity=0.82,line=dict(color=WHITE,width=0.3)),
        hovertemplate="Citations ≈ %{x:.0f}<br>Fréq: %{y}<extra></extra>"))
    for val,lbl,col in [(med,f"Méd.({med:.0f})",GOLD),(mean,f"Moy.({mean:.0f})",AMBER)]:
        fig.add_vline(x=val, line_dash="dash", line_color=col, line_width=1.8,
                      annotation_text=lbl, annotation_font=dict(color=col,size=10),
                      annotation_position="top right")
    layout=_L(380); layout.update(showlegend=False,
        xaxis=dict(**AXIS_STYLE, title=dict(text="Citations", font=dict(size=12, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"))),
        yaxis=dict(**AXIS_STYLE, title=dict(text="Fréquence", font=dict(size=12, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial"))),
        title=dict(text=T("g_cit_hist",lang)+f"  —  {zero_p:.0f}% zéro exclus", font=dict(size=14, color=GREEN_DARK, family="'Nunito', 'Segoe UI', Arial")))
    fig.update_layout(**layout)
    return fig

def fig_country_heatmap(df: pd.DataFrame, lang: str, top_n: int = 15) -> go.Figure:
    """Heatmap : % des articles par thématique × pays (top N pays)"""
    
    # ✅ Gérer le cas où country_affiliations est une liste (ARRAY PostgreSQL)
    def _explode_countries(row):
        countries = row.get("country_affiliations")
        if isinstance(countries, list):
            return [c.strip() for c in countries if c and c.strip()]
        elif isinstance(countries, str) and countries.strip():
            return [countries.strip()]
        return []
    
    # Créer un DataFrame "déplié" : 1 ligne par (article, pays)
    exploded = []
    for _, row in df.iterrows():
        for country in _explode_countries(row):
            exploded.append({
                "primary_topic": row["primary_topic"],
                "country": country
            })
    
    if not exploded:
        # Fallback : heatmap vide avec message
        fig = go.Figure()
        fig.add_annotation(text="⚠️ Aucune donnée pays disponible", showarrow=False)
        fig.update_layout(height=300)
        return fig
    
    df_exploded = pd.DataFrame(exploded)
    
    # Top N pays
    top_countries = df_exploded["country"].value_counts().head(top_n).index.tolist()
    df_filtered = df_exploded[df_exploded["country"].isin(top_countries)]
    
    # Pivot : thématique × pays → % d'articles
    pivot = df_filtered.groupby(["primary_topic", "country"]).size().unstack(fill_value=0)
    pct = pivot.div(pivot.sum(axis=1), axis=0).mul(100).round(1)
    
    # Traduire les labels
    pct.index = [translate_label(t, lang) for t in pct.index]
    pct.columns = [translate_label(c, lang) for c in pct.columns]
    pivot.index, pivot.columns = pct.index, pct.columns
    
    fig = go.Figure(go.Heatmap(
        z=pct.values, x=pct.columns.tolist(), y=pct.index.tolist(),
        colorscale=[[0, "#f0faf6"], [0.4, GREEN_BG], [0.7, GREEN_MID], [1.0, GREEN_DARK]],
        text=pivot.values, texttemplate="%{text}",
        textfont=dict(color=DARK, size=9),
        hovertemplate="<b>%{y}</b> × <b>%{x}</b><br>%{z:.1f}%<extra></extra>",
        colorbar=dict(title=dict(text="%", font=dict(color=DARK)),
                      tickfont=dict(color=DARK), thickness=14)))
    
    fig.update_layout(
        title=T("g_country_heatmap", lang) if lang != "fr" else "Répartition thématique par pays",
        xaxis=dict(**AXIS_STYLE, title=dict(text=T("lbl_country", lang), font=dict(size=11, color=GRAY_DARK))),
        yaxis=dict(**AXIS_STYLE),
        height=450, plot_bgcolor=WHITE, paper_bgcolor=WHITE,
        font=dict(family="'Nunito', Arial", color=DARK),
        margin=dict(l=180, r=60, t=52, b=40),
        title_font=dict(size=14, color=GREEN_DARK))
    return fig


def fig_country_evo(df: pd.DataFrame, lang: str, top_n: int = 8) -> go.Figure:
    """Line chart : évolution du nombre d'articles par pays (top N)"""
    
    def _explode_countries(row):
        countries = row.get("country_affiliations")
        if isinstance(countries, list):
            return [c.strip() for c in countries if c and c.strip()]
        elif isinstance(countries, str) and countries.strip():
            return [countries.strip()]
        return []
    
    exploded = []
    for _, row in df.iterrows():
        for country in _explode_countries(row):
            exploded.append({
                "publication_year": row["publication_year"],
                "country": country
            })
    
    if not exploded:
        fig = go.Figure()
        fig.add_annotation(text="⚠️ Aucune donnée pays disponible", showarrow=False)
        fig.update_layout(height=300)
        return fig
    
    df_exploded = pd.DataFrame(exploded)
    
    # Top N pays
    top_countries = df_exploded["country"].value_counts().head(top_n).index.tolist()
    df_filtered = df_exploded[df_exploded["country"].isin(top_countries)]
    
    # Agrégation par année × pays
    by = df_filtered.groupby(["publication_year", "country"]).size().reset_index(name="n")
    by["country_label"] = by["country"].apply(lambda c: translate_label(c, lang))
    
    # Couleurs dynamiques
    colors_map = {translate_label(c, lang): COUNTRY_COLORS[i % len(COUNTRY_COLORS)] 
                  for i, c in enumerate(top_countries)}
    
    fig = px.line(by, x="publication_year", y="n", color="country_label",
                  color_discrete_map=colors_map, markers=True,
                  labels={"publication_year": T("lbl_year", lang), "n": T("lbl_total", lang), "country_label": T("lbl_country", lang)},
                  title=T("g_country_evo", lang) if lang != "fr" else "Évolution des publications par pays")
    
    fig.update_traces(line_width=2, marker_size=4)
    
    fig.update_layout(**_L(400))  
    fig.update_layout(

        legend=dict(
            title=dict(
                text=T("lbl_country", lang),  
                font=dict(size=10, color=GREEN_DARK) 
            ), 
            font=dict(size=9, color=GRAY_DARK), 
            orientation="h",        
            yanchor="top", 
            y=-0.2,                    
            xanchor="center",          
            x=0.5,
        ),
        margin=dict(l=60, r=24, t=52, b=80),  
        height=420  
    )
    return fig

# ══════════════════════════════════════════════════════════════════════════════
# GLOSSAIRE DYNAMIQUE
# ══════════════════════════════════════════════════════════════════════════════

def build_glossary(df: pd.DataFrame, lang: str) -> pd.DataFrame:
    total=len(df); arabic=int(df["is_arabic_focused"].sum()) if total>0 else 0
    pct_ar=arabic/total*100 if total>0 else 0
    avg_cit=df["citations_count"].mean() if total>0 else 0
    med_cit=df["citations_count"].median() if total>0 else 0
    zero_p=(df["citations_count"]==0).mean()*100 if total>0 else 0
    avg_aut=df["num_authors"].mean() if total>0 else 0
    intl_c=df[~df["is_arabic_focused"]]["citations_count"].mean() if (total-arabic)>0 else 0
    ar_c=df[df["is_arabic_focused"]]["citations_count"].mean() if arabic>0 else 0
    ratio=intl_c/ar_c if ar_c>0 else 0
    yrs=sorted(df["publication_year"].unique()); yr_range=f"{yrs[0]}–{yrs[-1]}" if yrs else "N/A"
    n_sources=df["source"].nunique() if total>0 else 0
    n_topics=df["primary_topic"].nunique() if total>0 else 0

    rows_fr = [
        ("R² (R carré)","Statistiques","Coefficient de détermination. Proportion de variance expliquée par la régression. 0 = aucune explication, 1 = parfait.","0,435 (OLS log-citations)"),
        ("p-value","Statistiques","Probabilité d'observer les données sous l'hypothèse nulle. p < 0,05 = résultat significatif.",f"< 0,001 (comparaison citations)"),
        ("Mann-Whitney U","Statistiques","Test non-paramétrique comparant deux groupes sans hypothèse de normalité.","Utilisé pour citations et auteurs"),
        ("Cliff's delta (δ)","Statistiques","Taille d'effet non-paramétrique. 0.11 petit, 0.28 moyen, 0.43 grand.",f"δ = −0,170 (citations) · δ = −0,211 (auteurs)"),
        ("Shapiro-Wilk","Statistiques","Test de normalité. p < 0,05 → distribution non-normale → test non-paramétrique requis.","Non-normalité confirmée"),
        ("AIC","Statistiques","Critère d'Information d'Akaike. Mesure qualité du modèle en pénalisant la complexité.","65 024,2 (modèle OLS retenu)"),
        ("Silhouette Score","Statistiques","Cohésion des clusters (−1 à 1). > 0,5 = bons clusters.","0,048 → corpus homogène"),
        ("IQR","Statistiques","Écart interquartile Q75−Q25. Mesure de dispersion robuste aux valeurs extrêmes.","Détection outliers citations"),
        ("LLM","NLP / IA","Large Language Model : modèle de langage de grande taille (GPT, BERT, Llama).",f"{df[df['primary_topic']=='Large Language Models'].shape[0]:,} articles"),
        ("NER","NLP / IA","Named Entity Recognition : extraction automatique d'entités (personnes, orgs, lieux).",f"{df[df['primary_topic']=='Named Entity Recognition'].shape[0]:,} articles"),
        ("NLP","NLP / IA","Natural Language Processing : traitement automatique du langage naturel.","Domaine central du corpus"),
        ("RAG","NLP / IA","Retrieval-Augmented Generation : combine recherche documentaire et génération de texte.","Pipeline Agent 4"),
        ("TF-IDF","NLP / IA","Term Frequency-Inverse Document Frequency : pondération des termes dans un corpus.","Caractérisation des clusters"),
        ("DBSCAN","NLP / IA","Clustering basé sur la densité. Ne nécessite pas de spécifier K.","Fallback (silhouette < 0,3)"),
        ("K-Means","NLP / IA","Clustering en K groupes minimisant la variance intra-cluster.","K optimal = 2 sur le corpus"),
        ("OLS","NLP / IA","Ordinary Least Squares : méthode des moindres carrés pour régressions linéaires.","R² = 0,435 sur log(citations)"),
        ("Citations moyennes","Indicateurs corpus","Nombre moyen de citations/article. Indicateur d'impact scientifique.",f"{avg_cit:,.1f} cit./article"),
        ("Médiane citations","Indicateurs corpus","Valeur centrale. Plus robuste que la moyenne, insensible aux extrêmes.",f"{med_cit:.0f} cit./article"),
        ("% Arabophone","Indicateurs corpus","Part des publications focalisées sur la recherche arabe.",f"{pct_ar:.1f}% ({arabic:,} articles)"),
        ("Articles sans citation","Indicateurs corpus","Proportion d'articles sans aucune citation. Problème de visibilité.",f"{zero_p:.0f}%"),
        ("Auteurs/article","Indicateurs corpus","Nombre moyen d'auteurs. Indicateur indirect de collaboration.",f"{avg_aut:.2f}"),
        ("Écart citations","Indicateurs corpus","Ratio citations intl/arabe. Mesure le gap de visibilité.",f"{ratio:.1f}× (intl {intl_c:,.0f} vs arabe {ar_c:,.0f})"),
        ("ALECSO","Sigles & institutions","Arab League Educational, Cultural and Scientific Organization. Fondée 1970, Tunis.","Commanditaire ScienceHub"),
        ("QCRI","Sigles & institutions","Qatar Computing Research Institute. Principal producteur NLP arabophone.","Leader corpus Gulf"),
        ("KAUST","Sigles & institutions","King Abdullah University of Science and Technology. Université saoudienne avancée.","Top institution Sciences"),
        ("arXiv","Sigles & institutions","Serveur de pré-publications ouvertes (Cornell University).",f"{df[df['source']=='arXiv'].shape[0]:,} articles ({df[df['source']=='arXiv'].shape[0]/max(total,1)*100:.1f}%)"),
        ("Scopus","Sigles & institutions","Base bibliographique Elsevier. Référence indexation et h-index.","Cible prioritaire"),
        ("WoS","Sigles & institutions","Web of Science : base Clarivate. Standard métriques d'impact.","Cible prioritaire"),
        ("ACL","Sigles & institutions","Association for Computational Linguistics. Principale conf. NLP.",f"{df[df['source']=='ACL Anthology'].shape[0]:,} articles"),
        ("ScienceHub","Sigles & institutions","Système multi-agents ALECSO pour l'analyse du corpus scientifique arabophone.",f"{total:,} articles · {yr_range} · {n_sources} sources · {n_topics} thématiques"),
    ]

    if lang == "fr":
        rows = rows_fr
        cols = ["Terme", "Catégorie", "Définition", "Valeur corpus"]
    else:
        rows = []
        for term, cat, defn, val in rows_fr:
            rows.append((auto_translate(term, lang), auto_translate(cat, lang), auto_translate(defn, lang), val))
        cols = ["Term", "Category", "Definition", "Corpus value"] if lang == "en" else ["المصطلح", "الفئة", "التعريف", "قيمة المجموعة"]

    return pd.DataFrame(rows, columns=cols)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS UI
# ══════════════════════════════════════════════════════════════════════════════

def render_kpi(col, val, lbl, delta, color):
    col.markdown(
        f'<div class="kpi-card" style="border-top-color:{color}">'
        f'<div class="kpi-val" style="color:{color}">{val}</div>'
        f'<div class="kpi-lbl">{lbl}</div><div class="kpi-delta">{delta}</div></div>',
        unsafe_allow_html=True)


def insight(kind, title, body):
    css={"warn":"ins-warn","ok":"ins-ok","info":"ins-info"}.get(kind,"ins-info")
    st.markdown(f'<div class="{css}"><span class="ins-title">{title}</span>{body}</div>',
                unsafe_allow_html=True)


def section_title(txt):
    st.markdown(f'<div class="sec-title">{txt}</div>', unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# APPLICATION PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════

def main():
    st.markdown(get_css(), unsafe_allow_html=True)

    # ── Langue ───────────────────────────────────────────────────────────────
    _, lc = st.columns([10, 1])
    with lc:
        lang_opt = st.selectbox("Langue", ["🇫🇷 FR","🇬🇧 EN","🇸🇦 AR"],
                            label_visibility="collapsed", key="lang_sel")
    lang = {"🇫🇷 FR":"fr","🇬🇧 EN":"en","🇸🇦 AR":"ar"}[lang_opt]

    # ── Méta-données dynamiques ─────────────────────────────────────────────
    meta = load_metadata()
    if not meta:
        st.markdown(f"""
        <div class="error-box">
            <div class="err-title">🔌 Base de données inaccessible</div>
            <p>{T('db_error', lang)}</p>
        </div>""", unsafe_allow_html=True)
        st.stop()

    yr_min_db = int(meta.get("year_min") or 2016)
    yr_max_db = int(meta.get("year_max") or 2026)

    # Sécurité anti crash Streamlit slider
    if yr_min_db >= yr_max_db:
        yr_slider_min = yr_min_db - 1
        yr_slider_max = yr_max_db + 1
        yr_default_val = (yr_min_db, yr_max_db)
    else:
        yr_slider_min = yr_min_db
        yr_slider_max = yr_max_db
        yr_default_val = (yr_min_db, yr_max_db)

    total_db = int(meta.get("total") or 0)
    pillars_db = meta.get("pillars") or []
    regions_db = meta.get("regions") or []
    topics_db = meta.get("topics") or []

    # ── Header ───────────────────────────────────────────────────────────────
    logo_b64 = get_logo_b64()
    logo_html = f'<img src="data:image/png;base64,{logo_b64}" alt="ALECSO">' if logo_b64 else '<span class="al-logo-icon">🔬</span>'
    st.markdown(f"""
    <div class="al-header">
        <div class="al-logo-wrap">{logo_html}</div>
        <div class="al-text">
            <div class="al-title">{T('app_title',lang)}</div>
            <div class="al-sub">{T('app_sub',lang)} · {total_db:,} articles · {yr_min_db}–{yr_max_db}</div>
        </div>
        <div class="al-badge">v10 · {datetime.now().strftime('%d/%m/%Y')}</div>
    </div>""", unsafe_allow_html=True)

    # ════════════════════════════════════════════════════════════════════════
    # SIDEBAR
    # ════════════════════════════════════════════════════════════════════════
    with st.sidebar:
        sb_logo = f'<img src="data:image/png;base64,{logo_b64}" alt="logo">' if logo_b64 else "🔬"
        st.markdown(f"""
        <div class="sb-topbanner">
          <div class="sb-logo-row">
            <div class="sb-logo-wrap">{sb_logo}</div>
            <div><div class="sb-org">ScienceHub ALECSO</div>
              <div class="sb-ver">v10 · {datetime.now().strftime('%d/%m/%Y')}</div></div>
          </div>
        </div><div class="sb-filter-area">""", unsafe_allow_html=True)

        st.markdown(f'<div class="sb-sec">⚙ {T("sec_filters",lang)}</div>', unsafe_allow_html=True)

        year_range = st.slider(f"📅 {T('period', lang)}",min_value=yr_slider_min,max_value=yr_slider_max,
            value=yr_default_val,
            step=1,
            key="yr_slider"
        )

        pillar_disp = {T("all",lang): "all"}
        for p in pillars_db:
            label = translate_label(p, lang) if lang != "fr" else p
            pillar_disp[label] = p.lower()
        sel_pil = st.multiselect(T("pillar",lang), list(pillar_disp.keys()), default=[T("all",lang)], key="pil_sel")
        pillars_val = ("all",) if (not sel_pil or T("all",lang) in sel_pil) else tuple(pillar_disp[p] for p in sel_pil if p in pillar_disp)

        region_disp = {T("all",lang): "all"}
        for r in regions_db:
            label = translate_label(r, lang) if lang != "fr" else r
            region_disp[label] = r
        sel_reg = st.multiselect(T("region_f",lang), list(region_disp.keys()), default=[T("all",lang)], key="reg_sel")
        regions_val = ("all",) if (not sel_reg or T("all",lang) in sel_reg) else tuple(region_disp[r] for r in sel_reg if r in region_disp)

        topic_disp = {T("all",lang): "__all__"}
        for t in topics_db:
            label = translate_label(t, lang) if lang != "fr" else t
            topic_disp[label] = t
        sel_top = st.multiselect(T("topic_f",lang), list(topic_disp.keys()), default=[T("all",lang)], key="top_sel")
        raw_tops = [topic_disp[t] for t in sel_top if t in topic_disp]
        topics_val = ("all",) if (not raw_tops or "__all__" in raw_tops) else tuple(raw_tops)

        corpus_map = {T("both",lang):"all", T("arabic_only",lang):"arabic", T("intl_only",lang):"intl"}
        sel_corp = st.radio(T("corpus_type",lang), list(corpus_map.keys()), key="corp_sel", horizontal=False)
        corpus_val = corpus_map[sel_corp]

        n_active = sum([year_range!=(yr_min_db,yr_max_db), pillars_val!=("all",), regions_val!=("all",),
                        topics_val!=("all",), corpus_val!="all"])
        if n_active:
            st.markdown(f'<div style="background:rgba(200,169,81,0.12);border-radius:6px;'
                        f'padding:4px 8px;font-size:10.5px;color:{GOLD};font-weight:700;'
                        f'margin-top:4px">● {n_active} {T("active_filters",lang)}</div>', unsafe_allow_html=True)

        if st.button(T("reset",lang), use_container_width=True, key="btn_reset"): st.rerun()

        st.markdown(f'<div class="sb-sec" style="margin-top:14px">📥 {T("sec_export",lang)}</div>', unsafe_allow_html=True)
        exp_opt = st.radio(T("export_lang",lang), ["🇫🇷 FR","🇬🇧 EN","🇸🇦 AR"], horizontal=True, key="exp_lang")
        el = {"🇫🇷 FR":"fr","🇬🇧 EN":"en","🇸🇦 AR":"ar"}[exp_opt]
        gen_pdf  = st.button(T("btn_pdf",lang),  use_container_width=True, key="btn_pdf")
        gen_pptx = st.button(T("btn_pptx",lang), use_container_width=True, key="btn_pptx")
        st.markdown("</div>", unsafe_allow_html=True)

        # ── Boutons Rapports avancés ─────────────────────────────────────
        st.markdown(f'<div class="sb-sec" style="margin-top:14px">{T("sec_advanced",lang)}</div>', unsafe_allow_html=True)
        
        # On capture le clic (True/False)
        gen_summary_btn  = st.button(T("btn_summary_label", lang), use_container_width=True, key="btn_summary")
        gen_regional_btn = st.button(T("btn_regional_label", lang), use_container_width=True, key="btn_regional")

    # ════════════════════════════════════════════════════════════════════════
    # DONNÉES
    # ════════════════════════════════════════════════════════════════════════
    with st.spinner(T("generating",lang)):
        df = load_data_from_db(year_range[0], year_range[1], pillars_val, regions_val, topics_val, corpus_val)

    if df.empty:
        st.markdown(f'<div class="no-data">{T("no_data",lang)}</div>', unsafe_allow_html=True)
        return

    stats = generate_insights_templates(df, lang)

    # PDF / PPTX
    if gen_pdf:
        with st.spinner(T("generating",lang)):
            try:
                pdf_gen = PDFGenerator(
                    config={
                        "generation": {
                            "organization": CONFIG_GEN.get("organization", "ALECSO"),
                            "report_title": CONFIG_GEN.get("report_title", "ScienceHub Report"),
                            "default_language": CONFIG_GEN.get("default_language", "fr"),
                        }
                    },
                    output_dir=PDF_OUTPUT_DIR,
                    translator=None
                )
                pdf_path = pdf_gen.generate(df=df, stats=generate_insights_templates(df, el),
                                           filters_txt=f"{year_range[0]}–{year_range[1]}", language=el,
                                           narrative_text="")
                pdf_b = pdf_path.read_bytes()
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                with st.sidebar:
                    st.download_button(T("dl_pdf",lang), data=pdf_b, file_name=f"rapport_alecso_{el}_{ts}.pdf",
                                      mime="application/pdf", use_container_width=True, key=f"dl_pdf_{ts}")
                    st.success(T("pdf_ready",lang))
            except Exception as e:
                st.sidebar.error(f"{T('pdf_error',lang)} : {e}")

    if gen_pptx:
        with st.spinner(T("generating",lang)):
            try:
                pptx_gen = PPTXGenerator(
                    config={
                        "generation": {
                            "organization": CONFIG_GEN.get("organization", "ALECSO"),
                            "report_title": CONFIG_GEN.get("report_title", "ScienceHub Presentation"),
                            "default_language": CONFIG_GEN.get("default_language", "fr"),
                        }
                    },
                    output_dir=PPTX_OUTPUT_DIR,
                    translator=None
                )
                pptx_path = pptx_gen.generate(df=df, stats=generate_insights_templates(df, el),
                                             filters_txt=f"{year_range[0]}–{year_range[1]}", language=el)
                pp_b = pptx_path.read_bytes()
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                with st.sidebar:
                    st.download_button(T("dl_pptx",lang), data=pp_b,
                                      file_name=f"presentation_alecso_{el}_{ts}.pptx",
                                      mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                                      use_container_width=True, key=f"dl_pptx_{ts}")
                    st.success(T("pptx_ready",lang))
            except Exception as e:
                st.sidebar.error(f"Erreur PPTX : {e}")
    
    # ════════════════════════════════════════════════════════════════════════
    # GÉNÉRATION RAPPORTS AVANCÉS 
    # ════════════════════════════════════════════════════════════════════════
    
    # ── Résumé Exécutif ─────────────────────────────────────────────────────
    if gen_summary_btn:
        with st.spinner("Génération du résumé exécutif..."):
            try:
                from agents.agent3_synthesis.synthesis_engine import SynthesisEngine
                from agents.agent3_synthesis.config_loader import load_agent3_config

                config = load_agent3_config()
                engine = SynthesisEngine(config)
                
                summary_path = engine.generate_executive_summary(
                    df=df, language=el, include_narrative=False,
                    filename=f"exec_summary_{el}_{datetime.now().strftime('%Y%m%d')}"
                )
                
                if summary_path and summary_path.exists():
                    st.sidebar.download_button(
                        "📥 Télécharger", data=summary_path.read_bytes(),
                        file_name=summary_path.name, mime="application/pdf",
                        use_container_width=True, key=f"dl_sum_{datetime.now().timestamp()}"
                    )
                    st.sidebar.success("✅ Résumé prêt !")
                else:
                    st.sidebar.warning("⚠️ Résumé non généré")
            except Exception as e:
                st.sidebar.error(f"❌ Erreur résumé : {e}")

    # ── Fiches Régionales ───────────────────────────────────────────────────
    if gen_regional_btn:
        with st.spinner("Génération des fiches régionales..."):
            try:
                from agents.agent3_synthesis.synthesis_engine import SynthesisEngine
                from agents.agent3_synthesis.config_loader import load_agent3_config
                import zipfile
                from io import BytesIO

                config = load_agent3_config()
                engine = SynthesisEngine(config)
                regional_paths = engine.generate_regional_profiles(df=df, language=el)
                
                if regional_paths:
                    zip_buffer = BytesIO()
                    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                        for p in regional_paths:
                            if p.exists(): zf.write(p, arcname=p.name)
                    
                    st.sidebar.download_button(
                        "📥 Télécharger (ZIP)", data=zip_buffer.getvalue(),
                        file_name=f"fiches_regionales_{el}_{datetime.now().strftime('%Y%m%d')}.zip",
                        mime="application/zip", use_container_width=True,
                        key=f"dl_reg_{datetime.now().timestamp()}"
                    )
                    st.sidebar.success(f"✅ {len(regional_paths)} fiches prêtes !")
                else:
                    st.sidebar.warning("⚠️ Aucune fiche générée")
            except Exception as e:
                st.sidebar.error(f"❌ Erreur fiches : {e}")

    # ════════════════════════════════════════════════════════════════════════
    # KPIs
    # ════════════════════════════════════════════════════════════════════════
    cols = st.columns(6)
    render_kpi(cols[0], f"{stats['total']:,}", T("kpi_total",lang), f"/{total_db:,}", GREEN_DARK)
    render_kpi(cols[1], f"{stats['arabic']:,}", T("kpi_arabic",lang), f"{stats['pct_ar']:.1f}%", GOLD)
    render_kpi(cols[2], f"{stats['total']-stats['arabic']:,}", T("kpi_intl",lang), f"{100-stats['pct_ar']:.1f}%", GREEN_MID)
    render_kpi(cols[3], f"{stats['avg_cit']:,.0f}", T("kpi_cit",lang), f"méd.{stats['med_cit']:.0f}", GREEN_LIGHT)
    render_kpi(cols[4], f"{stats['zero_p']:.0f}%", T("kpi_zero",lang), "des articles", AMBER)
    render_kpi(cols[5], f"{stats['avg_aut']:.1f}", T("kpi_authors",lang), "aut./article", ORANGE)
    st.markdown("<br>", unsafe_allow_html=True)

    # ════════════════════════════════════════════════════════════════════════
    # ONGLETS
    # ════════════════════════════════════════════════════════════════════════
    tabs = st.tabs([T("tab_overview",lang), T("tab_geo",lang), T("tab_topics",lang),
                    T("tab_impact",lang), T("tab_insights",lang), T("tab_data",lang), T("tab_glossary",lang), T("tab_chat",lang)])

    # ── Onglet 1 : Vue d'ensemble ────────────────────────────────────────────
    with tabs[0]:
        c1,c2 = st.columns(2, gap="medium")
        with c1: st.plotly_chart(fig_pub_year(df,lang), use_container_width=True)
        with c2: st.plotly_chart(fig_pct_arabe(df,lang), use_container_width=True)
        c1,c2 = st.columns(2, gap="medium")
        with c1: st.plotly_chart(fig_sources(df,lang), use_container_width=True)
        with c2:
            if df["pillar"].nunique() > 1: st.plotly_chart(fig_pillar(df,lang), use_container_width=True)
        if stats.get("insights"):
            ins = stats["insights"]
            if len(ins) > 1: insight("ok", ins[1]["title"], ins[1]["body"])
            if stats.get("covid_d",0) > 40 and len(ins) > 0: insight("info", ins[0]["title"], ins[0]["body"])

    # ── Onglet 2 : Géographie ────────────────────────────────────────────────
    with tabs[1]:
        st.plotly_chart(fig_region_multi(df,lang), use_container_width=True)
        c1,c2 = st.columns([3,2], gap="medium")
        with c1: st.plotly_chart(fig_heatmap(df,lang), use_container_width=True)
        with c2: st.plotly_chart(fig_region_evo(df,lang), use_container_width=True)

        if "country_affiliations" in df.columns and df["country_affiliations"].notna().any():
            st.markdown(f"### 🌍 {T('sec_countries', lang) if lang != 'fr' else 'Analyse par pays'}")
            
            # Contrôles : nombre de pays à afficher
            c_top1, c_top2 = st.columns([3, 1])
            with c_top2:
                top_countries = st.slider(T("lbl_nb_countries", lang), 5, 20, 12, key="top_countries_slider")

            # Évolution par pays
            st.plotly_chart(fig_country_evo(df, lang, top_n=min(top_countries, 8)), use_container_width=True)
            
            # Heatmap Thématique × Pays
            st.plotly_chart(fig_country_heatmap(df, lang, top_n=top_countries), use_container_width=True)

        if stats.get("insights") and len(stats["insights"]) > 0:
            insight("warn", stats["insights"][0]["title"], stats["insights"][0]["body"])   
        

    # ── Onglet 3 : Thématiques ───────────────────────────────────────────────
    with tabs[2]:
        st.plotly_chart(fig_topic_bubble(df,lang), use_container_width=True)
        f1,f2 = fig_topic_bars(df,lang)
        c1,c2 = st.columns(2, gap="medium")
        with c1: st.plotly_chart(f1, use_container_width=True)
        with c2: st.plotly_chart(f2, use_container_width=True)
        st.plotly_chart(fig_topic_evo(df,lang), use_container_width=True)
        if stats.get("insights") and len(stats["insights"]) > 2:
            insight("info", stats["insights"][2]["title"], stats["insights"][2]["body"])

    # ── Onglet 4 : Impact ────────────────────────────────────────────────────
    with tabs[3]:
        c1,c2 = st.columns(2, gap="medium")
        with c1: st.plotly_chart(fig_cit_gap(df,lang), use_container_width=True)
        with c2: st.plotly_chart(fig_cit_hist(df,lang), use_container_width=True)
        st.plotly_chart(fig_cit_box(df,lang), use_container_width=True)
        
        cmp = (df.groupby("is_arabic_focused")["citations_count"]
               .describe()[["count","mean","50%","75%","max"]].round(1))
        
        if len(cmp) == 2:
            cmp.index = [T("lbl_intl",lang), T("lbl_arabic",lang)]
        elif len(cmp) == 1:
            is_arabic = cmp.index[0]
            cmp.index = [T("lbl_arabic",lang) if is_arabic else T("lbl_intl",lang)]
        
        cmp.columns = ["N", T("lbl_cit_moy",lang), T("lbl_cit_med",lang), "Q75", "Max"]
        st.dataframe(cmp.style.background_gradient(
            subset=[T("lbl_cit_moy",lang), T("lbl_cit_med",lang)], cmap="Greens"),
            use_container_width=True)
        
        if stats.get("insights") and len(stats["insights"]) > 0:
            insight("warn", stats["insights"][0]["title"], stats["insights"][0]["body"])

    # ── Onglet 5 : Insights ──────────────────────────────────────────────────
    with tabs[4]:
        section_title(T("ins_section_kpi",lang))
        ins_list = stats.get("insights",[])
        colors_kpi = [AMBER, GREEN_DARK, GREEN_MID, GOLD]
        cards_html = ""
        for i, ins in enumerate(ins_list[:4]):
            col = colors_kpi[i % len(colors_kpi)]
            badge = f'<div class="ins-kpi-badge">{ins.get("unit","")}</div>' if ins.get("unit") else ""
            cards_html += (f'<div class="ins-kpi-card" style="border-top-color:{col}">'
                          f'<div class="ins-kpi-num" style="color:{col}">{ins.get("kpi","")}</div>'
                          f'<div class="ins-kpi-unit">{ins.get("unit","")}</div>'
                          f'<div class="ins-kpi-title">{ins.get("title","")}</div>'
                          f'<div class="ins-kpi-body">{ins.get("body","")}</div>{badge}</div>')
        st.markdown(f'<div class="ins-kpi-row">{cards_html}</div>', unsafe_allow_html=True)
        st.markdown('<div class="gold-sep"></div>', unsafe_allow_html=True)

        section_title(T("ins_section_analysis",lang))
        narr_items = [f'<div class="ins-{ins["severity"]}"><span class="ins-title">{ins["title"]}</span>{ins["body"]}</div>' for ins in ins_list]
        if narr_items:
            mid = len(narr_items)//2 + len(narr_items)%2
            nc1, nc2 = st.columns(2, gap="medium")
            for h in narr_items[:mid]: nc1.markdown(h, unsafe_allow_html=True)
            for h in narr_items[mid:]: nc2.markdown(h, unsafe_allow_html=True)
        st.markdown('<div class="gold-sep"></div>', unsafe_allow_html=True)

        section_title(T("ins_section_reco",lang))
        recs = stats.get("recommendations",[])
        rec_html = "".join(f'<div class="rec-card"><div class="rec-title">{rec["icon"]} {rec["title"]}</div>'
                          f'<div class="rec-body">{rec["body"]}</div><div class="rec-metric">📊 {rec.get("metric","")}</div></div>'
                          for rec in recs)
        st.markdown(f'<div class="rec-grid">{rec_html}</div>', unsafe_allow_html=True)

    # ── Onglet 6 : Données ───────────────────────────────────────────────────
    with tabs[5]:
        c1,c2,c3 = st.columns([2,2,1])
        sort_options = {T("sort_citations", lang): "citations_count", T("sort_year", lang): "publication_year", T("sort_authors", lang): "num_authors"}
        with c1:
            sort_label = st.selectbox(T("sort_by", lang), list(sort_options.keys()), index=0, key="sort_col")
            sort_col = sort_options[sort_label]
        with c2:
            sort_dir = st.radio("Direction", [T("sort_desc", lang), T("sort_asc", lang)],
                               horizontal=True, key="sort_dir", label_visibility="collapsed")
        with c3:
            show_n = st.selectbox("N", [100,250,500], index=2, key="show_n")
        
        asc = sort_dir == T("sort_asc",lang)
        disp_cols = [c for c in ["publication_year","primary_topic","region","is_arabic_focused",
                                 "citations_count","num_authors","source","pillar"] if c in df.columns]
        df_d = df[disp_cols].sort_values(sort_col, ascending=asc).head(show_n).copy()
        df_d["is_arabic_focused"] = df_d["is_arabic_focused"].map({True:f"✅ {T('lbl_arabic',lang)}", False:f"🌐 {T('lbl_intl',lang)}"})
        if "primary_topic" in df_d.columns:
            df_d["primary_topic"] = df_d["primary_topic"].apply(lambda t: translate_label(t,lang))
        
        col_rename = {"publication_year": T("col_year", lang), "primary_topic": T("col_topic", lang),
                      "region": T("col_region", lang), "is_arabic_focused": T("col_arabic", lang),
                      "citations_count": T("col_cit", lang), "num_authors": T("col_authors", lang),
                      "source": T("col_source", lang), "pillar": T("col_pillar", lang)}
        df_display = df_d.rename(columns=col_rename)
        st.dataframe(df_display, use_container_width=True, hide_index=True)
        st.caption(T("rows_shown",lang,n=len(df_d)))
        csv = df[disp_cols].to_csv(index=False).encode("utf-8")
        st.download_button(T("dl_csv",lang), data=csv, file_name=f"corpus_{year_range[0]}_{year_range[1]}.csv",
                          mime="text/csv", use_container_width=True, key="dl_csv_btn")

    # ── Onglet 7 : Glossaire ─────────────────────────────────────────────────
    with tabs[6]:
        st.markdown(f"""<div class="glos-header"><h3>📖 {T('glos_title',lang)}</h3><p>{T('glos_sub',lang)}</p></div>""", unsafe_allow_html=True)
        
        try:
            glos = build_glossary(df, lang)
        except Exception as e:
            st.warning(f"⚠️ Erreur glossaire : {e}")
            glos = pd.DataFrame()
        
        if glos.empty:
            st.info("ℹ️ Aucun terme dans le glossaire pour ces filtres.")
        else:
            cols_g = glos.columns.tolist()
            gc1, gc2 = st.columns([2, 3])
            
            with gc1:
                cats = [T("all", lang)] + sorted(glos[cols_g[1]].dropna().unique().tolist())
                sel_cat = st.selectbox(T("glos_filter", lang), cats, index=0, key="glos_cat")
            
            with gc2:
                srch = st.text_input("Recherche", "", placeholder=T("glos_search", lang), key="glos_search")
            
            gf = glos.copy()
            
            if sel_cat != T("all", lang) and sel_cat:
                gf = gf[gf[cols_g[1]] == sel_cat]
            
            if srch and srch.strip():
                mask = (
                    gf[cols_g[0]].astype(str).str.contains(srch, case=False, na=False) |
                    gf[cols_g[2]].astype(str).str.contains(srch, case=False, na=False)
                )
                gf = gf[mask]
            
            st.caption(f"{len(gf)} / {len(glos)} termes")
            
            cat_colors = {}
            all_cats = glos[cols_g[1]].dropna().unique().tolist()
            pal = [GREEN_DARK, GREEN_MID, GOLD, ORANGE, PURPLE]
            for i, c in enumerate(all_cats):
                cat_colors[c] = pal[i % len(pal)]
            
            if len(gf) == 0:
                st.info("ℹ️ Aucun terme ne correspond à vos critères.")
            else:
                for _, row in gf.iterrows():
                    try:
                        col = cat_colors.get(row[cols_g[1]], GRAY_DARK)
                        term = str(row[cols_g[0]]) if pd.notna(row[cols_g[0]]) else "N/A"
                        category = str(row[cols_g[1]]) if pd.notna(row[cols_g[1]]) else ""
                        definition = str(row[cols_g[2]]) if pd.notna(row[cols_g[2]]) else ""
                        value = str(row[cols_g[3]]) if pd.notna(row[cols_g[3]]) else ""
                        
                        st.markdown(f"""
                        <div style="background:{WHITE};border-radius:10px;padding:13px 17px;margin:5px 0;
                                    border-left:5px solid {col};box-shadow:0 1px 8px rgba(0,0,0,0.06)">
                            <div style="display:flex;align-items:center;gap:10px;margin-bottom:5px">
                                <span style="font-size:1rem;font-weight:800;color:{GREEN_DARK}">{term}</span>
                                <span style="background:{col}18;color:{col};font-size:0.71rem;font-weight:700;
                                             padding:2px 9px;border-radius:10px;border:1px solid {col}40">{category}</span>
                            </div>
                            <div style="font-size:0.87rem;color:{GRAY_DARK};line-height:1.65;margin-bottom:5px">{definition}</div>
                            <div style="font-size:0.79rem;font-weight:700;color:{GOLD}">📊 {value}</div>
                        </div>""", unsafe_allow_html=True)
                    except Exception as e:
                        st.markdown(f"**{row[cols_g[0]]}** ({row[cols_g[1]]}) : {row[cols_g[2]]} — 📊 {row[cols_g[3]]}")
            
            st.markdown("<br>", unsafe_allow_html=True)
            
            try:
                glos_csv = glos.to_csv(index=False).encode("utf-8")
                st.download_button(T("glos_dl", lang), data=glos_csv,
                                  file_name=f"glossaire_{lang}.csv",
                                  mime="text/csv", use_container_width=True, key="dl_glos")
            except Exception:
                pass

    # ── Onglet 8 : ChatBot ScienceHub (Agent 4 RAG) ─────────────────────────
    with tabs[7]:
        render_chatbot()

    # ── Footer ───────────────────────────────────────────────────────────────
    rights = {"fr":"Tous droits réservés","en":"All rights reserved","ar":"جميع الحقوق محفوظة"}.get(lang,"Tous droits réservés")
    st.markdown(f'<div class="al-footer"><span>© 2026</span> ScienceHub ALECSO — {T("app_org",lang)}. <span>{rights}</span></div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()