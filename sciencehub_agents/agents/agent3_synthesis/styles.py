"""
styles.py — Feuilles de style CSS pour le Dashboard ScienceHub ALECSO
Agent 3 — ScienceHub ALECSO v10
Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

# ══════════════════════════════════════════════════════════════════════════════
# PALETTE ALECSO (cohérente avec dashboard.py)
# ══════════════════════════════════════════════════════════════════════════════
GREEN_DARK = "#0D4F3C"
GREEN_MID = "#1A7A5E"
GREEN_LIGHT = "#2EAA84"
GREEN_BG = "#EAF6F2"
GOLD = "#C8A951"
GOLD_LIGHT = "#E8CC7A"
BLACK = "#0D1117"
DARK = "#1C2833"
GRAY_DARK = "#374151"
GRAY_MID = "#6B7280"
GRAY_LIGHT = "#E5E7EB"
WHITE = "#FFFFFF"
AMBER = "#B45309"
ORANGE = "#C4620E"
PURPLE = "#5C3A8C"


def get_css() -> str:
    """
    Génère le CSS complet pour le dashboard Streamlit.
    
    Returns:
        String CSS complet avec balises <style>
    """
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@300;400;600;700;800&display=swap');

/* ══ RESET & BASE ═══════════════════════════════════════════════════════════ */
*,*::before,*::after{{box-sizing:border-box;}}
html,body,[class*="css"]{{
    font-family:'Nunito','Segoe UI',sans-serif!important;
    scroll-behavior:smooth;
}}

/* ══ SIDEBAR ═══════════════════════════════════════════════════════════════ */
section[data-testid="stSidebar"]{{
    min-width:248px!important;
    max-width:258px!important;
    background:linear-gradient(180deg,{BLACK} 0%,{GREEN_DARK} 100%)!important;
    border-right:3px solid {GOLD}!important;
}}
section[data-testid="stSidebar"]>div{{padding:0!important;}}

.sb-topbanner{{
    background:linear-gradient(135deg,{GREEN_DARK} 0%,{BLACK} 100%);
    border-bottom:3px solid {GOLD};
    padding:14px 14px 10px;
}}
.sb-logo-row{{
    display:flex;
    align-items:center;
    gap:10px;
    margin-bottom:6px;
}}
.sb-logo-wrap{{
    width:42px;
    height:42px;
    background:rgba(200,169,81,0.15);
    border-radius:10px;
    border:1.5px solid {GOLD};
    display:flex;
    align-items:center;
    justify-content:center;
    overflow:hidden;
    flex-shrink:0;
}}
.sb-logo-wrap img{{
    width:100%;
    object-fit:contain;
    padding:3px;
}}
.sb-org{{
    font-size:9px;
    color:{GOLD};
    font-weight:800;
    text-transform:uppercase;
    letter-spacing:0.8px;
}}
.sb-ver{{
    font-size:9px;
    color:{GRAY_MID};
    margin-top:2px;
    font-weight:500;
}}
.sb-filter-area{{
    padding:10px 12px 6px;
}}
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stMarkdown p{{
    color:{GRAY_LIGHT}!important;
    font-size:11.5px!important;
    font-weight:600!important;
}}
section[data-testid="stSidebar"] .stSlider,
section[data-testid="stSidebar"] .stMultiSelect,
section[data-testid="stSidebar"] .stSelectbox,
section[data-testid="stSidebar"] .stRadio{{
    background:rgba(255,255,255,0.06)!important;
    border-radius:8px!important;
    padding:5px 7px!important;
    margin-bottom:6px!important;
    border:1px solid rgba(200,169,81,0.18)!important;
}}
section[data-testid="stSidebar"] *{{
    cursor:default!important;
}}
section[data-testid="stSidebar"] button,
section[data-testid="stSidebar"] a{{
    cursor:pointer!important;
}}
section[data-testid="stSidebar"] *:focus,
section[data-testid="stSidebar"] *:focus-visible{{
    outline-color:{GOLD}!important;
    box-shadow:0 0 0 2px {GOLD}40!important;
    border-color:{GOLD}!important;
}}
section[data-testid="stSidebar"] [data-baseweb="tag"]{{
    background:{GREEN_DARK}!important;
    color:{WHITE}!important;
}}
section[data-testid="stSidebar"] [style*="color: rgb(255, 75, 75)"],
section[data-testid="stSidebar"] [style*="color: #ff4b4b"]{{
    color:{GOLD}!important;
}}
section[data-testid="stSidebar"] .stButton>button,
section[data-testid="stSidebar"] .stDownloadButton>button{{
    background:{GOLD}!important;
    color:{BLACK}!important;
    font-weight:800!important;
    border:none!important;
    border-radius:8px!important;
    font-size:12px!important;
    padding:8px 10px!important;
    width:100%!important;
    transition:all 0.2s ease;
    cursor:pointer!important;
}}
section[data-testid="stSidebar"] .stButton>button:hover,
section[data-testid="stSidebar"] .stDownloadButton>button:hover{{
    background:{GOLD_LIGHT}!important;
    transform:translateY(-1px);
    box-shadow:0 4px 12px rgba(200,169,81,0.35);
}}
.sb-sec{{
    color:{GOLD}!important;
    font-size:9.5px!important;
    font-weight:800!important;
    text-transform:uppercase;
    letter-spacing:1px;
    margin:10px 0 4px;
    display:flex;
    align-items:center;
    gap:5px;
}}
.sb-sec::after{{
    content:"";
    flex:1;
    height:1px;
    background:rgba(200,169,81,0.3);
}}

/* ══ HEADER ════════════════════════════════════════════════════════════════ */
.al-header{{
    background:linear-gradient(120deg,{BLACK} 0%,{GREEN_DARK} 40%,{GREEN_MID} 100%);
    padding:16px 24px 14px;
    border-radius:0 0 16px 16px;
    margin:-1rem -1rem 1.2rem -1rem;
    border-bottom:4px solid {GOLD};
    box-shadow:0 4px 20px rgba(13,79,60,0.20);
    display:flex;
    align-items:center;
    gap:14px;
    animation:fadeDown 0.45s ease;
}}
@keyframes fadeDown{{
    from{{opacity:0;transform:translateY(-10px);}}
    to{{opacity:1;transform:translateY(0);}}
}}
.al-logo-wrap{{
    width:58px;
    height:58px;
    background:rgba(255,255,255,0.10);
    border-radius:12px;
    display:flex;
    align-items:center;
    justify-content:center;
    border:1.5px solid rgba(200,169,81,0.55);
    overflow:hidden;
    flex-shrink:0;
}}
.al-logo-wrap img{{
    width:100%;
    object-fit:contain;
    padding:3px;
}}
.al-logo-icon{{
    font-size:28px;
}}
.al-text{{
    flex:1;
    min-width:0;
}}
.al-title{{
    font-size:18px;
    font-weight:800;
    color:{WHITE};
    margin:0;
    line-height:1.2;
}}
.al-sub{{
    font-size:10.5px;
    color:{GOLD};
    margin:3px 0 0;
    font-weight:600;
}}
.al-badge{{
    background:rgba(200,169,81,0.15);
    border:1.5px solid {GOLD};
    border-radius:18px;
    padding:4px 12px;
    font-size:10px;
    color:{GOLD};
    font-weight:800;
    white-space:nowrap;
}}

/* ══ KPI CARDS ═════════════════════════════════════════════════════════════ */
.kpi-card{{
    background:{WHITE};
    border-radius:12px;
    padding:14px 10px;
    border-top:4px solid {GREEN_DARK};
    box-shadow:0 2px 12px rgba(13,79,60,0.08);
    text-align:center;
    transition:transform 0.18s ease,box-shadow 0.18s ease;
}}
.kpi-card:hover{{
    transform:translateY(-2px);
    box-shadow:0 6px 20px rgba(13,79,60,0.14);
}}
.kpi-val{{
    font-size:1.75rem;
    font-weight:800;
    color:{GREEN_DARK};
    line-height:1.1;
    display:block;
    margin-bottom:4px;
}}
.kpi-lbl{{
    font-size:0.68rem;
    color:{GRAY_DARK};
    font-weight:700;
    text-transform:uppercase;
    letter-spacing:0.4px;
}}
.kpi-delta{{
    font-size:0.65rem;
    color:{GRAY_MID};
    margin-top:3px;
}}

/* ══ ONGLETS (TABS) ════════════════════════════════════════════════════════ */
div[data-testid="stTabs"] button{{
    font-weight:700!important;
    font-size:12px!important;
    color:{GOLD}!important;
    padding:8px 14px!important;
    transition:color 0.12s;
}}
div[data-testid="stTabs"] button[aria-selected="true"]{{
    color:{GOLD}!important;
    border-bottom:3px solid {GOLD}!important;
    font-weight:800!important;
}}

/* ══ INSIGHT BOXES ═════════════════════════════════════════════════════════ */
.ins-warn,.ins-ok,.ins-info{{
    padding:12px 15px;
    border-radius:0 10px 10px 0;
    margin:5px 0;
    font-size:0.87rem;
    line-height:1.65;
    color:{DARK}!important;
    animation:slideIn 0.25s ease;
}}
.ins-warn{{
    background:#fef3e2;
    border-left:5px solid {AMBER};
}}
.ins-ok{{
    background:{GREEN_BG};
    border-left:5px solid {GREEN_DARK};
}}
.ins-info{{
    background:#fffcf0;
    border-left:5px solid {GOLD};
}}
.ins-title{{
    font-weight:800;
    margin-bottom:4px;
    font-size:0.92rem;
    color:{GREEN_DARK}!important;
    display:block;
}}
@keyframes slideIn{{
    from{{opacity:0;transform:translateX(-6px);}}
    to{{opacity:1;transform:translateX(0);}}
}}

/* ══ INSIGHT CARDS (KPI ROW) ═══════════════════════════════════════════════ */
.ins-kpi-row{{
    display:flex;
    flex-direction:row;
    flex-wrap:nowrap;
    gap:10px;
    margin-bottom:14px;
    align-items:stretch;
}}
.ins-kpi-card{{
    flex:1 1 0;
    min-width:0;
    background:{WHITE};
    border-radius:14px;
    padding:16px 14px;
    border-top:4px solid {GREEN_DARK};
    border-bottom:1px solid {GRAY_LIGHT};
    box-shadow:0 3px 14px rgba(13,79,60,0.09);
    transition:transform 0.18s,box-shadow 0.18s;
    display:flex;
    flex-direction:column;
    justify-content:flex-start;
}}
.ins-kpi-card:hover{{
    transform:translateY(-2px);
    box-shadow:0 8px 22px rgba(13,79,60,0.14);
}}
.ins-kpi-num{{
    font-size:2rem;
    font-weight:800;
    color:{GREEN_DARK};
    line-height:1.1;
    margin-bottom:3px;
}}
.ins-kpi-unit{{
    font-size:0.72rem;
    color:{GRAY_MID};
    font-weight:600;
    margin-bottom:8px;
}}
.ins-kpi-title{{
    font-size:0.88rem;
    font-weight:800;
    color:{DARK};
    margin-bottom:5px;
    line-height:1.3;
}}
.ins-kpi-body{{
    font-size:0.82rem;
    color:{GRAY_DARK};
    line-height:1.58;
    flex:1;
}}
.ins-kpi-badge{{
    display:inline-block;
    background:{GREEN_BG};
    color:{GREEN_DARK};
    font-size:0.70rem;
    font-weight:700;
    padding:2px 8px;
    border-radius:10px;
    margin-top:8px;
    border:1px solid {GREEN_LIGHT};
}}

/* ══ INSIGHTS NARRATIVE ROW ════════════════════════════════════════════════ */
.ins-narrative-row{{
    display:grid;
    grid-template-columns:repeat(3,1fr);
    gap:10px;
    margin-bottom:14px;
}}

/* ══ RECOMMANDATIONS ═══════════════════════════════════════════════════════ */
.rec-grid{{
    display:grid;
    grid-template-columns:1fr 1fr;
    gap:10px;
    margin-bottom:14px;
}}
.rec-card{{
    background:{WHITE};
    border-radius:12px;
    padding:16px 18px;
    border-left:5px solid {GREEN_DARK};
    box-shadow:0 2px 12px rgba(13,79,60,0.07);
    transition:transform 0.18s ease,border-left-color 0.18s ease;
    height:100%;
}}
.rec-card:hover{{
    transform:translateX(3px);
    border-left-color:{GOLD};
}}
.rec-title{{
    font-size:0.93rem;
    font-weight:800;
    color:{GREEN_DARK};
    margin-bottom:6px;
}}
.rec-body{{
    font-size:0.85rem;
    color:{GRAY_DARK};
    line-height:1.65;
}}
.rec-metric{{
    font-size:0.76rem;
    color:{GOLD};
    font-weight:700;
    margin-top:6px;
}}

/* ══ CLAUDE NARRATIVE BOX ══════════════════════════════════════════════════ */
.narrative-box{{
    background:{GREEN_BG};
    border:1.5px solid {GREEN_LIGHT};
    border-radius:14px;
    padding:20px 24px;
    margin:12px 0;
    font-size:0.92rem;
    line-height:1.75;
    color:{DARK};
}}
.narrative-box .narr-title{{
    font-size:1rem;
    font-weight:800;
    color:{GREEN_DARK};
    margin-bottom:10px;
    display:flex;
    align-items:center;
    gap:8px;
}}

/* ══ GLOSSAIRE ═════════════════════════════════════════════════════════════ */
.glos-header{{
    background:linear-gradient(135deg,{GREEN_DARK} 0%,{GREEN_MID} 100%);
    padding:20px 24px;
    border-radius:14px;
    margin-bottom:18px;
    border-bottom:3px solid {GOLD};
}}
.glos-header h3{{
    color:{WHITE};
    font-size:1.15rem;
    font-weight:800;
    margin:0;
}}
.glos-header p{{
    color:{GOLD_LIGHT};
    font-size:0.88rem;
    margin:5px 0 0;
}}

/* ══ SECTION TITLES ════════════════════════════════════════════════════════ */
.sec-title{{
    font-size:14px;
    font-weight:800;
    color:{GOLD};
    border-bottom:2px solid {GOLD};
    padding-bottom:4px;
    margin:16px 0 10px;
    display:inline-block;
}}

/* ══ NO DATA / ERREUR ══════════════════════════════════════════════════════ */
.no-data{{
    text-align:center;
    padding:44px;
    color:{GRAY_MID};
    background:{GREEN_BG};
    border-radius:14px;
    font-size:1rem;
    font-weight:700;
    border:2px dashed {GREEN_LIGHT};
}}
.error-box{{
    background:#FFF3E0;
    border-left:5px solid {AMBER};
    border-radius:0 12px 12px 0;
    padding:20px 24px;
    margin:20px 0;
    font-size:0.95rem;
    color:{DARK};
    box-shadow:0 2px 12px rgba(180,83,9,0.10);
}}
.error-box .err-title{{
    font-size:1.1rem;
    font-weight:800;
    color:{AMBER};
    margin-bottom:8px;
}}

/* ══ FOOTER ════════════════════════════════════════════════════════════════ */
.al-footer{{
    background:linear-gradient(90deg,{BLACK} 0%,{GREEN_DARK} 50%,{BLACK} 100%);
    padding:14px 24px;
    margin:2rem -1rem -1rem -1rem;
    border-top:3px solid {GOLD};
    text-align:center;
    color:{GRAY_LIGHT};
    font-size:11px;
    font-weight:600;
    letter-spacing:0.3px;
}}
.al-footer span{{
    color:{GOLD};
    font-weight:800;
}}

/* ══ UTILS ═════════════════════════════════════════════════════════════════ */
.gold-sep{{
    height:2px;
    background:linear-gradient(90deg,transparent,{GOLD},transparent);
    border:none;
    margin:12px 0;
}}
.stDataFrame{{
    border-radius:10px;
    overflow:hidden;
}}

/* ══ RESPONSIVE ════════════════════════════════════════════════════════════ */
@media(max-width:900px){{
    .ins-kpi-row{{
        flex-wrap:wrap;
    }}
    .ins-kpi-card{{
        flex:1 1 45%;
    }}
    .ins-narrative-row{{
        grid-template-columns:1fr 1fr;
    }}
}}
@media(max-width:640px){{
    .ins-kpi-card{{
        flex:1 1 100%;
    }}
    .ins-narrative-row{{
        grid-template-columns:1fr;
    }}
    .rec-grid{{
        grid-template-columns:1fr;
    }}
}}
</style>
"""


def get_css_minified() -> str:
    """
    Version minifiée du CSS (pour production, réduit la taille).
    
    Returns:
        String CSS minifié
    """
    css = get_css()
    # Supprimer commentaires, espaces multiples, newlines
    import re
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.DOTALL)
    css = re.sub(r'\s+', ' ', css)
    css = re.sub(r'\s*([{}:;,])\s*', r'\1', css)
    return f"<style>{css}</style>"