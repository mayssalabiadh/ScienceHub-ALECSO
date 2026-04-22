"""
pptx_generator.py — Génération PowerPoint via python-pptx (FR/EN/AR) — v7.1
Agent 3 — ScienceHub ALECSO

Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional
from lxml import etree

import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from PIL import Image as PILImage

logger = logging.getLogger(__name__)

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

# ══════════════════════════════════════════════════════════════════════════════
# POLICES ARABES
# ══════════════════════════════════════════════════════════════════════════════
ARABIC_FONTS = [
    "Amiri",
    "Noto Naskh Arabic",
    "Arial Unicode MS",
    "Tahoma",
    "Arial",
]

# ✅ CORRECTION v7.1 : Puce RTL avec RLM (Right-to-Left Mark)
# Le RLM (\u200F) force la puce à s'afficher à DROITE dans un contexte RTL
_RTL_BULLET = "\u200F\u2022 "   # RLM + • + espace
_LTR_BULLET = "\u2022 "          # • + espace standard (gauche en LTR)


def _rgb(hex_color: str) -> RGBColor:
    h = hex_color.lstrip("#")
    return RGBColor(int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16))


def get_logo_path() -> Optional[Path]:
    possible_paths = [
        Path("utils/assets/alecso_logo.png"),
        Path("utils/assets/alecso_logo.jpg"),
        Path("assets/alecso_logo.png"),
        Path(__file__).parent.parent.parent / "utils" / "assets" / "alecso_logo.png",
        Path(__file__).parent.parent / "utils" / "assets" / "alecso_logo.png",
    ]
    for p in possible_paths:
        if p.exists():
            return p
    return None


def strip_html_tags(text: str) -> str:
    if not text:
        return ""
    return re.sub(r'<[^>]+>', '', text)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS BIDI / RTL
# ══════════════════════════════════════════════════════════════════════════════

def _safe_str(s) -> str:
    if s is None:
        return ""
    if isinstance(s, (int, float, bool)):
        return str(s)
    if isinstance(s, bytes):
        try:
            return s.decode("utf-8")
        except UnicodeDecodeError:
            return s.decode("latin-1", errors="replace")
    try:
        return str(s).encode("utf-8").decode("utf-8")
    except Exception:
        return str(s)


def _reshape_bidi(text: str) -> str:
    """arabic_reshaper + python-bidi. Retourne text inchangé si libs absentes."""
    if not text or not text.strip():
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        logger.warning("⚠️  pip install arabic-reshaper python-bidi")
        return text
    except Exception as e:
        logger.warning(f"⚠️ bidi: {e}")
        return text


def _rtl(text: str, lang: str) -> str:
    """RTL pour texte brut. N'applique reshape que pour l'arabe."""
    if not text:
        return _safe_str(text)
    s = _safe_str(text)
    if lang != "ar":
        return s
    return _reshape_bidi(s)


# ══════════════════════════════════════════════════════════════════════════════
# RTL XML HELPERS pour python-pptx
# ══════════════════════════════════════════════════════════════════════════════
_NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _set_rtl_paragraph(paragraph, lang: str) -> None:
    """Active rtl="1" sur le pPr du paragraphe."""
    if lang != "ar":
        return
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set("rtl", "1")


def _set_rtl_run(run, lang: str, font_name: str = "Amiri") -> None:
    """
    FIX v7.1 : définit la police cs et latin pour l'arabe.
    Évite les doublons en vérifiant si les éléments existent déjà.
    """
    if lang != "ar":
        return
    rPr = run._r.get_or_add_rPr()

    # Police complexe (cs) — pour l'arabe
    cs_tag = f"{{{_NS_A}}}cs"
    cs = rPr.find(cs_tag)
    if cs is None:
        cs = etree.SubElement(rPr, cs_tag)
    cs.set("typeface", font_name)

    # Police latine (pour les chiffres dans le texte arabe)
    latin_tag = f"{{{_NS_A}}}latin"
    latin = rPr.find(latin_tag)
    if latin is None:
        latin = etree.SubElement(rPr, latin_tag)
    latin.set("typeface", font_name)


# ══════════════════════════════════════════════════════════════════════════════
# TRADUCTIONS STATIQUES
# ══════════════════════════════════════════════════════════════════════════════
_TRANSLATIONS: dict[str, dict[str, str]] = {
    "ppt_title": {
        "fr": "Analyse du Corpus Scientifique Arabophone",
        "en": "Arabic Scientific Corpus Analysis",
        "ar": "تحليل المجموعة العلمية العربية",
    },
    "ppt_subtitle": {
        "fr": "Rapport Analytique — ScienceHub ALECSO",
        "en": "Analytical Report — ScienceHub ALECSO",
        "ar": "تقرير تحليلي — ScienceHub ألكسو",
    },
    "ppt_org":    {"fr": "ALECSO",                "en": "ALECSO",              "ar": "ألكسو"},
    "ppt_s1":     {"fr": "Vue d'ensemble",         "en": "Overview",            "ar": "نظرة عامة"},
    "ppt_s2":     {"fr": "Tendances temporelles",  "en": "Temporal Trends",     "ar": "الاتجاهات الزمنية"},
    "ppt_s3":     {"fr": "Analyse géographique",   "en": "Geographic Analysis", "ar": "التحليل الجغرافي"},
    "ppt_s4":     {"fr": "Analyse thématique",     "en": "Thematic Analysis",   "ar": "التحليل الموضوعي"},
    "ppt_s5":     {"fr": "Impact & Citations",     "en": "Impact & Citations",  "ar": "التأثير والاستشهادات"},
    "ppt_s7":     {"fr": "Recommandations",        "en": "Recommendations",     "ar": "التوصيات"},
    "ppt_thanks": {"fr": "Merci pour votre attention", "en": "Thank you",       "ar": "شكراً على انتباهكم"},
    "ppt_gen_by": {
        "fr": "Généré par ScienceHub ALECSO — Agent 3",
        "en": "Generated by ScienceHub ALECSO — Agent 3",
        "ar": "تم الإنشاء بواسطة ScienceHub ألكسو",
    },
    "kpi_total":   {"fr": "Articles analysés",  "en": "Articles analysed", "ar": "المقالات المُحلَّلة"},
    "kpi_arabic":  {"fr": "Arabophones",         "en": "Arabic pubs",       "ar": "المنشورات العربية"},
    "kpi_intl":    {"fr": "Internationales",     "en": "International",     "ar": "الدولية"},
    "kpi_cit":     {"fr": "Citations moy.",      "en": "Avg citations",     "ar": "متوسط الاستشهادات"},
    "lbl_year":    {"fr": "Année",      "en": "Year",    "ar": "السنة"},
    "lbl_total":   {"fr": "Total",      "en": "Total",   "ar": "الإجمالي"},
    "lbl_arabic":  {"fr": "Arabophone","en": "Arabic",   "ar": "عربي"},
    "lbl_pct":     {"fr": "% Arabophone","en": "% Arabic","ar": "% عربي"},
    "lbl_cit_moy": {"fr": "Cit. moy.", "en": "Avg cit.", "ar": "متوسط الاستشهادات"},
    "lbl_region":  {"fr": "Région",    "en": "Region",  "ar": "المنطقة"},
    "lbl_topic":   {"fr": "Thématique","en": "Topic",   "ar": "الموضوع"},
    "obs":         {"fr": "Observations",  "en": "Observations",  "ar": "ملاحظات"},
    "analysis":    {"fr": "Analyse",       "en": "Analysis",      "ar": "تحليل"},
    "periode":     {"fr": "Période",       "en": "Period",        "ar": "الفترة"},
    "croissance":  {"fr": "Croissance",    "en": "Growth",        "ar": "النمو"},
    "part_ar":     {"fr": "Part arabophone","en": "Arabic share", "ar": "الحصة العربية"},
    "ecart_cit":   {"fr": "Écart citations","en": "Citation gap", "ar": "فجوة الاستشهادات"},
    "mediane":     {"fr": "Médiane",       "en": "Median",        "ar": "الوسيط"},
    "moyenne":     {"fr": "Moyenne",       "en": "Mean",          "ar": "المتوسط"},
    "sans_cit":    {"fr": "Sans citation", "en": "Zero-citation", "ar": "بدون استشهادات"},
    "topics_nb":   {"fr": "Thématiques",   "en": "Topics",        "ar": "الموضوعات"},
    "dominante":   {"fr": "Dominante",     "en": "Dominant",      "ar": "المهيمن"},
    "region_lead": {"fr": "Région leader", "en": "Leading region","ar": "المنطقة الرائدة"},
    "part":        {"fr": "Part",    "en": "Share",  "ar": "الحصة"},
    "intl":        {"fr": "Intl",    "en": "Intl",   "ar": "دولي"},
    "arabe":       {"fr": "Arabe",   "en": "Arabic", "ar": "عربي"},
    "faits_cles":  {"fr": "Faits clés","en": "Key facts","ar": "حقائق رئيسية"},
    "fig_na":      {"fr": "Figure non disponible","en": "Figure not available","ar": "الشكل غير متاح"},
}


def _tx(key: str, lang: str) -> str:
    entry = _TRANSLATIONS.get(key, {})
    val = entry.get(lang) or entry.get("fr") or key
    return _rtl(_safe_str(val), lang)


# ══════════════════════════════════════════════════════════════════════════════
# CLASSE PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════

class PPTXGenerator:
    """Génère des présentations PowerPoint professionnelles — FR / EN / AR (RTL natif v7.1)."""

    def __init__(self, config: dict, output_dir: Path, translator=None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.t = translator
        self.org = config.get("generation", {}).get("organization", "ALECSO")
        self.logo_path = get_logo_path()
        self._ar_font = ARABIC_FONTS[0]  # Amiri par défaut

        figures_dir_cfg = config.get("inputs", {}).get("figures_dir")
        self.figures_dir = (
            Path(figures_dir_cfg) if figures_dir_cfg
            else Path(__file__).parent.parent.parent / "outputs" / "agent2" / "figures"
        )

        self.figure_map = {
            "pub_year":         "publications_per_year",
            "topic_dist":       "topics_distribution",
            "temporal_overview":"temporal_trends_overview",
            "arabic_intl_trend":"arabic_vs_international_trend",
            "region_heatmap":   "topics_by_region",
            "region_multi":     "region_comparison",
            "citation_violin":  "citation_violin_region",
            "citation_gap":     "annual_citation_gap",
            "citation_dist":    "citation_distribution",
            "source_dist":      "source_distribution",
            "topic_evo":        "topic_trends",
            "entities":         "entities_distribution",
            "comparative":      "comparative_overview",
            "clusters":         "clusters_pca",
            "elbow":            "elbow_silhouette",
            "regression_cit":   "regression_diagnostics_ols_citations",
            "regression_log":   "regression_diagnostics_ols_log_citations",
        }

    # ─── Helpers de base ─────────────────────────────────────────────────
    def _tx(self, key: str, lang: str) -> str:
        return _tx(key, lang)

    def _font_for(self, lang: str) -> str:
        return self._ar_font if lang == "ar" else "Calibri"

    def _pp_align(self, align: str, lang: str) -> PP_ALIGN:
        """
        FIX v7.1 : l'alignement CENTER reste CENTER même en arabe.
        Seul le "L" est inversé en "R" pour l'arabe.
        """
        if lang == "ar" and align == "L":
            align = "R"
        return {"L": PP_ALIGN.LEFT, "C": PP_ALIGN.CENTER, "R": PP_ALIGN.RIGHT}.get(align, PP_ALIGN.LEFT)

    # ─── Génération ──────────────────────────────────────────────────────
    def generate(self, df, stats, filters_txt, language="fr", filename=None) -> Path:
        pptx_bytes = self.generate_bytes(df, stats, filters_txt, language)
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"presentation_alecso_{language}_{ts}"
        out = self.output_dir / f"{filename}.pptx"
        out.write_bytes(pptx_bytes)
        logger.info(f"✅ PPTX : {out}")
        return out

    def generate_bytes(self, df, stats, filters_txt, language="fr") -> bytes:
        lang = language if language in ("fr", "en", "ar") else "fr"
        prs = self._build_presentation(df, stats, filters_txt, lang)
        buf = io.BytesIO()
        prs.save(buf)
        buf.seek(0)
        logger.info(f"✓ PPTX {lang} : {len(prs.slides)} slides")
        return buf.getvalue()

    def generate_stream(self, df, stats, filters_txt, language="fr") -> io.BytesIO:
        return io.BytesIO(self.generate_bytes(df, stats, filters_txt, language))

    # ─── Construction ────────────────────────────────────────────────────
    def _build_presentation(self, df, stats, filters_txt, lang):
        prs = Presentation()
        prs.slide_width  = Inches(13.33)
        prs.slide_height = Inches(7.5)

        self._slide_cover            (prs, stats, filters_txt, lang)
        self._slide_kpis             (prs, df, stats, lang)
        self._slide_pub_year         (prs, df, stats, lang)
        self._slide_temporal         (prs, df, stats, lang)
        self._slide_geography_multi  (prs, df, stats, lang)
        self._slide_geography_heatmap(prs, df, stats, lang)
        self._slide_topics_dist      (prs, df, stats, lang)
        self._slide_topics_evolution (prs, df, stats, lang)
        self._slide_citation_dist    (prs, df, stats, lang)
        self._slide_citation_violin  (prs, df, stats, lang)
        self._slide_citation_gap     (prs, df, stats, lang)
        self._slide_recommendations  (prs, stats, lang)
        self._slide_closing          (prs, lang)

        return prs

    # ══════════════════════════════════════════════════════════════════════
    # SLIDES
    # ══════════════════════════════════════════════════════════════════════

    def _slide_cover(self, prs, stats, filters_txt, lang):
        slide = self._blank(prs)
        total   = stats.get("total", 0)
        pct_ar  = stats.get("pct_ar", 0)
        avg_cit = stats.get("avg_cit", 0)
        yr_min  = stats.get("yr_min", "")
        yr_max  = stats.get("yr_max", "")

        self._bg(slide, GREEN_DARK)
        self._rect(slide, 0, 0, 0.55, 7.5, GOLD)
        self._rect(slide, 0.55, 3.5, 12.78, 0.07, GOLD)

        self._add_logo(slide, Inches(1.5), Inches(0.8), height=Inches(1.0))

        self._txt(slide, self._tx("ppt_org", lang).upper(), 2.7, 1.0, 10.0, 0.6,
                  24, bold=True, color=GOLD, lang=lang, align="L")

        self._txt(slide, self._tx("ppt_title", lang), 0.7, 2.0, 12.0, 1.1,
                  32, bold=True, color=WHITE, lang=lang, align="C")

        self._txt(slide, self._tx("ppt_subtitle", lang), 0.7, 3.0, 12.0, 0.42,
                  14, color=GOLD_LIGHT, lang=lang, align="C")

        period_lbl = {"fr": "Période", "en": "Period", "ar": "الفترة"}.get(lang, "Period")
        badges = [
            (f"{total:,}",         self._tx("kpi_total",  lang), 0.85),
            (f"{pct_ar:.1f}%",     self._tx("kpi_arabic", lang), 3.75),
            (f"{avg_cit:,.0f}",    self._tx("kpi_cit",    lang), 6.65),
            (f"{yr_min}–{yr_max}", _rtl(period_lbl, lang),        9.55),
        ]
        for val, lbl, bx in badges:
            self._rect(slide, bx, 4.0, 2.8, 1.7, GREEN_MID)
            self._rect(slide, bx, 4.0, 2.8, 0.13, GOLD)
            self._txt(slide, val, bx+0.1, 4.15, 2.6, 0.9, 28, bold=True, color=WHITE, lang=lang, align="C")
            self._txt(slide, lbl, bx+0.1, 5.1,  2.6, 0.45, 12, color=GOLD_LIGHT, lang=lang, align="C")

        footer = f"{self._tx('ppt_gen_by', lang)}  ·  {datetime.now().strftime('%d/%m/%Y')}"
        self._txt(slide, footer, 0.7, 6.8, 12.0, 0.38, 11, color=GRAY_MID, lang=lang, align="C")

    def _slide_kpis(self, prs, df, stats, lang):
        slide = self._blank(prs)
        self._header(slide, f"{self._tx('ppt_s1', lang)} — KPIs", lang)

        total          = stats.get("total", 0)
        arabic         = stats.get("arabic", 0)
        pct_ar         = stats.get("pct_ar", 0)
        avg_cit        = stats.get("avg_cit", 0)
        ratio          = stats.get("ratio", 0)
        yr_growth      = stats.get("yr_growth", 0)
        yr_min         = stats.get("yr_min", "")
        yr_max         = stats.get("yr_max", "")
        top_topic      = stats.get("top_topic", "")
        top_topic_pct  = stats.get("top_topic_pct", 0)
        top_region     = stats.get("top_region", "")
        top_region_pct = stats.get("top_region_pct", 0)
        zero_p         = stats.get("zero_p", 0)
        avg_aut        = stats.get("avg_aut", 0)

        kpis = [
            (f"{total:,}",        self._tx("kpi_total",  lang), GREEN_DARK, 0.25),
            (f"{arabic:,}",       self._tx("kpi_arabic", lang), GOLD,       3.45),
            (f"{total-arabic:,}", self._tx("kpi_intl",   lang), GREEN_MID,  6.65),
            (f"{avg_cit:,.0f}",   self._tx("kpi_cit",    lang), GREEN_LIGHT, 9.85),
        ]
        for val, lbl, col, x in kpis:
            self._kpi_card(slide, val, lbl, x, 1.5, col, lang)

        bullets_raw = {
            "fr": [
                f"Corpus {yr_min}–{yr_max} : croissance {yr_growth:+.0f}%",
                f"Part arabophone : {pct_ar:.1f}% ({arabic:,} articles)",
                f"Écart citations intl/arabe : {ratio:.1f}× (p<0,001)",
                f"Thématique dominante : {top_topic} ({top_topic_pct:.1f}%)",
                f"Région leader : {top_region} ({top_region_pct:.1f}%)",
                f"Articles sans citation : {zero_p:.0f}%",
                f"Auteurs/article : {avg_aut:.2f}",
            ],
            "en": [
                f"Corpus {yr_min}–{yr_max}: growth {yr_growth:+.0f}%",
                f"Arabic share: {pct_ar:.1f}% ({arabic:,} articles)",
                f"Citation gap intl/Arabic: {ratio:.1f}× (p<0.001)",
                f"Dominant topic: {top_topic} ({top_topic_pct:.1f}%)",
                f"Leading region: {top_region} ({top_region_pct:.1f}%)",
                f"Zero-citation articles: {zero_p:.0f}%",
                f"Authors/article: {avg_aut:.2f}",
            ],
            "ar": [
                f"المجموعة {yr_min}–{yr_max}: نمو {yr_growth:+.0f}%",
                f"الحصة العربية: {pct_ar:.1f}% ({arabic:,} مقالة)",
                f"فجوة الاستشهادات: {ratio:.1f}×",
                f"الموضوع المهيمن: {top_topic} ({top_topic_pct:.1f}%)",
                f"المنطقة الرائدة: {top_region} ({top_region_pct:.1f}%)",
                f"مقالات بدون استشهادات: {zero_p:.0f}%",
                f"مؤلفون/مقالة: {avg_aut:.2f}",
            ],
        }
        bullets = bullets_raw.get(lang, bullets_raw["fr"])
        self._bullet_box(slide, self._tx("faits_cles", lang), bullets, 0.25, 4.8, 12.85, 2.5, lang)

    def _slide_pub_year(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": "Publications Annuelles", "en": "Annual Publications", "ar": "المنشورات السنوية"}
        self._header(slide, _rtl(titles.get(lang, titles["en"]), lang), lang)

        yr_min   = stats.get("yr_min", "")
        yr_max   = stats.get("yr_max", "")
        yr_growth= stats.get("yr_growth", 0)
        arabic   = stats.get("arabic", 0)
        pct_ar   = stats.get("pct_ar", 0)

        fig_path = self._get_fig_path("pub_year")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 8.5, 5.5)
            bullets_raw = {
                "fr": [f"Période : {yr_min}–{yr_max}", f"Total : {arabic:,} arabophones",
                       f"Part arabe : {pct_ar:.1f}%", f"Croissance : {yr_growth:+.0f}%"],
                "en": [f"Period: {yr_min}–{yr_max}", f"Total: {arabic:,} Arabic pubs",
                       f"Arabic share: {pct_ar:.1f}%", f"Growth: {yr_growth:+.0f}%"],
                "ar": [f"الفترة: {yr_min}–{yr_max}", f"الإجمالي: {arabic:,} عربي",
                       f"الحصة العربية: {pct_ar:.1f}%", f"النمو: {yr_growth:+.0f}%"],
            }
            self._bullet_box(slide, self._tx("obs", lang),
                             bullets_raw.get(lang, bullets_raw["fr"]),
                             9.3, 1.3, 3.7, 5.5, lang)
        else:
            by_yr = df.groupby("publication_year").size().reset_index(name="total")
            hdrs  = [self._tx("lbl_year", lang), self._tx("lbl_total", lang)]
            rows  = [[str(int(r.publication_year)), f"{int(r.total):,}"] for _, r in by_yr.iterrows()]
            self._table(slide, hdrs, rows, 0.5, 1.3, 12.3, 5.5, lang)

    def _slide_temporal(self, prs, df, stats, lang):
        slide = self._blank(prs)
        self._header(slide, self._tx("ppt_s2", lang), lang)

        yr_growth= stats.get("yr_growth", 0)
        yr_min   = stats.get("yr_min", "")
        yr_max   = stats.get("yr_max", "")
        pct_ar   = stats.get("pct_ar", 0)
        covid_d  = stats.get("covid_d", 0)
        med_cit  = stats.get("med_cit", 0)

        fig_path = self._get_fig_path("temporal_overview")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 8.5, 5.5)
            bullets_raw = {
                "fr": ([f"Croissance {yr_growth:+.0f}% ({yr_min}→{yr_max})", f"Part arabe : {pct_ar:.1f}%"]
                       + ([f"Rupture 2020 : +{covid_d:.0f}% (COVID)"] if covid_d > 40 else [])
                       + [f"Médiane citations : {med_cit:.0f}"]),
                "en": ([f"Growth {yr_growth:+.0f}% ({yr_min}→{yr_max})", f"Arabic share: {pct_ar:.1f}%"]
                       + ([f"2020 break: +{covid_d:.0f}% (COVID)"] if covid_d > 40 else [])
                       + [f"Citation median: {med_cit:.0f}"]),
                "ar": ([f"النمو {yr_growth:+.0f}% ({yr_min}→{yr_max})", f"الحصة العربية: {pct_ar:.1f}%"]
                       + ([f"انكسار 2020: +{covid_d:.0f}%"] if covid_d > 40 else [])
                       + [f"وسيط الاستشهادات: {med_cit:.0f}"]),
            }
            self._bullet_box(slide, self._tx("obs", lang),
                             bullets_raw.get(lang, bullets_raw["fr"]),
                             9.3, 1.3, 3.7, 5.5, lang)
        else:
            self._txt(slide, self._tx("fig_na", lang),
                      4.5, 3.5, 4.3, 1.0, 18, color=GRAY_MID, lang=lang, align="C")

    def _slide_geography_multi(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s3', lang)} — Comparaison",
                  "en": f"{self._tx('ppt_s3', lang)} — Comparison",
                  "ar": f"{self._tx('ppt_s3', lang)} — مقارنة"}
        self._header(slide, titles.get(lang, titles["en"]), lang)

        top_region     = stats.get("top_region", "")
        top_region_pct = stats.get("top_region_pct", 0)
        ratio          = stats.get("ratio", 0)

        fig_path = self._get_fig_path("region_multi")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 8.5, 5.5)
            bullets_raw = {
                "fr": [f"Région leader : {top_region}", f"Part : {top_region_pct:.1f}%", f"Écart citations : {ratio:.1f}×"],
                "en": [f"Leading region: {top_region}", f"Share: {top_region_pct:.1f}%", f"Citation gap: {ratio:.1f}×"],
                "ar": [f"المنطقة الرائدة: {top_region}", f"الحصة: {top_region_pct:.1f}%", f"فجوة الاستشهادات: {ratio:.1f}×"],
            }
            self._bullet_box(slide, self._tx("analysis", lang),
                             bullets_raw.get(lang, bullets_raw["fr"]),
                             9.3, 1.3, 3.7, 5.5, lang)
        else:
            by_reg = df.groupby("region").size().reset_index(name="total").sort_values("total", ascending=False)
            hdrs  = [self._tx("lbl_region", lang), self._tx("lbl_total", lang)]
            rows  = [[_rtl(_safe_str(r.region), lang), f"{int(r.total):,}"] for _, r in by_reg.iterrows()]
            self._table(slide, hdrs, rows, 0.5, 1.3, 12.3, 5.5, lang)

    def _slide_geography_heatmap(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s3', lang)} — Heatmap",
                  "en": f"{self._tx('ppt_s3', lang)} — Heatmap",
                  "ar": f"{self._tx('ppt_s3', lang)} — خريطة حرارية"}
        self._header(slide, titles.get(lang, titles["en"]), lang)
        fig_path = self._get_fig_path("region_heatmap")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 12.3, 5.5)
        else:
            self._txt(slide, self._tx("fig_na", lang),
                      4.5, 3.5, 4.3, 1.0, 18, color=GRAY_MID, lang=lang, align="C")

    def _slide_topics_dist(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s4', lang)} — Distribution",
                  "en": f"{self._tx('ppt_s4', lang)} — Distribution",
                  "ar": f"{self._tx('ppt_s4', lang)} — توزيع"}
        self._header(slide, titles.get(lang, titles["en"]), lang)

        top_topic     = stats.get("top_topic", "")
        top_topic_pct = stats.get("top_topic_pct", 0)

        fig_path = self._get_fig_path("topic_dist")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 8.5, 5.5)
            bullets_raw = {
                "fr": [f"Thématiques : {df['primary_topic'].nunique()}", f"Dominante : {top_topic} ({top_topic_pct:.1f}%)"],
                "en": [f"Topics: {df['primary_topic'].nunique()}", f"Dominant: {top_topic} ({top_topic_pct:.1f}%)"],
                "ar": [f"الموضوعات: {df['primary_topic'].nunique()}", f"المهيمن: {top_topic} ({top_topic_pct:.1f}%)"],
            }
            self._bullet_box(slide, self._tx("obs", lang),
                             bullets_raw.get(lang, bullets_raw["fr"]),
                             9.3, 1.3, 3.7, 5.5, lang)
        else:
            by_top = df.groupby("primary_topic").size().reset_index(name="total").sort_values("total", ascending=False).head(10)
            hdrs  = [self._tx("lbl_topic", lang), self._tx("lbl_total", lang)]
            rows  = [[_rtl(_safe_str(r.primary_topic), lang), f"{int(r.total):,}"] for _, r in by_top.iterrows()]
            self._table(slide, hdrs, rows, 0.5, 1.3, 12.3, 5.5, lang)

    def _slide_topics_evolution(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s4', lang)} — Évolution",
                  "en": f"{self._tx('ppt_s4', lang)} — Evolution",
                  "ar": f"{self._tx('ppt_s4', lang)} — تطور"}
        self._header(slide, titles.get(lang, titles["en"]), lang)
        fig_path = self._get_fig_path("topic_evo")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 12.3, 5.5)
        else:
            self._txt(slide, self._tx("fig_na", lang),
                      4.5, 3.5, 4.3, 1.0, 18, color=GRAY_MID, lang=lang, align="C")

    def _slide_citation_dist(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s5', lang)} — Distribution",
                  "en": f"{self._tx('ppt_s5', lang)} — Distribution",
                  "ar": f"{self._tx('ppt_s5', lang)} — توزيع"}
        self._header(slide, titles.get(lang, titles["en"]), lang)

        med_cit = stats.get("med_cit", 0)
        avg_cit = stats.get("avg_cit", 0)
        zero_p  = stats.get("zero_p", 0)

        fig_path = self._get_fig_path("citation_dist")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 8.5, 5.5)
            bullets_raw = {
                "fr": [f"Médiane : {med_cit:.0f} citations", f"Moyenne : {avg_cit:,.0f}", f"Sans citation : {zero_p:.0f}%"],
                "en": [f"Median: {med_cit:.0f} citations", f"Mean: {avg_cit:,.0f}", f"Zero-citation: {zero_p:.0f}%"],
                "ar": [f"الوسيط: {med_cit:.0f} استشهادات", f"المتوسط: {avg_cit:,.0f}", f"بدون استشهادات: {zero_p:.0f}%"],
            }
            self._bullet_box(slide, self._tx("obs", lang),
                             bullets_raw.get(lang, bullets_raw["fr"]),
                             9.3, 1.3, 3.7, 5.5, lang)
        else:
            self._txt(slide, self._tx("fig_na", lang),
                      4.5, 3.5, 4.3, 1.0, 18, color=GRAY_MID, lang=lang, align="C")

    def _slide_citation_violin(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s5', lang)} — Violin Plot",
                  "en": f"{self._tx('ppt_s5', lang)} — Violin Plot",
                  "ar": f"{self._tx('ppt_s5', lang)} — مخطط كمان"}
        self._header(slide, titles.get(lang, titles["en"]), lang)
        fig_path = self._get_fig_path("citation_violin")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 12.3, 5.5)
        else:
            self._txt(slide, self._tx("fig_na", lang),
                      4.5, 3.5, 4.3, 1.0, 18, color=GRAY_MID, lang=lang, align="C")

    def _slide_citation_gap(self, prs, df, stats, lang):
        slide = self._blank(prs)
        titles = {"fr": f"{self._tx('ppt_s5', lang)} — Écart Annuel",
                  "en": f"{self._tx('ppt_s5', lang)} — Annual Gap",
                  "ar": f"{self._tx('ppt_s5', lang)} — الفجوة السنوية"}
        self._header(slide, titles.get(lang, titles["en"]), lang)

        ratio  = stats.get("ratio", 0)
        intl_c = stats.get("intl_c", 0)
        ar_c   = stats.get("ar_c", 0)

        fig_path = self._get_fig_path("citation_gap")
        if fig_path and fig_path.exists():
            self._img(slide, fig_path, 0.5, 1.3, 8.5, 5.5)
            bullets_raw = {
                "fr": [f"Écart citations : {ratio:.1f}×", f"Intl : {intl_c:,.0f} cit./article", f"Arabe : {ar_c:,.0f} cit./article"],
                "en": [f"Citation gap: {ratio:.1f}×", f"Intl: {intl_c:,.0f} cit./article", f"Arabic: {ar_c:,.0f} cit./article"],
                "ar": [f"فجوة الاستشهادات: {ratio:.1f}×", f"دولي: {intl_c:,.0f} استشهاد/مقالة", f"عربي: {ar_c:,.0f} استشهاد/مقالة"],
            }
            self._bullet_box(slide, self._tx("obs", lang),
                             bullets_raw.get(lang, bullets_raw["fr"]),
                             9.3, 1.3, 3.7, 5.5, lang)
        else:
            self._txt(slide, self._tx("fig_na", lang),
                      4.5, 3.5, 4.3, 1.0, 18, color=GRAY_MID, lang=lang, align="C")

    def _slide_recommendations(self, prs, stats, lang):
        slide = self._blank(prs)
        self._header(slide, self._tx("ppt_s7", lang), lang)

        y = 1.25
        for rec in stats.get("recommendations", []):
            self._rect(slide, 0.35, y, 12.65, 1.85, GREEN_BG)
            self._rect(slide, 0.35, y, 0.12, 1.85, GOLD)
            self._rect(slide, 0.47, y, 1.3, 1.85, GREEN_DARK)
            self._txt(slide, _safe_str(rec.get("icon", "R")),
                      0.47, y+0.60, 1.3, 0.75, 20, bold=True, color=WHITE, lang=lang, align="C")

            title_clean = strip_html_tags(_safe_str(rec["title"]))
            body_clean  = strip_html_tags(_safe_str(rec["body"]))

            align_tb = "R" if lang == "ar" else "L"
            self._txt(slide, _rtl(title_clean, lang), 1.90, y+0.10, 10.9, 0.50,
                      17, bold=True, color=GREEN_DARK, lang=lang, align=align_tb)
            self._txt_wrap(slide, _rtl(body_clean, lang), 1.90, y+0.55, 10.9, 0.90,
                           13, color=DARK, lang=lang, align=align_tb)

            if rec.get("metric"):
                metric_clean = strip_html_tags(_safe_str(rec["metric"]))
                self._txt(slide, f"📊 {_rtl(metric_clean, lang)}", 1.90, y+1.48, 10.9, 0.30,
                          11, color=GOLD, lang=lang, align=align_tb)
            y += 2.0

    def _slide_closing(self, prs, lang):
        slide = self._blank(prs)
        self._bg(slide, GREEN_DARK)
        self._rect(slide, 0, 0, 0.55, 7.5, GOLD)
        self._rect(slide, 0.55, 5.2, 12.78, 0.07, GOLD)
        self._add_logo(slide, Inches(5.9), Inches(0.6), height=Inches(1.3))

        self._txt(slide, self._tx("ppt_thanks", lang), 0, 2.2, 13.33, 0.75,
                  40, bold=True, color=WHITE, lang=lang, align="C")
        self._txt(slide, self._tx("ppt_org", lang), 0, 3.1, 13.33, 0.48,
                  20, color=GOLD, lang=lang, align="C")
        self._txt(slide, "ScienceHub — Multi-Agent Analytics", 0, 3.6, 13.33, 0.38,
                  14, color=GOLD_LIGHT, lang=lang, align="C")
        self._txt(slide, datetime.now().strftime("%d/%m/%Y"), 0, 4.2, 13.33, 0.38,
                  14, color=GRAY_MID, lang=lang, align="C")

    # ══════════════════════════════════════════════════════════════════════
    # HELPERS VISUELS
    # ══════════════════════════════════════════════════════════════════════

    def _blank(self, prs):
        return prs.slides.add_slide(prs.slide_layouts[6])

    def _bg(self, slide, hex_color):
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = _rgb(hex_color)

    def _rect(self, slide, x, y, w, h, hex_color):
        shp = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
        shp.fill.solid()
        shp.fill.fore_color.rgb = _rgb(hex_color)
        shp.line.fill.background()

    def _txt(self, slide, text: str, x: float, y: float, w: float, h: float,
             size: float, bold: bool = False, color: str = DARK,
             lang: str = "fr", align: str = "L") -> None:
        """
        Zone de texte avec RTL natif via XML.
        FIX v7.1 : _pp_align() corrigé pour ne pas écraser "C" en arabe.
        """
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.clear()

        p = tf.paragraphs[0]
        p.alignment = self._pp_align(align, lang)

        run = p.add_run()
        run.text = _safe_str(text)
        run.font.size      = Pt(size)
        run.font.bold      = bold
        run.font.color.rgb = _rgb(color)
        run.font.name      = self._font_for(lang)

        _set_rtl_paragraph(p, lang)
        _set_rtl_run(run, lang, self._ar_font)

    def _txt_wrap(self, slide, text: str, x: float, y: float, w: float, h: float,
                  size: float, color: str = DARK, lang: str = "fr",
                  align: str = "L") -> None:
        """Zone de texte wrappée avec RTL."""
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.clear()

        p = tf.paragraphs[0]
        p.alignment = self._pp_align(align, lang)

        run = p.add_run()
        run.text = _safe_str(text)
        run.font.size      = Pt(size)
        run.font.color.rgb = _rgb(color)
        run.font.name      = self._font_for(lang)

        _set_rtl_paragraph(p, lang)
        _set_rtl_run(run, lang, self._ar_font)

    def _header(self, slide, title: str, lang: str) -> None:
        """Header de section."""
        self._rect(slide, 0, 0, 13.33, 1.15, GREEN_DARK)
        self._rect(slide, 0, 1.1, 13.33, 0.07, GOLD)

        title_align = "R" if lang == "ar" else "L"
        self._txt(slide, title, 0.4, 0.16, 11.5, 0.85,
                  26, bold=True, color=WHITE, lang=lang, align=title_align)

        org = self._tx("ppt_org", lang)
        org_align = "L" if lang == "ar" else "R"
        self._txt(slide, org, 11.2, 0.25, 1.9, 0.45,
                  13, color=GOLD, lang=lang, align=org_align)

    def _kpi_card(self, slide, value, label, x, y, hex_color, lang):
        self._rect(slide, x, y, 3.0, 3.0, GREEN_BG)
        self._rect(slide, x, y, 3.0, 0.2, hex_color)
        self._txt(slide, value, x+0.1, y+1.2, 2.8, 1.2,
                  36, bold=True, color=hex_color, lang=lang, align="C")
        label_short = label[:22] + "..." if len(label) > 22 else label
        self._txt(slide, label_short, x+0.1, y+2.5, 2.8, 0.5,
                  13, color=DARK, lang=lang, align="C")

    def _table(self, slide, headers, rows, x, y, w, h, lang="fr"):
        """
        FIX v7.1 : paramètre lang ajouté pour aligner les cellules correctement.
        """
        nr = len(rows) + 1
        nc = len(headers)
        tbl = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(h)).table

        cell_align = PP_ALIGN.RIGHT if lang == "ar" else PP_ALIGN.LEFT

        for j, hdr in enumerate(headers):
            cell = tbl.cell(0, j)
            cell.text = str(hdr)
            for para in cell.text_frame.paragraphs:
                para.alignment = PP_ALIGN.CENTER
                for run in para.runs:
                    run.font.size      = Pt(14)
                    run.font.bold      = True
                    run.font.color.rgb = _rgb(WHITE)
                    run.font.name      = self._font_for(lang)
                _set_rtl_paragraph(para, lang)
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(GREEN_DARK)

        for i, row in enumerate(rows, 1):
            bg = GREEN_BG if i % 2 == 0 else WHITE
            for j, val in enumerate(row):
                cell = tbl.cell(i, j)
                cell.text = str(val)
                for para in cell.text_frame.paragraphs:
                    para.alignment = cell_align
                    for run in para.runs:
                        run.font.size      = Pt(12)
                        run.font.color.rgb = _rgb(DARK)
                        run.font.name      = self._font_for(lang)
                    _set_rtl_paragraph(para, lang)
                cell.fill.solid()
                cell.fill.fore_color.rgb = _rgb(bg)

    def _img(self, slide, path, x, y, w, h) -> bool:
        if path is None or not path.exists():
            return False
        try:
            img = PILImage.open(path).convert("RGB")
            tmp = io.BytesIO(); img.save(tmp, "JPEG", quality=92); tmp.seek(0)
            slide.shapes.add_picture(tmp, Inches(x), Inches(y), Inches(w), Inches(h))
            return True
        except Exception as e:
            logger.warning(f"⚠️ Image {path.name}: {e}")
            return False

    def _bullet_box(self, slide, title: str, bullets: list,
                    x: float, y: float, w: float, h: float, lang: str) -> None:
        """
        ✅ v7.2 : SANS PUCES.
        Affiche une liste simple de textes, alignés correctement.
        """
        from pptx.util import Pt
        
        # 1. Titre
        self._rect(slide, x, y, w, 0.05, GREEN_MID)
        title_align = "R" if lang == "ar" else "L"
        self._txt(slide, title, x, y+0.06, w, 0.45,
                  15, bold=True, color=GREEN_DARK, lang=lang, align=title_align)

        # 2. Zone de texte pour la liste
        tb = slide.shapes.add_textbox(Inches(x), Inches(y+0.55), Inches(w), Inches(h-0.65))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.clear()

        for i, b in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_before = Pt(6)  # Un peu plus d'espace entre les lignes
            
            # Alignement
            p.alignment = PP_ALIGN.RIGHT if lang == "ar" else PP_ALIGN.LEFT

            run = p.add_run()
            b_clean = strip_html_tags(_safe_str(b))
            
            # ✅ JUSTE LE TEXTE (plus de puce)
            if lang == "ar":
                run.text = _reshape_bidi(b_clean)
            else:
                run.text = b_clean

            run.font.size      = Pt(13)
            run.font.color.rgb = _rgb(DARK)
            run.font.name      = self._font_for(lang)

            # RTL settings
            _set_rtl_paragraph(p, lang)           
            _set_rtl_run(run, lang, self._ar_font)

    def _get_fig_path(self, key: str) -> Optional[Path]:
        name = self.figure_map.get(key, key)
        for ext in ("png", "svg"):
            p = self.figures_dir / f"{name}.{ext}"
            if p.exists():
                return p
        return None

    def _add_logo(self, slide, left, top, height=None, width=None) -> None:
        if not self.logo_path or not self.logo_path.exists():
            return
        try:
            img = PILImage.open(self.logo_path).convert("RGBA")
            tmp = io.BytesIO(); img.save(tmp, "PNG", quality=95); tmp.seek(0)
            kw = {}
            if height: kw["height"] = height
            if width:  kw["width"]  = width
            slide.shapes.add_picture(tmp, left, top, **kw)
        except Exception as e:
            logger.warning(f"⚠️ Logo: {e}")