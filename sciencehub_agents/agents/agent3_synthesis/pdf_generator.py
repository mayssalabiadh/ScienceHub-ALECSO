"""
pdf_generator.py — Génération PDF via ReportLab (FR/EN/AR) — v10.1 (FIX ARABE)
Agent 3 — ScienceHub ALECSO
Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, List

import pandas as pd
from reportlab.lib import colors as rl
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, Image as RLImage, PageTemplate, Frame
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage
import yaml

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
# POLICES ARABES — ordre de préférence (FIX v10.1)
# ══════════════════════════════════════════════════════════════════════════════
_BASE_DIR = Path(__file__).resolve().parent.parent.parent  # sciencehub_agents/
_FONTS_DIR = _BASE_DIR / "utils" / "fonts"

ARABIC_FONT_CANDIDATES = [
    (
        "Amiri", "Amiri-Bold",
        [
            str(_FONTS_DIR / "Amiri-Regular.ttf"),
            "assets/fonts/Amiri-Regular.ttf",
            "utils/fonts/Amiri-Regular.ttf",
        ],
        [
            str(_FONTS_DIR / "Amiri-Bold.ttf"),
            "assets/fonts/Amiri-Bold.ttf",
            "utils/fonts/Amiri-Bold.ttf",
        ],
    ),
    (
        "NotoNaskhArabic", "NotoNaskhArabic-Bold",
        [
            str(_FONTS_DIR / "NotoNaskhArabic-Regular.ttf"),
            "assets/fonts/NotoNaskhArabic-Regular.ttf",
        ],
        [
            str(_FONTS_DIR / "NotoNaskhArabic-Bold.ttf"),
            "assets/fonts/NotoNaskhArabic-Bold.ttf",
        ],
    ),
    (
        "DejaVuSans", "DejaVuSans-Bold",
        [
            str(_FONTS_DIR / "DejaVuSans.ttf"),
            "assets/fonts/DejaVuSans.ttf",
        ],
        [
            str(_FONTS_DIR / "DejaVuSans-Bold.ttf"),
            "assets/fonts/DejaVuSans-Bold.ttf",
        ],
    ),
]


def _resolve_font() -> Tuple[str, str]:
    """Enregistre la meilleure police arabe disponible."""
    logger.info("🔍 Recherche police arabe...")
    
    for reg_name, bold_name, reg_paths, bold_paths in ARABIC_FONT_CANDIDATES:
        reg_path = next((p for p in reg_paths if Path(p).exists()), None)
        if reg_path is None:
            logger.debug(f"⚠️ {reg_name}: aucun chemin trouvé parmi {reg_paths}")
            continue
            
        bold_path = next((p for p in bold_paths if Path(p).exists()), reg_path)
        logger.info(f"✓ Trouvé : {reg_name} depuis {reg_path}")
        
        try:
            if reg_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(reg_name, str(reg_path)))
            if bold_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
            
            # Vérification support arabe
            font_obj = pdfmetrics.getFont(reg_name)
            logger.info(f"✅ {reg_name} enregistré avec succès")
            return reg_name, bold_name
            
        except Exception as e:
            logger.error(f"❌ Échec enregistrement {reg_name}: {e}")
            continue
    
    logger.error("❌ AUCUNE police arabe chargée — fallback Helvetica (rendu arabe cassé)")
    return "Helvetica", "Helvetica-Bold"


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


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS BIDI / RTL (FIX v10.1)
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
    """
    Applique arabic_reshaper + python-bidi.
    Utilisé uniquement pour canvas.drawString() dans _header_footer
    (rendu bas niveau qui n'a pas de moteur bidi).
    """
    if not text or not text.strip():
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except ImportError:
        logger.warning("⚠️ pip install arabic-reshaper python-bidi")
        return text
    except Exception as e:
        logger.warning(f"⚠️ bidi error: {e}")
        return text

def _rtl(text: str, lang: str) -> str:
    """
    RTL pour texte BRUT destiné à canvas.drawString().
    N'applique bidi que si lang=='ar'.
    """
    if not text:
        return _safe_str(text)
    s = _safe_str(text)
    if lang != "ar":
        return s
    return _reshape_bidi(s)


def _make_ar_paragraph(text: str, style: ParagraphStyle, lang: str) -> Paragraph:
    """
    FIX v10.2 : Pipeline arabe CORRECT — NE PAS combiner get_display() + bidi="1"
    
    Pour l'arabe :
      1. Split texte / balises HTML ReportLab
      2. Sur texte brut : reshape() + get_display() → ordre visuel RTL
      3. PAS de <para bidi="1"> : le texte est DÉJÀ en ordre visuel
      4. Le style a alignment=TA_RIGHT + wordWrap="RTL"
    
    Pour FR/EN : Paragraph standard.
    """
    safe_text = _safe_str(text)

    if lang != "ar":
        return Paragraph(safe_text, style)

    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        # Split pour préserver les balises HTML ReportLab
        parts = re.split(r'(<[^>]+>)', safe_text)
        result_parts = []

        for part in parts:
            if part.startswith("<"):
                # Balises HTML → inchangées (<b>, <br/>, <i>, etc.)
                result_parts.append(part)
            elif part.strip():
                # Texte arabe : reshape + get_display = ordre visuel final
                reshaped = arabic_reshaper.reshape(part)
                result_parts.append(get_display(reshaped))
            else:
                result_parts.append(part)  # espaces

        final_text = "".join(result_parts)
        
        # ✅ CRITIQUE : PAS de <para bidi="1"> — le texte est déjà pré-traité !
        # ❌ <para bidi="1"> + get_display() = double traitement = texte cassé

    except ImportError as e:
        logger.error(f"❌ MISSING DEPENDENCY: pip install arabic-reshaper python-bidi — {e}")
        return Paragraph(text, style)  # fallback brut
    except Exception as e:
        logger.error(f"❌ BIDI PROCESSING ERROR: {e}")
        return Paragraph(text, style)

    try:
        return Paragraph(final_text, style)
    except Exception as e:
        logger.error(f"❌ Paragraph creation failed: {e}")
        return Paragraph(safe_text, style)


# ══════════════════════════════════════════════════════════════════════════════
# TRADUCTIONS STATIQUES
# ══════════════════════════════════════════════════════════════════════════════
_TRANSLATIONS: dict[str, dict[str, str]] = {
    "pdf_title": {
        "fr": "Analyse du Corpus Scientifique Arabophone",
        "en": "Arabic Scientific Corpus Analysis",
        "ar": "تحليل المجموعة العلمية العربية",
    },
    "pdf_subtitle": {
        "fr": "Rapport Analytique — ScienceHub ALECSO",
        "en": "Analytical Report — ScienceHub ALECSO",
        "ar": "تقرير تحليلي — ScienceHub ألكسو",
    },
    "pdf_org":      {"fr": "ALECSO",  "en": "ALECSO",  "ar": "ألكسو"},
    "pdf_org_full": {
        "fr": "Organisation Arabe pour l'Éducation, la Culture et les Sciences",
        "en": "Arab Organisation for Education, Culture and Science",
        "ar": "المنظمة العربية للتربية والثقافة والعلوم",
    },
    "pdf_filters":  {"fr": "Filtres",               "en": "Filters",             "ar": "المرشحات"},
    "pdf_kpi":      {"fr": "Indicateurs Clés",       "en": "Key Indicators",      "ar": "المؤشرات الرئيسية"},
    "pdf_overview": {"fr": "Vue d'ensemble",         "en": "Overview",            "ar": "نظرة عامة"},
    "pdf_pub":      {"fr": "Publications Annuelles", "en": "Annual Publications", "ar": "المنشورات السنوية"},
    "pdf_geo":      {"fr": "Analyse Géographique",   "en": "Geographic Analysis", "ar": "التحليل الجغرافي"},
    "pdf_topic":    {"fr": "Analyse Thématique",     "en": "Thematic Analysis",   "ar": "التحليل الموضوعي"},
    "pdf_impact":   {"fr": "Impact & Citations",     "en": "Impact & Citations",  "ar": "التأثير والاستشهادات"},
    "pdf_reco":     {"fr": "Recommandations",        "en": "Recommendations",     "ar": "التوصيات"},
    "pdf_gen_by": {
        "fr": "Généré par ScienceHub ALECSO — Agent 3",
        "en": "Generated by ScienceHub ALECSO — Agent 3",
        "ar": "تم الإنشاء بواسطة ScienceHub ألكسو — العميل 3",
    },
    "lbl_year":    {"fr": "Année",         "en": "Year",       "ar": "السنة"},
    "lbl_total":   {"fr": "Total",         "en": "Total",      "ar": "الإجمالي"},
    "lbl_arabic":  {"fr": "Arabophone",    "en": "Arabic",     "ar": "عربي"},
    "lbl_pct":     {"fr": "% Arabophone", "en": "% Arabic",   "ar": "% عربي"},
    "lbl_cit_moy": {"fr": "Cit. moy.",    "en": "Avg cit.",   "ar": "متوسط الاستشهادات"},
    "lbl_cit_med": {"fr": "Méd. cit.",    "en": "Med. cit.",  "ar": "وسيط الاستشهادات"},
    "lbl_region":  {"fr": "Région",       "en": "Region",     "ar": "المنطقة"},
    "lbl_topic":   {"fr": "Thématique",   "en": "Topic",      "ar": "الموضوع"},
    "kpi_total":   {"fr": "Articles analysés",  "en": "Articles analysed",  "ar": "المقالات المُحلَّلة"},
    "kpi_arabic":  {"fr": "Arabophones",         "en": "Arabic pubs",        "ar": "المنشورات العربية"},
    "kpi_intl":    {"fr": "Internationales",     "en": "International",      "ar": "الدولية"},
    "kpi_cit":     {"fr": "Citations moy.",      "en": "Avg citations",      "ar": "متوسط الاستشهادات"},
    "kpi_zero":    {"fr": "Sans citation",       "en": "Zero citations",     "ar": "بدون استشهادات"},
    "kpi_authors": {"fr": "Auteurs/article",     "en": "Authors/article",    "ar": "مؤلفون/مقالة"},
    "sources":     {"fr": "Sources",             "en": "Sources",            "ar": "المصادر"},
    "no_data":     {"fr": "Aucune donnée",       "en": "No data",            "ar": "لا توجد بيانات"},
    "page":        {"fr": "Page",   "en": "Page",   "ar": "صفحة"},
    "facts":       {"fr": "Faits clés", "en": "Key Facts",  "ar": "حقائق رئيسية"},
    "conclusion":  {"fr": "Conclusion", "en": "Conclusion", "ar": "الخاتمة"},
    "observations":{"fr": "Observations", "en": "Observations", "ar": "ملاحظات"},
    "topic_full_title": {
        "fr": "Analyse Thématique — Tableau Complet",
        "en": "Thematic Analysis — Full Table",
        "ar": "التحليل الموضوعي — جدول كامل",
    },
}
# Dictionnaires de base (régions/thématiques courantes)
_REGION_BASE = {
    "International": "دولي",
    "Maghreb": "المغرب العربي",
    "Mashreq": "المشرق",
    "Gulf": "الخليج",
    "Levant": "بلاد الشام",
}

_TOPIC_BASE = {
    "General Research": "بحث عام",
    "Named Entity Recognition": "التعرف على الكيانات المسماة",
    "Large Language Models": "نماذج اللغة الكبيرة",
    "Sentiment Analysis": "تحليل المشاعر",
    "Machine Translation": "الترجمة الآلية",
    "Question Answering": "الإجابة على الأسئلة",
    "Dialect Processing": "معالجة اللهجات",
    "Speech Recognition": "التعرف على الكلام",
    "Educational Technology": "تكنولوجيا التعليم",
    "Text Classification": "تصنيف النصوص",
    "Information Extraction": "استخراج المعلومات",
}

# Cache dynamique (se remplit automatiquement)
_region_cache = {}
_topic_cache = {}


def _translate_region(region: str, lang: str) -> str:
    """Traduction dynamique de région avec cache."""
    if lang != "ar":
        return region  # Pas de traduction pour FR/EN
    
    # Vérifier cache
    if region in _region_cache:
        return _region_cache[region]
    
    # Vérifier dictionnaire de base
    if region in _REGION_BASE:
        translation = _REGION_BASE[region]
        _region_cache[region] = translation
        return translation
    
    # Fallback dynamique : garder le texte original mais l'ajouter au cache
    # pour les prochaines occurrences
    _region_cache[region] = region
    return region


def _translate_topic(topic: str, lang: str) -> str:
    """Traduction dynamique de thématique avec cache."""
    if lang != "ar":
        return topic  # Pas de traduction pour FR/EN
    
    # Vérifier cache
    if topic in _topic_cache:
        return _topic_cache[topic]
    
    # Vérifier dictionnaire de base
    if topic in _TOPIC_BASE:
        translation = _TOPIC_BASE[topic]
        _topic_cache[topic] = translation
        return translation
    
    # Fallback : garder le texte original
    _topic_cache[topic] = topic
    return topic


def _tx(key: str, lang: str) -> str:
    """
    Traduction statique.
    FIX v10 : pour l'arabe, pas de fallback vers le français.
    Fallback arabe = clé brute (évite tout mélange AR+FR).
    """
    entry = _TRANSLATIONS.get(key, {})
    if lang == "ar":
        val = entry.get("ar") or key
    else:
        val = entry.get(lang) or entry.get("fr") or key
    return _safe_str(val)


# ══════════════════════════════════════════════════════════════════════════════
# CLASSE PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════

class PDFGenerator:
    """Génère des rapports PDF professionnels via ReportLab — FR / EN / AR (RTL v10.1)."""

    def __init__(self, config: dict, output_dir: Path, translator=None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.t = translator
        self.org = config.get("generation", {}).get("organization", "ALECSO")
        self.logo_path = get_logo_path()
        self._ar_font, self._ar_font_bold = _resolve_font()
        trans_path = Path(config.get("translations_path", "config/translations.yaml"))
        self.translations = self._load_translations(trans_path)

        figures_dir_cfg = config.get("inputs", {}).get("figures_dir")
        self.figures_dir = (
            Path(figures_dir_cfg) if figures_dir_cfg
            else Path(__file__).parent.parent.parent / "outputs" / "agent2" / "figures"
        )

        self.figure_map = {
            "pub_year":          "publications_per_year",
            "topic_dist":        "topics_distribution",
            "temporal_overview": "temporal_trends_overview",
            "arabic_intl_trend": "arabic_vs_international_trend",
            "region_heatmap":    "topics_by_region",
            "region_multi":      "region_comparison",
            "citation_violin":   "citation_violin_region",
            "citation_gap":      "annual_citation_gap",
            "citation_dist":     "citation_distribution",
            "source_dist":       "source_distribution",
            "topic_evo":         "topic_trends",
        }

    def _load_translations(self, path: Path) -> dict:
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return _TRANSLATIONS

    # ─── Polices selon langue ─────────────────────────────────────────────
    def _font(self, lang: str) -> str:
        return self._ar_font if lang == "ar" else "Helvetica"

    def _font_bold(self, lang: str) -> str:
        return self._ar_font_bold if lang == "ar" else "Helvetica-Bold"

    # ─── Styles ReportLab ─────────────────────────────────────────────────
    def _make_styles(self, lang: str) -> dict:
        fn      = self._font(lang)
        fn_bold = self._font_bold(lang)
        align   = TA_RIGHT if lang == "ar" else TA_JUSTIFY
        align_c = TA_CENTER
        align_l_or_r = TA_RIGHT if lang == "ar" else TA_LEFT

        RL_GREEN = rl.HexColor(GREEN_DARK)
        RL_GMID  = rl.HexColor(GREEN_MID)
        RL_GOLD  = rl.HexColor(GOLD)
        RL_DARK  = rl.HexColor(DARK)
        RL_GRAY  = rl.HexColor(GRAY_MID)

        # ✅ FIX ARABE : wordWrap="RTL" aide ReportLab à gérer le rendu
        extra_ar = {"wordWrap": "RTL"} if lang == "ar" else {}

        return {
            "section_title": ParagraphStyle(
                "ST", fontSize=18, textColor=RL_GREEN,
                fontName=fn_bold, spaceAfter=10, spaceBefore=14,
                alignment=align_l_or_r,
                **extra_ar,  # ← Ajouté
            ),
            "subsection_title": ParagraphStyle(
                "SST", fontSize=14, textColor=RL_GMID,
                fontName=fn_bold, spaceAfter=8, spaceBefore=12,
                alignment=align_l_or_r,
                **extra_ar,
            ),
            "body": ParagraphStyle(
                "B", fontSize=11, leading=18, spaceAfter=10,
                alignment=align, textColor=RL_DARK, fontName=fn,
                **extra_ar,  # ← Critique pour l'arabe
            ),
            "cap": ParagraphStyle(
                "C", fontSize=9, textColor=RL_GRAY,
                alignment=align_c, spaceAfter=8, fontName=fn,
                **extra_ar,
            ),
            "fig_cap": ParagraphStyle(
                "FC", fontSize=9, textColor=RL_GRAY,
                alignment=align_c, spaceAfter=12, leading=14, fontName=fn,
                **extra_ar,
            ),
            "cover_org": ParagraphStyle(
                "CO", fontSize=18, textColor=RL_GOLD,
                fontName=fn_bold, alignment=align_c, spaceAfter=8, letterSpacing=2,
            ),
            "cover_title": ParagraphStyle(
                "CT", fontSize=26, textColor=rl.white,
                fontName=fn_bold, spaceAfter=10, alignment=align_c, leading=32,
            ),
            "cover_sub": ParagraphStyle(
                "CS", fontSize=14, textColor=rl.white,
                fontName=fn, alignment=align_c, spaceAfter=6, leading=18,
            ),
            "cover_footer": ParagraphStyle(
                "CF", fontSize=10, textColor=RL_GRAY,
                fontName=fn, alignment=align_c, spaceAfter=6,
            ),
            "rec_title": ParagraphStyle(
                "RT", fontSize=11, fontName=fn_bold, textColor=RL_GREEN,
                alignment=align_l_or_r,
            ),
            "rec_body": ParagraphStyle(
                "RB", fontSize=10, leading=16, spaceAfter=8,
                alignment=align, textColor=rl.HexColor(DARK), fontName=fn,
            ),
            "rec_metric": ParagraphStyle(
                "RM", fontSize=9, textColor=RL_GOLD,
                leftIndent=0 if lang == "ar" else 10, spaceAfter=10, fontName=fn,
                alignment=align_l_or_r,
            ),
        }

    # ─── Helper principal : crée un Paragraph RTL-safe ────────────────────
    def _p(self, text: str, style: ParagraphStyle, lang: str = "fr") -> Paragraph:
        return _make_ar_paragraph(_safe_str(text), style, lang)

    def _tx(self, key: str, lang: str) -> str:
        return _tx(key, lang)

    # ─── Pages ───────────────────────────────────────────────────────────
    def _cover_page(self, story, stats, filters_txt, lang, W, sty, colors):
        RL_GREEN, RL_GMID, RL_GOLD, RL_DARK, RL_GRAY, RL_LIGHT, RL_WHITE = colors

        if self.logo_path and self.logo_path.exists():
            try:
                img = PILImage.open(self.logo_path).convert("RGBA")
                tmp = io.BytesIO(); img.save(tmp, "PNG", quality=95); tmp.seek(0)
                logo = RLImage(tmp, width=4*cm, height=4*cm)
                lt = Table([[logo]], colWidths=[4*cm])
                lt.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
                story.append(lt)
                story.append(Spacer(1, 1*cm))
            except Exception as e:
                logger.warning(f"⚠️ Logo: {e}")

        story.append(self._p(self._tx("pdf_org", lang).upper(), sty["cover_org"], lang))
        story.append(self._p(self._tx("pdf_title", lang), sty["cover_title"], lang))
        story.append(self._p(self._tx("pdf_subtitle", lang), sty["cover_sub"], lang))
        story.append(HRFlowable(width=W, thickness=4, color=RL_GOLD, spaceAfter=25, spaceBefore=15))

        date_txt = datetime.now().strftime("%d/%m/%Y  •  %H:%M")
        story.append(self._p(f"{self._tx('pdf_filters', lang)} : {_safe_str(filters_txt)}", sty["cap"], lang))
        story.append(self._p(date_txt, sty["cap"], lang))
        story.append(Spacer(1, 2*cm))
        story.append(HRFlowable(width=W, thickness=2, color=RL_GOLD, spaceAfter=12))
        story.append(self._p(self._tx("pdf_org_full", lang), sty["cover_footer"], lang))
        story.append(self._p(self._tx("pdf_gen_by", lang), sty["cap"], lang))
        story.append(PageBreak())

    def _kpi_page(self, story, df, stats, lang, W, sty, colors):
        RL_GREEN, RL_GMID, RL_GOLD, RL_DARK, RL_GRAY, RL_LIGHT, RL_WHITE = colors
        fn_bold = self._font_bold(lang)
        fn      = self._font(lang)

        story.append(self._p(self._tx("pdf_kpi", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.5*cm))

        total    = stats.get("total", len(df))
        arabic   = stats.get("arabic", 0)
        pct_ar   = stats.get("pct_ar", 0)
        avg_cit  = stats.get("avg_cit", 0)
        med_cit  = stats.get("med_cit", 0)
        zero_p   = stats.get("zero_p", 0)
        avg_aut  = stats.get("avg_aut", 0)
        yr_min   = stats.get("yr_min", "")
        yr_max   = stats.get("yr_max", "")
        yr_growth= stats.get("yr_growth", 0)

        try:
            n_sources = df["source"].nunique() if "source" in df.columns and len(df) > 0 else 0
        except Exception:
            n_sources = 0

        # ✅ FIX : Créer des Paragraphs avec pré-traitement arabe pour CHAQUE cellule
        def _kpi_cell(text, is_number=False):
            """Crée une cellule KPI avec pré-traitement arabe si nécessaire."""
            safe_text = _safe_str(text)
            
            # Pour l'arabe, pré-traiter le texte
            if lang == "ar":
                try:
                    import arabic_reshaper
                    from bidi.algorithm import get_display
                    
                    # Appliquer reshaper + bidi
                    reshaped = arabic_reshaper.reshape(safe_text)
                    processed_text = get_display(reshaped)
                except Exception as e:
                    logger.warning(f"⚠️ KPI cell bidi failed: {e}")
                    processed_text = safe_text
            else:
                processed_text = safe_text
            
            # Style différent pour nombres vs texte
            if is_number:
                cell_style = ParagraphStyle(
                    f"KPI_NUM_{lang}",
                    fontName=fn_bold,
                    fontSize=14,
                    textColor=RL_GREEN,
                    alignment=TA_CENTER,
                )
            else:
                cell_style = ParagraphStyle(
                    f"KPI_TXT_{lang}",
                    fontName=fn_bold,
                    fontSize=11,
                    textColor=RL_DARK,
                    alignment=TA_RIGHT if lang == "ar" else TA_LEFT,
                )
            
            return Paragraph(processed_text, cell_style)

        # ✅ Créer le tableau avec des Paragraphs pré-traités
        kpi_data = [
            [_kpi_cell(self._tx("kpi_total", lang)), _kpi_cell(f"{total:,}", is_number=True),
            _kpi_cell(self._tx("kpi_arabic", lang)), _kpi_cell(f"{arabic:,} ({pct_ar:.1f}%)", is_number=True)],
            [_kpi_cell(self._tx("kpi_intl", lang)), _kpi_cell(f"{total - arabic:,}", is_number=True),
            _kpi_cell(self._tx("lbl_cit_moy", lang)), _kpi_cell(f"{avg_cit:,.0f}", is_number=True)],
            [_kpi_cell(self._tx("lbl_cit_med", lang)), _kpi_cell(f"{med_cit:,.0f}", is_number=True),
            _kpi_cell(self._tx("kpi_zero", lang)), _kpi_cell(f"{zero_p:.0f}%", is_number=True)],
            [_kpi_cell(self._tx("kpi_authors", lang)), _kpi_cell(f"{avg_aut:.2f}", is_number=True),
            _kpi_cell(self._tx("sources", lang)), _kpi_cell(f"{n_sources}", is_number=True)],
        ]

        label_align = "RIGHT" if lang == "ar" else "LEFT"
        kt = Table(kpi_data, colWidths=[W*0.31, W*0.19, W*0.31, W*0.19])
        kt.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), RL_LIGHT),
            # ❌ Supprimer FONTNAME car on utilise déjà des Paragraphs
            ("TEXTCOLOR",     (1, 0), (1, -1),  RL_GREEN),
            ("TEXTCOLOR",     (3, 0), (3, -1),  RL_GREEN),
            ("GRID",          (0, 0), (-1, -1), 0.5, rl.HexColor("#cccccc")),
            ("TOPPADDING",    (0, 0), (-1, -1), 14),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ("ROWBACKGROUNDS",(0, 0), (-1, -1), [RL_LIGHT, RL_WHITE]),
            ("ALIGN",         (0, 0), (0, -1),  label_align),
            ("ALIGN",         (2, 0), (2, -1),  label_align),
            ("ALIGN",         (1, 0), (1, -1),  "CENTER"),
            ("ALIGN",         (3, 0), (3, -1),  "CENTER"),
        ]))
        story.append(kt)
        story.append(Spacer(1, 0.8*cm))

        story.append(self._p(self._tx("facts", lang), sty["subsection_title"], lang))
        story.append(Spacer(1, 0.3*cm))

        facts_text = {
            "fr": (f"• Période analysée : <b>{yr_min}–{yr_max}</b><br/>"
                   f"• Croissance : <b>{yr_growth:+.0f}%</b><br/>"
                   f"• Part arabophone : <b>{pct_ar:.1f}%</b><br/>"
                   f"• Écart citations intl/arabe : <b>{stats.get('ratio', 0):.1f}×</b><br/>"
                   f"• Thématique dominante : <b>{stats.get('top_topic', 'N/A')}</b>"),
            "en": (f"• Analysed period: <b>{yr_min}–{yr_max}</b><br/>"
                   f"• Growth: <b>{yr_growth:+.0f}%</b><br/>"
                   f"• Arabic share: <b>{pct_ar:.1f}%</b><br/>"
                   f"• Citation gap intl/Arabic: <b>{stats.get('ratio', 0):.1f}×</b><br/>"
                   f"• Dominant topic: <b>{stats.get('top_topic', 'N/A')}</b>"),
            "ar": (f"• الفترة: <b>{yr_min}–{yr_max}</b><br/>"
                   f"• النمو: <b>{yr_growth:+.0f}%</b><br/>"
                   f"• الحصة العربية: <b>{pct_ar:.1f}%</b><br/>"
                   f"• فجوة الاستشهادات: <b>{stats.get('ratio', 0):.1f}×</b><br/>"
                   f"• الموضوع المهيمن: <b>{stats.get('top_topic', 'N/A')}</b>"),
        }
        story.append(self._p(facts_text.get(lang, facts_text["fr"]), sty["body"], lang))
        story.append(PageBreak())

    def _overview_page(self, story, df, stats, lang, W, sty, colors):
        total  = stats.get("total", len(df))
        arabic = stats.get("arabic", 0)
        pct_ar = stats.get("pct_ar", 0)
        yr_min = stats.get("yr_min", "")
        yr_max = stats.get("yr_max", "")

        story.append(self._p(self._tx("pdf_overview", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.4*cm))

        text = {
            "fr": (f"Ce rapport présente une analyse complète de <b>{total:,} articles scientifiques</b> "
                   f"publiés entre <b>{yr_min}</b> et <b>{yr_max}</b>, dont <b>{pct_ar:.1f}%</b> "
                   f"sont focalisés sur la recherche en langue arabe."),
            "en": (f"This report presents a comprehensive analysis of <b>{total:,} scientific articles</b> "
                   f"published between <b>{yr_min}</b> and <b>{yr_max}</b>, of which <b>{pct_ar:.1f}%</b> "
                   f"focus on Arabic-language research."),
            "ar": (f"يقدم هذا التقرير تحليلاً شاملاً لـ <b>{total:,} مقالة علمية</b> "
                   f"منشورة بين <b>{yr_min}</b> و<b>{yr_max}</b>، منها <b>{pct_ar:.1f}%</b> "
                   f"تركز على البحث باللغة العربية."),
        }
        story.append(self._p(text.get(lang, text["fr"]), sty["body"], lang))
        story.append(Spacer(1, 0.4*cm))

        cap1 = {"fr": "Fig. 1 — Publications annuelles",
                 "en": "Fig. 1 — Annual publications",
                 "ar": "شكل 1 — المنشورات السنوية"}
        cap2 = {"fr": "Fig. 2 — Distribution par source",
                 "en": "Fig. 2 — Distribution by source",
                 "ar": "شكل 2 — التوزيع حسب المصدر"}

        for key, cap_dict in [("pub_year", cap1), ("source_dist", cap2)]:
            figs = self._insert_figure(key, cap_dict.get(lang, cap_dict["fr"]), W, sty, lang)
            if figs:
                story.extend(figs)
                story.append(Spacer(1, 0.4*cm))

        story.append(PageBreak())

    def _publications_page(self, story, df, stats, lang, W, sty, colors):
        yr_min   = stats.get("yr_min", "")
        yr_max   = stats.get("yr_max", "")
        yr_growth= stats.get("yr_growth", 0)
        covid_d  = stats.get("covid_d", 0)
        pct_ar   = stats.get("pct_ar", 0)

        story.append(self._p(self._tx("pdf_pub", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.4*cm))

        covid_note = {
            "fr": f"L'année 2020 constitue une rupture structurelle (+{covid_d:.0f}% vs 2019). ",
            "en": f"2020 marks a structural break (+{covid_d:.0f}% vs 2019). ",
            "ar": f"عام 2020 شكّل انكساراً هيكلياً (+{covid_d:.0f}%). ",
        }
        text = {
            "fr": (f"Le corpus couvre la période <b>{yr_min}–{yr_max}</b> avec une croissance de "
                   f"<b>{yr_growth:+.0f}%</b>. " +
                   (covid_note["fr"] if covid_d > 40 else "") +
                   f"La part arabophone représente <b>{pct_ar:.1f}%</b> du corpus total."),
            "en": (f"The corpus covers <b>{yr_min}–{yr_max}</b> with <b>{yr_growth:+.0f}%</b> growth. " +
                   (covid_note["en"] if covid_d > 40 else "") +
                   f"Arabic publications represent <b>{pct_ar:.1f}%</b> of the corpus."),
            "ar": (f"تغطي المجموعة الفترة <b>{yr_min}–{yr_max}</b> بنمو <b>{yr_growth:+.0f}%</b>. " +
                   (covid_note["ar"] if covid_d > 40 else "") +
                   f"المنشورات العربية تمثل <b>{pct_ar:.1f}%</b> من المجموعة."),
        }
        story.append(self._p(text.get(lang, text["fr"]), sty["body"], lang))
        story.append(Spacer(1, 0.4*cm))

        caps = {
            "temporal_overview": {
                "fr": "Fig. 3 — Tendances temporelles",
                "en": "Fig. 3 — Temporal trends",
                "ar": "شكل 3 — الاتجاهات الزمنية",
            },
            "arabic_intl_trend": {
                "fr": "Fig. 4 — Évolution arabophone vs international",
                "en": "Fig. 4 — Arabic vs international trend",
                "ar": "شكل 4 — المنشورات العربية مقابل الدولية",
            },
        }
        for key, cap_dict in caps.items():
            figs = self._insert_figure(key, cap_dict.get(lang, cap_dict["fr"]), W, sty, lang)
            if figs:
                story.extend(figs); story.append(Spacer(1, 0.4*cm))

        story.append(PageBreak())

    def _geography_page(self, story, df, stats, lang, W, sty, colors):
        RL_GREEN, RL_GMID, RL_GOLD, RL_DARK, RL_GRAY, RL_LIGHT, RL_WHITE = colors
        top_region = stats.get("top_region", "")
        ratio      = stats.get("ratio", 0)

        story.append(self._p(self._tx("pdf_geo", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.4*cm))

        text = {
            "fr": (f"La région <b>{top_region}</b> domine avec <b>{stats.get('top_region_pct', 0):.1f}%</b>. "
                   f"L'écart de citations intl/arabe est de <b>{ratio:.1f}×</b>."),
            "en": (f"Region <b>{top_region}</b> leads with <b>{stats.get('top_region_pct', 0):.1f}%</b>. "
                   f"Citation gap: <b>{ratio:.1f}×</b>."),
            "ar": (f"المنطقة <b>{top_region}</b> تهيمن بنسبة <b>{stats.get('top_region_pct', 0):.1f}%</b>. "
                   f"فجوة الاستشهادات: <b>{ratio:.1f}×</b>."),
        }
        story.append(self._p(text.get(lang, text["fr"]), sty["body"], lang))
        story.append(Spacer(1, 0.4*cm))

        cap5 = {"fr": "Fig. 5 — Comparaison régionale",
                 "en": "Fig. 5 — Regional comparison",
                 "ar": "شكل 5 — المقارنة الإقليمية"}
        figs = self._insert_figure("region_multi", cap5.get(lang, cap5["fr"]), W, sty, lang)
        if figs:
            story.extend(figs); story.append(Spacer(1, 0.4*cm))

        by_reg = (df.groupby("region").agg(
            total   =("id", "count"),
            arabic  =("is_arabic_focused", "sum"),
            avg_cit =("citations_count", "mean"),
            med_cit =("citations_count", "median"),
        ).reset_index().sort_values("total", ascending=False))
        by_reg["pct"] = (by_reg["arabic"] / by_reg["total"] * 100).round(1)

        hdrs = [self._tx(k, lang) for k in
                ["lbl_region", "lbl_total", "lbl_pct", "lbl_cit_moy", "lbl_cit_med"]]
        rows = [[_translate_region(_safe_str(r.region), lang),
                f"{int(r.total):,}", f"{r.pct:.1f}%",
                f"{r.avg_cit:,.0f}", f"{r.med_cit:,.0f}"]
                for _, r in by_reg.iterrows()]

        col_widths = [W*0.30, W*0.16, W*0.18, W*0.18, W*0.18]
        story.append(self._data_table(hdrs, rows, W, lang, colors, col_widths=col_widths))
        story.append(PageBreak())

    def _thematic_graph_page(self, story, df, stats, lang, W, sty, colors):
        top_topic         = stats.get("top_topic", "")
        most_arabic_topic = stats.get("most_arabic_topic", "")

        story.append(self._p(self._tx("pdf_topic", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.4*cm))

        text = {
            "fr": (f"Le corpus couvre <b>{df['primary_topic'].nunique()}</b> thématiques. "
                   f"Dominante : <b>{top_topic}</b>. Plus arabophone : <b>{most_arabic_topic}</b>."),
            "en": (f"The corpus covers <b>{df['primary_topic'].nunique()}</b> topics. "
                   f"Dominant: <b>{top_topic}</b>. Most Arabic: <b>{most_arabic_topic}</b>."),
            "ar": (f"المجموعة تغطي <b>{df['primary_topic'].nunique()}</b> موضوعاً. "
                   f"المهيمن: <b>{top_topic}</b>. الأكثر عروبة: <b>{most_arabic_topic}</b>."),
        }
        story.append(self._p(text.get(lang, text["fr"]), sty["body"], lang))
        story.append(Spacer(1, 0.4*cm))

        caps = {
            "topic_dist": {"fr": "Fig. 6 — Distribution thématique",
                           "en": "Fig. 6 — Topic distribution",
                           "ar": "شكل 6 — توزيع الموضوعات"},
            "topic_evo":  {"fr": "Fig. 7 — Évolution des thématiques",
                           "en": "Fig. 7 — Topic evolution",
                           "ar": "شكل 7 — تطور الموضوعات"},
        }
        for key, cap_dict in caps.items():
            figs = self._insert_figure(key, cap_dict.get(lang, cap_dict["fr"]), W, sty, lang)
            if figs:
                story.extend(figs); story.append(Spacer(1, 0.4*cm))
        story.append(PageBreak())

    def _thematic_table_page(self, story, df, stats, lang, W, sty, colors):
        story.append(self._p(self._tx("topic_full_title", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.4*cm))

        by_top = (
            df.groupby("primary_topic")
            .agg(
                total   = ("id",                "count"),
                arabic  = ("is_arabic_focused", "sum"),
                avg_cit = ("citations_count",   "mean"),
            )
            .reset_index()
            .sort_values("total", ascending=False)
            .head(15)
        )
        by_top["pct"] = (by_top["arabic"] / by_top["total"] * 100).round(1)

        hdrs = [self._tx(k, lang) for k in ["lbl_topic", "lbl_total", "lbl_pct", "lbl_cit_moy"]]
        rows = [
                [_translate_topic(_safe_str(r.primary_topic), lang),
                f"{int(r.total):,}",
                f"{r.pct:.1f}%",
                f"{r.avg_cit:,.0f}"]
                for _, r in by_top.iterrows()
            ]

        col_widths = [W * 0.46, W * 0.18, W * 0.18, W * 0.18]
        story.append(self._data_table(hdrs, rows, W, lang, colors, col_widths=col_widths))
        story.append(PageBreak())

    def _impact_page_1(self, story, df, stats, lang, W, sty, colors):
        med_cit = stats.get("med_cit", 0)
        avg_cit = stats.get("avg_cit", 0)
        zero_p  = stats.get("zero_p", 0)
        intl_c  = stats.get("intl_c", 0)
        ar_c    = stats.get("ar_c", 0)
        ratio   = stats.get("ratio", 0)

        story.append(self._p(self._tx("pdf_impact", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.4*cm))

        text = {
            "fr": (f"Médiane : <b>{med_cit:.0f}</b> citations vs Moyenne : <b>{avg_cit:,.0f}</b>. "
                   f"<b>{zero_p:.0f}%</b> des articles sans citation. "
                   f"Écart intl/arabe : {ratio:.1f}× (intl={intl_c:,.0f}, arabe={ar_c:,.0f})."),
            "en": (f"Median: <b>{med_cit:.0f}</b> vs Mean: <b>{avg_cit:,.0f}</b>. "
                   f"<b>{zero_p:.0f}%</b> zero-citation articles. "
                   f"Intl/Arabic gap: {ratio:.1f}× (intl={intl_c:,.0f}, arabic={ar_c:,.0f})."),
            "ar": (f"الوسيط: <b>{med_cit:.0f}</b> مقابل المتوسط: <b>{avg_cit:,.0f}</b>. "
                   f"<b>{zero_p:.0f}%</b> بدون استشهادات. "
                   f"الفجوة: {ratio:.1f}× (دولي={intl_c:,.0f}، عربي={ar_c:,.0f})."),
        }
        story.append(self._p(text.get(lang, text["fr"]), sty["body"], lang))
        story.append(Spacer(1, 0.4*cm))

        caps = {
            "citation_dist":   {"fr": "Fig. 8 — Distribution des citations",
                                "en": "Fig. 8 — Citation distribution",
                                "ar": "شكل 8 — توزيع الاستشهادات"},
            "citation_violin": {"fr": "Fig. 9 — Violin citations par région",
                                "en": "Fig. 9 — Citation violin by region",
                                "ar": "شكل 9 — الاستشهادات حسب المنطقة"},
        }
        for key, cap_dict in caps.items():
            figs = self._insert_figure(key, cap_dict.get(lang, cap_dict["fr"]), W, sty, lang)
            if figs:
                story.extend(figs); story.append(Spacer(1, 0.4*cm))
        story.append(PageBreak())

    def _impact_page_2(self, story, df, stats, lang, W, sty, colors):
        ratio = stats.get("ratio", 0)

        story.append(self._p(
            f"{self._tx('pdf_impact', lang)} — {self._tx('conclusion', lang)}",
            sty["section_title"], lang
        ))
        story.append(Spacer(1, 0.4*cm))

        cap10 = {"fr": "Fig. 10 — Écart annuel citations",
                  "en": "Fig. 10 — Annual citation gap",
                  "ar": "شكل 10 — الفجوة السنوية في الاستشهادات"}
        figs = self._insert_figure("citation_gap", cap10.get(lang, cap10["fr"]), W, sty, lang)
        if figs:
            story.extend(figs); story.append(Spacer(1, 0.4*cm))

        conclusion = {
            "fr": (f"<b>Conclusion :</b> L'analyse révèle un écart significatif ({ratio:.1f}×) "
                   f"entre publications internationales et arabophones, reflétant un déficit de "
                   f"visibilité systémique nécessitant une stratégie d'indexation ciblée."),
            "en": (f"<b>Conclusion:</b> The analysis reveals a significant gap ({ratio:.1f}×) "
                   f"between international and Arabic publications, reflecting a systemic "
                   f"visibility deficit requiring a targeted indexing strategy."),
            "ar": (f"<b>الخاتمة:</b> يكشف التحليل عن فجوة كبيرة ({ratio:.1f}×) بين "
                   f"المنشورات الدولية والعربية، مما يعكس عجزاً منهجياً في الرؤية "
                   f"يستدعي استراتيجية فهرسة مستهدفة."),
        }
        story.append(self._p(conclusion.get(lang, conclusion["fr"]), sty["body"], lang))
        story.append(PageBreak())

    def _recommendations_page(self, story, stats, lang, W, sty, colors):
        RL_GREEN, RL_GMID, RL_GOLD, RL_DARK, RL_GRAY, RL_LIGHT, RL_WHITE = colors

        story.append(self._p(self._tx("pdf_reco", lang), sty["section_title"], lang))
        story.append(Spacer(1, 0.5*cm))

        for rec in stats.get("recommendations", []):
            icon  = _safe_str(rec.get("icon", "R"))
            title = _safe_str(rec["title"])
            body  = _safe_str(rec["body"])

            rec_table = Table([[
                self._p(f"{icon} {title}", sty["rec_title"], lang),
                self._p(body, sty["rec_body"], lang),
            ]], colWidths=[W*0.32, W*0.68])
            rec_table.setStyle(TableStyle([
                ("BACKGROUND",    (0, 0), (0, 0), RL_LIGHT),
                ("VALIGN",        (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING",    (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LEFTPADDING",   (0, 0), (-1, -1), 10),
                ("LINEABOVE",     (0, 0), (-1, 0), 0.5, rl.HexColor("#cccccc")),
            ]))
            story.append(rec_table)
            if rec.get("metric"):
                story.append(self._p(f"📊 {_safe_str(rec['metric'])}", sty["rec_metric"], lang))
            story.append(Spacer(1, 0.3*cm))

    # ─── En-tête & Pied de page ───────────────────────────────────────────
    def _header_footer(self, canvas, doc, lang: str, title: str):
        canvas.saveState()
        RL_GREEN = rl.HexColor(GREEN_DARK)
        RL_GOLD  = rl.HexColor(GOLD)
        RL_GRAY  = rl.HexColor(GRAY_MID)
        fn      = self._font(lang)
        fn_bold = self._font_bold(lang)

        canvas.setFillColor(RL_GREEN)
        canvas.rect(0, A4[1]-1.2*cm, A4[0], 0.8*cm, fill=1, stroke=0)
        canvas.setFillColor(RL_GOLD)
        canvas.rect(0, A4[1]-1.25*cm, A4[0], 0.05*cm, fill=1, stroke=0)

        canvas.setFillColor(rl.white)
        canvas.setFont(fn_bold, 9)

        title_display = _rtl(title, lang)
        if lang == "ar":
            canvas.drawRightString(A4[0]-2*cm, A4[1]-0.9*cm, title_display)
        else:
            canvas.drawString(2*cm, A4[1]-0.9*cm, title_display)

        canvas.setFont(fn, 8)
        date_str = datetime.now().strftime("%d/%m/%Y")
        if lang == "ar":
            canvas.drawString(2*cm, A4[1]-0.9*cm, date_str)
        else:
            canvas.drawRightString(A4[0]-2*cm, A4[1]-0.9*cm, date_str)

        canvas.setFillColor(RL_GRAY)
        canvas.setFont(fn, 8)
        page_lbl = self._tx("page", lang)
        page_txt = _rtl(f"{page_lbl} {doc.page}", lang)
        canvas.drawCentredString(A4[0]/2, 0.8*cm, page_txt)
        canvas.setStrokeColor(RL_GOLD)
        canvas.setLineWidth(0.5)
        canvas.line(2*cm, 1.2*cm, A4[0]-2*cm, 1.2*cm)
        canvas.restoreState()

    # ─── Génération principale ────────────────────────────────────────────
    def generate(self, df, stats, filters_txt, language="fr",
                 narrative_text="", filename=None) -> Path:
        pdf_bytes = self.generate_bytes(df, stats, filters_txt, language, narrative_text)
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"rapport_alecso_{language}_{ts}"
        out = self.output_dir / f"{filename}.pdf"
        out.write_bytes(pdf_bytes)
        logger.info(f"✅ PDF : {out}")
        return out

    def generate_bytes(self, df, stats, filters_txt, language="fr",
                       narrative_text="") -> bytes:
        lang = language if language in ("fr", "en", "ar") else "fr"
        title = _tx("pdf_title", lang)

        RL_GREEN = rl.HexColor(GREEN_DARK)
        RL_GMID  = rl.HexColor(GREEN_MID)
        RL_GOLD  = rl.HexColor(GOLD)
        RL_DARK  = rl.HexColor(DARK)
        RL_GRAY  = rl.HexColor(GRAY_MID)
        RL_LIGHT = rl.HexColor(GREEN_BG)
        RL_WHITE = rl.HexColor(WHITE)
        colors = (RL_GREEN, RL_GMID, RL_GOLD, RL_DARK, RL_GRAY, RL_LIGHT, RL_WHITE)

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4,
            leftMargin=2*cm, rightMargin=2*cm,
            topMargin=2.5*cm, bottomMargin=2*cm,
            title=_safe_str(title),
            author="ScienceHub ALECSO",
        )
        W = doc.width
        sty = self._make_styles(lang)
        story = []

        self._cover_page         (story, stats, filters_txt, lang, W, sty, colors)
        self._kpi_page            (story, df, stats, lang, W, sty, colors)
        self._overview_page       (story, df, stats, lang, W, sty, colors)
        self._publications_page   (story, df, stats, lang, W, sty, colors)
        self._geography_page      (story, df, stats, lang, W, sty, colors)
        self._thematic_graph_page (story, df, stats, lang, W, sty, colors)
        self._thematic_table_page (story, df, stats, lang, W, sty, colors)
        self._impact_page_1       (story, df, stats, lang, W, sty, colors)
        self._impact_page_2       (story, df, stats, lang, W, sty, colors)
        self._recommendations_page(story, stats, lang, W, sty, colors)

        if narrative_text:
            story.append(PageBreak())
            label = {
                "fr": "Analyse narrative (IA)",
                "en": "AI Narrative Analysis",
                "ar": "تحليل سردي (ذكاء اصطناعي)",
            }.get(lang, "Narrative Analysis")
            story.append(self._p(label, sty["section_title"], lang))
            story.append(Spacer(1, 0.4*cm))
            for para in narrative_text.split("\n"):
                if para.strip():
                    story.append(self._p(para.strip(), sty["body"], lang))

        story.append(Spacer(1, 1.5*cm))
        story.append(HRFlowable(width=W, thickness=3, color=rl.HexColor(GOLD), spaceAfter=12))
        story.append(self._p(
            f"{_tx('pdf_gen_by', lang)}  ·  {datetime.now().strftime('%d/%m/%Y %H:%M')}",
            sty["cap"], lang
        ))

        def hf(canvas, doc_obj):
            self._header_footer(canvas, doc_obj, lang, title)

        tmpl = PageTemplate(
            id="main",
            frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height)],
            onPage=hf,
        )
        doc.addPageTemplates([tmpl])
        doc.build(story)
        return buf.getvalue()

    def generate_stream(self, df, stats, filters_txt, language="fr",
                        narrative_text="") -> io.BytesIO:
        return io.BytesIO(self.generate_bytes(df, stats, filters_txt, language, narrative_text))

    # ─── Helpers ─────────────────────────────────────────────────────────

    def _data_table(self, hdrs, rows, W, lang, colors, col_widths=None):
        """Tableau avec cellules bidi-safe pour l'arabe."""
        RL_GREEN, _, _, RL_DARK, _, RL_LIGHT, RL_WHITE = colors
        fn      = self._font(lang)
        fn_bold = self._font_bold(lang)
        
        # ✅ Alignement dynamique selon langue
        cell_halign = TA_RIGHT if lang == "ar" else TA_LEFT

        # ✅ Styles SANS wordWrap (on gère bidi manuellement)
        hdr_sty = ParagraphStyle(
            f"TH_{lang}", 
            fontName=fn_bold, 
            fontSize=10,
            textColor=rl.white, 
            alignment=TA_CENTER,
            leading=14,
            # ❌ PAS de wordWrap="RTL" — on gère manuellement
        )
        cell_sty = ParagraphStyle(
            f"TD_{lang}", 
            fontName=fn, 
            fontSize=10,
            textColor=rl.HexColor(DARK), 
            alignment=cell_halign,  # ← Alignement dynamique
            leading=14,
            # ❌ PAS de wordWrap="RTL"
        )

        def _preprocess_arabic_text(text: str) -> str:
            """
            Pré-traite le texte arabe pour ReportLab.
            Applique arabic_reshaper + bidi pour affichage correct.
            """
            if lang != "ar" or not text:
                return _safe_str(text)
            
            try:
                import arabic_reshaper
                from bidi.algorithm import get_display
                
                # Split pour préserver les balises HTML
                parts = re.split(r'(<[^>]+>)', text)
                result_parts = []
                
                for part in parts:
                    if part.startswith("<"):
                        # Balises HTML → inchangées
                        result_parts.append(part)
                    elif part.strip():
                        # Texte arabe : reshape + bidi = ordre visuel correct
                        reshaped = arabic_reshaper.reshape(part)
                        result_parts.append(get_display(reshaped))
                    else:
                        result_parts.append(part)  # espaces
                
                return "".join(result_parts)
                
            except ImportError:
                logger.error("❌ pip install arabic-reshaper python-bidi")
                return _safe_str(text)
            except Exception as e:
                logger.warning(f"⚠️ Arabic preprocessing failed: {e}")
                return _safe_str(text)

        def _cell(text, is_header=False):
            """Crée une cellule de tableau avec pré-traitement arabe."""
            safe_text = _safe_str(text)
            
            # ✅ Pré-traiter le texte arabe AVANT Paragraph
            if lang == "ar":
                processed_text = _preprocess_arabic_text(safe_text)
            else:
                processed_text = safe_text
            
            # Créer Paragraph avec le texte pré-traité
            style = hdr_sty if is_header else cell_sty
            try:
                return Paragraph(processed_text, style)
            except Exception as e:
                logger.error(f"❌ Table cell failed: {e}")
                return Paragraph(safe_text, style)

        # Construire les données du tableau
        table_data = (
            [[_cell(h, is_header=True) for h in hdrs]] +
            [[_cell(v) for v in row] for row in rows]
        )

        n = len(hdrs)
        if col_widths is None:
            col_widths = [W / n] * n

        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0),  RL_GREEN),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [RL_LIGHT, RL_WHITE]),
            ("GRID",          (0, 0), (-1, -1), 0.4, rl.HexColor("#cccccc")),
            ("TOPPADDING",    (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ]))
        return t

    def _insert_figure(self, key, caption, W, sty, lang="fr"):
        name = self.figure_map.get(key, key)
        path = None
        for ext in ("png", "svg"):
            p = self.figures_dir / f"{name}.{ext}"
            if p.exists():
                path = p; break
        if path is None:
            return []
        try:
            img = PILImage.open(path).convert("RGB")
            tmp = io.BytesIO(); img.save(tmp, "JPEG", quality=90); tmp.seek(0)
            orig_w, orig_h = img.size
            max_w = 14*cm
            ratio = max_w / orig_w
            items = [RLImage(tmp, width=max_w, height=orig_h*ratio)]
            if caption:
                items.append(self._p(caption, sty["fig_cap"], lang))
            return items
        except Exception as e:
            logger.warning(f"⚠️ Figure {key}: {e}")
            return []

    def _tx(self, key: str, lang: str) -> str:
        return _tx(key, lang)