"""
regional_profiles.py — Fiches Régionales PDF (Gulf, Maghreb, Mashreq, Levant)
Agent 3 — ScienceHub ALECSO v3.1 (FIX ARABE COMPLET)
Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple

import pandas as pd
from reportlab.lib import colors as rl
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# PALETTE ALECSO + RÉGIONS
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

REGION_COLORS = {
    "Gulf": "#1B3A6B",
    "Maghreb": "#C8A951",
    "Mashreq": "#2D5A9E",
    "Levant": "#27AE60",
    "International": "#6B7280",
}

REGION_COUNTRIES = {
    "Gulf": ["Arabie Saoudite", "EAU", "Qatar", "Koweït", "Bahreïn", "Oman"],
    "Maghreb": ["Maroc", "Algérie", "Tunisie", "Libye", "Mauritanie"],
    "Mashreq": ["Égypte", "Irak", "Syrie", "Jordanie", "Palestine", "Soudan"],
    "Levant": ["Liban", "Jordanie", "Palestine", "Syrie"],
}

# ══════════════════════════════════════════════════════════════════════════════
# POLICES ARABES — ordre de préférence (Même logique que pdf_generator v10.1)
# ══════════════════════════════════════════════════════════════════════════════
_BASE_DIR = Path(__file__).resolve().parent.parent.parent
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
    logger.info("🔍 Recherche police arabe pour fiches régionales...")
    
    for reg_name, bold_name, reg_paths, bold_paths in ARABIC_FONT_CANDIDATES:
        reg_path = next((p for p in reg_paths if Path(p).exists()), None)
        if reg_path is None:
            logger.debug(f"⚠️ {reg_name}: aucun chemin trouvé")
            continue
            
        bold_path = next((p for p in bold_paths if Path(p).exists()), reg_path)
        logger.info(f"✓ Trouvé : {reg_name} depuis {reg_path}")
        
        try:
            if reg_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(reg_name, str(reg_path)))
            if bold_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
            
            logger.info(f"✅ {reg_name} enregistré avec succès")
            return reg_name, bold_name
            
        except Exception as e:
            logger.error(f"❌ Échec enregistrement {reg_name}: {e}")
            continue
    
    logger.error("❌ AUCUNE police arabe chargée — fallback Helvetica")
    return "Helvetica", "Helvetica-Bold"


def _rgb(hex_color: str) -> rl.Color:
    """Convertit hex color (#RRGGBB) → ReportLab Color."""
    h = hex_color.lstrip("#")
    return rl.Color(int(h[:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:], 16) / 255)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS UTF-8 / BIDI / RTL (Même logique que pdf_generator v10.1)
# ══════════════════════════════════════════════════════════════════════════════

def _safe_str(s) -> str:
    """Convertit n'importe quelle entrée en string UTF-8 safe."""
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
    Utilisé pour canvas.drawString() et pré-traitement texte.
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


def _make_ar_paragraph(text: str, style: ParagraphStyle, lang: str, 
                       font_name: str, font_bold: str) -> Paragraph:
    """
    FIX v3.1 : Pipeline arabe CORRECT — NE PAS combiner get_display() + bidi="1"
    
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
_TRANSLATIONS = {
    "reg_title": {
        "fr": "Fiche Régionale — {region}",
        "en": "Regional Profile — {region}",
        "ar": "الملف الإقليمي — {region}",
    },
    "reg_org": {"fr": "ALECSO", "en": "ALECSO", "ar": "ألكسو"},
    "reg_countries": {"fr": "Pays", "en": "Countries", "ar": "الدول"},
    "reg_pubs": {"fr": "Publications", "en": "Publications", "ar": "المنشورات"},
    "reg_cit_avg": {"fr": "Citations moy.", "en": "Avg citations", "ar": "متوسط الاستشهادات"},
    "reg_topics": {"fr": "Thématiques", "en": "Topics", "ar": "المواضيع"},
    "reg_corpus_pct": {"fr": "Part du corpus", "en": "Corpus share", "ar": "حصة المجموعة"},
    "reg_strengths": {"fr": "Forces", "en": "Strengths", "ar": "نقاط القوة"},
    "reg_weaknesses": {"fr": "Points à améliorer", "en": "Areas for improvement", "ar": "نقاط للتحسين"},
    "reg_top_topics": {"fr": "Thématiques principales", "en": "Top topics", "ar": "المواضيع الرئيسية"},
    "reg_gen_by": {
        "fr": "Généré par ScienceHub ALECSO — Agent 3",
        "en": "Generated by ScienceHub ALECSO — Agent 3",
        "ar": "تم الإنشاء بواسطة ScienceHub ألكسو — العميل 3",
    },
    "lbl_rank": {"fr": "#", "en": "#", "ar": "#"},
    "lbl_topic": {"fr": "Thématique", "en": "Topic", "ar": "الموضوع"},
    "lbl_impact": {"fr": "Impact", "en": "Impact", "ar": "التأثير"},
    "lbl_authors": {"fr": "Auteurs moy.", "en": "Avg authors", "ar": "متوسط المؤلفين"},
    "lbl_arabic": {"fr": "Arabophone", "en": "Arabic", "ar": "عربي"},
    "lbl_median": {"fr": "Méd. cit.", "en": "Med. cit.", "ar": "وسيط الاستشهادات"},
    "page": {"fr": "Page", "en": "Page", "ar": "صفحة"},
}

# ══════════════════════════════════════════════════════════════════════════════
# TRADUCTIONS DYNAMIQUES — Forces & Faiblesses
# ══════════════════════════════════════════════════════════════════════════════
_STRENGTHS_TRANSLATIONS = {
    "volume": {
        "fr": "Volume important : {pct:.1f}% du corpus total",
        "en": "Significant volume: {pct:.1f}% of total corpus",
        "ar": "حجم مهم: {pct:.1f}% من المجموعة الكلية",
    },
    "impact": {
        "fr": "Impact élevé : {factor:.2f}× la moyenne corpus",
        "en": "High impact: {factor:.2f}× corpus average",
        "ar": "تأثير مرتفع: {factor:.2f}× متوسط المجموعة",
    },
    "collab": {
        "fr": "Collaboration forte : {avg:.2f} auteurs/article",
        "en": "Strong collaboration: {avg:.2f} authors/article",
        "ar": "تعاون قوي: {avg:.2f} مؤلف/مقالة",
    },
    "arabic": {
        "fr": "Focus arabophone : {pct:.1f}% des publications",
        "en": "Arabic focus: {pct:.1f}% of publications",
        "ar": "تركيز عربي: {pct:.1f}% من المنشورات",
    },
    "topics": {
        "fr": "Présence dans {count} thématiques actives",
        "en": "Present in {count} active topics",
        "ar": "حضور في {count} مواضيع نشطة",
    },
}

_WEAKNESSES_TRANSLATIONS = {
    "visibility": {
        "fr": "Visibilité à améliorer : {factor:.2f}× moyenne corpus",
        "en": "Visibility to improve: {factor:.2f}× corpus average",
        "ar": "الرؤية تحتاج للتحسين: {factor:.2f}× متوسط المجموعة",
    },
    "collab_low": {
        "fr": "Collaboration limitée : {avg:.2f} auteurs/article",
        "en": "Limited collaboration: {avg:.2f} authors/article",
        "ar": "تعاون محدود: {avg:.2f} مؤلف/مقالة",
    },
    "volume_low": {
        "fr": "Volume faible : {pct:.1f}% du corpus",
        "en": "Low volume: {pct:.1f}% of corpus",
        "ar": "حجم منخفض: {pct:.1f}% من المجموعة",
    },
    "none": {
        "fr": "Aucun point critique identifié",
        "en": "No critical issues identified",
        "ar": "لم يتم تحديد نقاط حرجة",
    },
}

# Cache dynamique pour traductions de régions/thématiques
_region_cache = {}
_topic_cache = {}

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


def _translate_region(region: str, lang: str) -> str:
    """Traduction dynamique de région avec cache."""
    if lang != "ar":
        return region
    if region in _region_cache:
        return _region_cache[region]
    if region in _REGION_BASE:
        translation = _REGION_BASE[region]
        _region_cache[region] = translation
        return translation
    _region_cache[region] = region
    return region


def _translate_topic(topic: str, lang: str) -> str:
    """Traduction dynamique de thématique avec cache."""
    if lang != "ar":
        return topic
    if topic in _topic_cache:
        return _topic_cache[topic]
    if topic in _TOPIC_BASE:
        translation = _TOPIC_BASE[topic]
        _topic_cache[topic] = translation
        return translation
    _topic_cache[topic] = topic
    return topic


def _tx(key: str, lang: str) -> str:
    """Traduction statique avec fallback arabe = clé brute (pas de mélange AR+FR)."""
    entry = _TRANSLATIONS.get(key, {})
    if lang == "ar":
        val = entry.get("ar") or key
    else:
        val = entry.get(lang) or entry.get("fr") or key
    return _safe_str(val)


# ══════════════════════════════════════════════════════════════════════════════
# CLASSE PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════

class RegionalProfilesGenerator:
    """Génère des fiches PDF régionales professionnelles — FR / EN / AR (RTL v3.1)."""

    def __init__(self, config: dict, output_dir: Path, translator=None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.t = translator
        self.org = config.get("generation", {}).get("organization", "ALECSO")
        self.regions = ["Gulf", "Maghreb", "Mashreq", "Levant"]
        
        # Enregistrement des polices
        self._ar_font, self._ar_font_bold = _resolve_font()

    # ─── Polices selon langue ─────────────────────────────────────────────
    def _font(self, lang: str) -> str:
        return self._ar_font if lang == "ar" else "Helvetica"

    def _font_bold(self, lang: str) -> str:
        return self._ar_font_bold if lang == "ar" else "Helvetica-Bold"

    # ─── Helpers UTF-8 & RTL ─────────────────────────────────────────────
    def safe_str(self, s) -> str:
        return _safe_str(s)

    def _rtl(self, text: str, lang: str) -> str:
        return _rtl(text, lang)

    def _tx(self, key: str, lang: str) -> str:
        return _tx(key, lang)

        # ─── Traduction dynamique des insights régionaux ─────────────────────
    def _build_regional_insights(self, lang: str, metrics: dict) -> Tuple[List[str], List[str]]:
        """
        Construit les listes de forces/faiblesses avec traductions appropriées.
        
        Args:
            lang: Langue cible (fr/en/ar)
            metrics: Dict avec pct_region, cit_factor, avg_aut_region, etc.
        
        Returns:
            Tuple (strengths_list, weaknesses_list) avec textes traduits
        """
        strengths = []
        weaknesses = []
        
        pct_region = metrics.get("pct_region", 0)
        cit_factor = metrics.get("cit_factor", 1.0)
        avg_aut_region = metrics.get("avg_aut_region", 0)
        pct_arabic_region = metrics.get("pct_arabic_region", 0)
        top_topics_count = metrics.get("top_topics_count", 0)
        total_corpus = metrics.get("total_corpus", 1)
        total_region = metrics.get("total_region", 0)
        
        # ── Forces ─────────────────────────────────────────────────────
        if pct_region > 20:
            tpl = _STRENGTHS_TRANSLATIONS["volume"].get(lang) or _STRENGTHS_TRANSLATIONS["volume"]["fr"]
            strengths.append(tpl.format(pct=pct_region))
        
        if cit_factor > 1.1:
            tpl = _STRENGTHS_TRANSLATIONS["impact"].get(lang) or _STRENGTHS_TRANSLATIONS["impact"]["fr"]
            strengths.append(tpl.format(factor=cit_factor))
        
        if avg_aut_region > 3.5:
            tpl = _STRENGTHS_TRANSLATIONS["collab"].get(lang) or _STRENGTHS_TRANSLATIONS["collab"]["fr"]
            strengths.append(tpl.format(avg=avg_aut_region))
        
        if pct_arabic_region > 50:
            tpl = _STRENGTHS_TRANSLATIONS["arabic"].get(lang) or _STRENGTHS_TRANSLATIONS["arabic"]["fr"]
            strengths.append(tpl.format(pct=pct_arabic_region))
        
        # ── Faiblesses ─────────────────────────────────────────────────
        if cit_factor < 0.9:
            tpl = _WEAKNESSES_TRANSLATIONS["visibility"].get(lang) or _WEAKNESSES_TRANSLATIONS["visibility"]["fr"]
            weaknesses.append(tpl.format(factor=cit_factor))
        
        if avg_aut_region < 2.5:
            tpl = _WEAKNESSES_TRANSLATIONS["collab_low"].get(lang) or _WEAKNESSES_TRANSLATIONS["collab_low"]["fr"]
            weaknesses.append(tpl.format(avg=avg_aut_region))
        
        if total_region < total_corpus * 0.1:
            tpl = _WEAKNESSES_TRANSLATIONS["volume_low"].get(lang) or _WEAKNESSES_TRANSLATIONS["volume_low"]["fr"]
            weaknesses.append(tpl.format(pct=pct_region))
        
        # ── Fallbacks si listes vides ──────────────────────────────────
        if not strengths:
            tpl = _STRENGTHS_TRANSLATIONS["topics"].get(lang) or _STRENGTHS_TRANSLATIONS["topics"]["fr"]
            strengths.append(tpl.format(count=top_topics_count))
        
        if not weaknesses:
            tpl = _WEAKNESSES_TRANSLATIONS["none"].get(lang) or _WEAKNESSES_TRANSLATIONS["none"]["fr"]
            weaknesses.append(tpl)
        
        return strengths, weaknesses
    
    # ─── Styles ReportLab ─────────────────────────────────────────────────
    def _make_styles(self, lang: str, region_color: rl.Color) -> dict:
        fn = self._font(lang)
        fn_bold = self._font_bold(lang)
        align = TA_RIGHT if lang == "ar" else TA_JUSTIFY
        align_center = TA_CENTER
        
        # ✅ FIX ARABE : wordWrap="RTL" aide ReportLab à gérer le rendu
        extra_ar = {"wordWrap": "RTL"} if lang == "ar" else {}

        return {
            "cover_title": ParagraphStyle(
                "CT", fontSize=20, textColor=rl.white,
                fontName=fn_bold, spaceAfter=6, alignment=align_center, leading=26,
                **extra_ar,
            ),
            "h2": ParagraphStyle(
                "H2", fontSize=11, textColor=region_color,
                fontName=fn_bold, spaceAfter=4, spaceBefore=8,
                alignment=TA_RIGHT if lang == "ar" else TA_LEFT,
                **extra_ar,
            ),
            "body": ParagraphStyle(
                "B", fontSize=10, leading=16, spaceAfter=6,
                alignment=align, textColor=rl.HexColor(DARK), fontName=fn,
                **extra_ar,  # ← Critique pour l'arabe
            ),
            "cap": ParagraphStyle(
                "C", fontSize=8, textColor=rl.HexColor(GRAY_MID),
                alignment=align_center, spaceAfter=6, fontName=fn,
                **extra_ar,
            ),
            "bullet": ParagraphStyle(
                "BU", fontSize=9.5, leading=15, spaceAfter=3,
                leftIndent=16 if lang != "ar" else 0, rightIndent=16 if lang == "ar" else 0,
                textColor=rl.HexColor(DARK), fontName=fn,
                alignment=TA_RIGHT if lang == "ar" else TA_LEFT,
                **extra_ar,
            ),
            "kpi_label": ParagraphStyle(
                "KL", fontSize=10, fontName=fn_bold,
                textColor=rl.HexColor(DARK), alignment=TA_RIGHT if lang == "ar" else TA_LEFT,
                **extra_ar,
            ),
            "kpi_value": ParagraphStyle(
                "KV", fontSize=16, fontName=fn_bold,
                textColor=region_color, alignment=TA_CENTER,
            ),
        }

    # ─── Helper principal : crée un Paragraph RTL-safe ────────────────────
    def _p(self, text: str, style: ParagraphStyle, lang: str) -> Paragraph:
        return _make_ar_paragraph(_safe_str(text), style, lang, self._font(lang), self._font_bold(lang))

    # ─── Génération PDF ──────────────────────────────────────────────────
    def generate_all(self, df: pd.DataFrame, language: str = "fr") -> List[Path]:
        paths = []
        for region in self.regions:
            path = self.generate_region(df, region, language)
            if path:
                paths.append(path)
        logger.info(f"✅ {len(paths)} fiches régionales générées")
        return paths

    def generate_region(
        self,
        df: pd.DataFrame,
        region: str,
        language: str = "fr",
        filename: str | None = None,
    ) -> Optional[Path]:
        if df.empty:
            logger.warning(f"⚠️ DataFrame vide — fiche {region} non générée")
            return None
        
        df_region = df[df["region"] == region].copy()
        if df_region.empty:
            logger.warning(f"⚠️ Aucune donnée pour {region} — fiche non générée")
            return None
        
        lang = language if language in ("fr", "en", "ar") else "fr"
        
        # Couleurs ReportLab
        RL_COLOR = _rgb(REGION_COLORS.get(region, GREEN_DARK))
        RL_GREEN = _rgb(GREEN_DARK)
        RL_GOLD = _rgb(GOLD)
        RL_DARK = _rgb(DARK)
        RL_GRAY = _rgb(GRAY_MID)
        RL_LIGHT = _rgb(GREEN_BG)
        RL_WHITE = _rgb(WHITE)
        
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4,
            leftMargin=2*cm, rightMargin=2*cm,
            topMargin=2.5*cm, bottomMargin=2*cm,
            title=f"Fiche Régionale — {region}",
            author="ScienceHub ALECSO"
        )
        
        W = doc.width
        sty = self._make_styles(lang, RL_COLOR)
        
        def section_header(txt, color=RL_COLOR):
            t = Table([[self._p(txt, ParagraphStyle("HW", fontSize=11, textColor=RL_WHITE,
                                                      fontName=self._font_bold(lang),
                                                      alignment=TA_RIGHT if lang=="ar" else TA_LEFT,
                                                      wordWrap="RTL" if lang=="ar" else None), lang)]],
                      colWidths=[W])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), color),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ]))
            return t
        
        def gold_bar():
            return HRFlowable(width=W, thickness=3, color=RL_GOLD,
                            spaceAfter=10, spaceBefore=4)
        
        def _preprocess_cell_text(text: str) -> str:
            """Pré-traite le texte arabe pour les cellules de tableau."""
            if lang != "ar" or not text:
                return _safe_str(text)
            try:
                import arabic_reshaper
                from bidi.algorithm import get_display
                parts = re.split(r'(<[^>]+>)', text)
                result_parts = []
                for part in parts:
                    if part.startswith("<"):
                        result_parts.append(part)
                    elif part.strip():
                        reshaped = arabic_reshaper.reshape(part)
                        result_parts.append(get_display(reshaped))
                    else:
                        result_parts.append(part)
                return "".join(result_parts)
            except ImportError:
                logger.error("❌ pip install arabic-reshaper python-bidi")
                return _safe_str(text)
            except Exception as e:
                logger.warning(f"⚠️ Arabic preprocessing failed: {e}")
                return _safe_str(text)

        def _cell(text, is_header=False, is_number=False):
            """Crée une cellule de tableau avec pré-traitement arabe."""
            safe_text = _safe_str(text)
            
            if lang == "ar":
                processed_text = _preprocess_cell_text(safe_text)
            else:
                processed_text = safe_text
            
            if is_header:
                style = ParagraphStyle(
                    f"TH_{lang}", 
                    fontName=self._font_bold(lang), 
                    fontSize=10,
                    textColor=RL_WHITE, 
                    alignment=TA_CENTER,
                    leading=14,
                )
            elif is_number:
                style = ParagraphStyle(
                    f"TD_NUM_{lang}", 
                    fontName=self._font_bold(lang), 
                    fontSize=11,
                    textColor=RL_COLOR, 
                    alignment=TA_CENTER,
                    leading=14,
                )
            else:
                style = ParagraphStyle(
                    f"TD_{lang}", 
                    fontName=self._font(lang), 
                    fontSize=10,
                    textColor=rl.HexColor(DARK), 
                    alignment=TA_RIGHT if lang == "ar" else TA_LEFT,
                    leading=14,
                )
            
            try:
                return Paragraph(processed_text, style)
            except Exception as e:
                logger.error(f"❌ Table cell failed: {e}")
                return Paragraph(safe_text, style)

        def data_table(hdrs, rows, cws=None):
            if cws is None:
                cws = [W / len(hdrs)] * len(hdrs)
            
            table_data = (
                [[_cell(h, is_header=True) for h in hdrs]] +
                [[_cell(v, is_number=(i==len(row)-1 and "%" not in str(v) and "×" not in str(v))) 
                  for i, v in enumerate(row)] for row in rows]
            )
            
            t = Table(table_data, colWidths=cws)
            label_align = "RIGHT" if lang == "ar" else "LEFT"
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), RL_COLOR),
                ("TEXTCOLOR", (0, 0), (-1, 0), RL_WHITE),
                ("FONTNAME", (0, 0), (-1, 0), self._font_bold(lang)),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 1), (0, -1), label_align),
                ("ALIGN", (2, 1), (2, -1), label_align),
                ("GRID", (0, 0), (-1, -1), 0.3, rl.HexColor("#cccccc")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [RL_LIGHT, RL_WHITE]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            return t
        
        # ── Métriques régionales ─────────────────────────────────────────
        total_corpus = len(df)
        total_region = len(df_region)
        pct_region = (total_region / total_corpus * 100) if total_corpus > 0 else 0
        
        arabic_region = int(df_region["is_arabic_focused"].sum())
        pct_arabic_region = (arabic_region / total_region * 100) if total_region > 0 else 0
        
        avg_cit_region = df_region["citations_count"].mean()
        med_cit_region = df_region["citations_count"].median()
        
        avg_cit_corpus = df["citations_count"].mean()
        cit_factor = (avg_cit_region / avg_cit_corpus) if avg_cit_corpus > 0 else 1.0
        
        avg_aut_region = df_region["num_authors"].mean() if "num_authors" in df_region.columns else 0
        
        by_topic = df_region.groupby("primary_topic").size().sort_values(ascending=False)
        top_topics = by_topic.head(5).index.tolist()
        top_topics_counts = by_topic.head(5).tolist()
        
        if "country_affiliations" in df_region.columns:
            institutions = []
            for affs in df_region["country_affiliations"].dropna():
                if isinstance(affs, list):
                    institutions.extend(affs)
            from collections import Counter
            top_institutions = [inst for inst, _ in Counter(institutions).most_common(5)]
        else:
            top_institutions = []
        
        countries = REGION_COUNTRIES.get(region, [])
        
        # Construction des insights avec traductions dynamiques
        metrics = {
            "pct_region": pct_region,
            "cit_factor": cit_factor,
            "avg_aut_region": avg_aut_region,
            "pct_arabic_region": pct_arabic_region,
            "top_topics_count": len(top_topics),
            "total_corpus": total_corpus,
            "total_region": total_region,
        }
        strengths, weaknesses = self._build_regional_insights(lang, metrics)
        
        story = []
        
        # ── Page de couverture ─────────────────────────────────────────
        region_name = _translate_region(region, lang)
        
        # Header couleur région
        story.append(Table([[self._p(self._tx("reg_org", lang).upper(),
                                       ParagraphStyle("OW", fontSize=15, textColor=RL_WHITE,
                                                      fontName=self._font_bold(lang),
                                                      alignment=TA_CENTER), lang)]],
                           colWidths=[W],
                           style=TableStyle([
                               ("BACKGROUND", (0, 0), (-1, -1), RL_COLOR),
                               ("TOPPADDING", (0, 0), (-1, -1), 14),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                           ])))
        
        story.append(HRFlowable(width=W, thickness=4, color=RL_GOLD,
                                spaceAfter=0, spaceBefore=0))
        
        title_txt = self._tx("reg_title", lang).format(region=region_name)
        story.append(Table([[self._p(title_txt, sty["cover_title"], lang)]],
                           colWidths=[W],
                           style=TableStyle([
                               ("BACKGROUND", (0, 0), (-1, -1), RL_COLOR),
                               ("TOPPADDING", (0, 0), (-1, -1), 22),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 22),
                           ])))
        
        story.append(HRFlowable(width=W, thickness=4, color=RL_GOLD,
                                spaceAfter=16, spaceBefore=0))
        
        countries_txt = ", ".join(countries) if countries else "N/A"
        story.append(self._p(f"{self._tx('reg_countries', lang)} : {countries_txt}", sty["cap"], lang))
        story.append(self._p(datetime.now().strftime("%d/%m/%Y"), sty["cap"], lang))
        story.append(Spacer(1, 0.8 * cm))
        
        # KPIs couverture — avec Paragraphs pré-traités
        kpi_data = [
            [self._p(self._tx("reg_pubs", lang), sty["kpi_label"], lang), 
             self._p(f"{total_region:,}", sty["kpi_value"], lang),
             self._p(self._tx("reg_corpus_pct", lang), sty["kpi_label"], lang), 
             self._p(f"{pct_region:.1f}%", sty["kpi_value"], lang)],
            [self._p(self._tx("reg_cit_avg", lang), sty["kpi_label"], lang), 
             self._p(f"{avg_cit_region:,.0f}", sty["kpi_value"], lang),
             self._p(self._tx("lbl_median", lang), sty["kpi_label"], lang), 
             self._p(f"{med_cit_region:,.0f}", sty["kpi_value"], lang)],
            [self._p(self._tx("reg_topics", lang), sty["kpi_label"], lang), 
             self._p(str(len(top_topics)), sty["kpi_value"], lang),
             self._p(self._tx("lbl_authors", lang), sty["kpi_label"], lang), 
             self._p(f"{avg_aut_region:.2f}", sty["kpi_value"], lang)],
            [self._p(self._tx("lbl_impact", lang), sty["kpi_label"], lang), 
             self._p(f"{cit_factor:.2f}×", sty["kpi_value"], lang),
             self._p(self._tx("lbl_arabic", lang), sty["kpi_label"], lang), 
             self._p(f"{pct_arabic_region:.1f}%", sty["kpi_value"], lang)],
        ]
        
        kt = Table(kpi_data, colWidths=[W * 0.28, W * 0.22, W * 0.28, W * 0.22])
        kt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), RL_LIGHT),
            ("FONTNAME", (0, 0), (0, -1), self._font_bold(lang)),
            ("FONTNAME", (2, 0), (2, -1), self._font_bold(lang)),
            ("TEXTCOLOR", (1, 0), (1, -1), RL_COLOR),
            ("TEXTCOLOR", (3, 0), (3, -1), RL_COLOR),
            ("FONTNAME", (1, 0), (1, -1), self._font_bold(lang)),
            ("FONTNAME", (3, 0), (3, -1), self._font_bold(lang)),
            ("FONTSIZE", (1, 0), (1, -1), 16),
            ("FONTSIZE", (3, 0), (3, -1), 16),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.4, rl.HexColor("#cccccc")),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [RL_LIGHT, RL_WHITE]),
            ("ALIGN", (0, 0), (0, -1), "RIGHT" if lang == "ar" else "LEFT"),
            ("ALIGN", (2, 0), (2, -1), "RIGHT" if lang == "ar" else "LEFT"),
        ]))
        
        story.append(kt)
        story.append(Spacer(1, 0.6 * cm))
        story.append(gold_bar())
        story.append(self._p(self._tx("reg_gen_by", lang), sty["cap"], lang))
        story.append(PageBreak())
        
        # ── Section 1 : Thématiques principales ────────────────────────
        story.append(section_header(self._tx("reg_top_topics", lang), RL_COLOR))
        story.append(Spacer(1, 0.3 * cm))
        
        if top_topics:
            hdrs = [self._tx("lbl_rank", lang), self._tx("lbl_topic", lang), "Publications"]
            rows = [
                [str(i+1), _translate_topic(self.safe_str(topic), lang), f"{count:,}"]
                for i, (topic, count) in enumerate(zip(top_topics, top_topics_counts))
            ]
            story.append(data_table(hdrs, rows, [W * 0.12, W * 0.58, W * 0.30]))
        else:
            story.append(self._p("Aucune donnée disponible", sty["body"], lang))
        
        story.append(Spacer(1, 0.6 * cm))
        
        # ── Section 2 : Forces ─────────────────────────────────────────
        story.append(section_header(self._tx("reg_strengths", lang), _rgb("#27AE60")))
        story.append(Spacer(1, 0.3 * cm))
        
        for s in strengths:
            story.append(self._p(f"✓ {s}", sty["bullet"], lang))
        
        story.append(Spacer(1, 0.6 * cm))
        
        # ── Section 3 : Points à améliorer ─────────────────────────────
        story.append(section_header(self._tx("reg_weaknesses", lang), _rgb("#C0392B")))
        story.append(Spacer(1, 0.3 * cm))
        
        for w in weaknesses:
            story.append(self._p(f"⚠ {w}", sty["bullet"], lang))
        
        story.append(Spacer(1, 0.8 * cm))
        
        # Footer
        story.append(gold_bar())
        story.append(self._p(
            f"{self._tx('reg_gen_by', lang)}  ·  {datetime.now().strftime('%d/%m/%Y  %H:%M')}",
            sty["cap"], lang
        ))
        
        # Build PDF
        doc.build(story)
        pdf_bytes = buf.getvalue()
        
        # Sauvegarde
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"profile_{region.lower()}_{language}_{ts}"
        
        out_path = self.output_dir / f"{filename}.pdf"
        out_path.write_bytes(pdf_bytes)
        
        logger.info(f"✅ Fiche {region} : {out_path}")
        return out_path

    def generate_bytes(self, df: pd.DataFrame, region: str, language: str = "fr") -> Optional[bytes]:
        if df.empty:
            return None
        df_region = df[df["region"] == region]
        if df_region.empty:
            return None
        
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4,
            leftMargin=2*cm, rightMargin=2*cm,
            topMargin=2.5*cm, bottomMargin=2*cm,
        )
        
        path = self.generate_region(df, region, language)
        if path and path.exists():
            return path.read_bytes()
        return None


# ══════════════════════════════════════════════════════════════════════════════
# CLI — Test rapide
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import numpy as np
    
    np.random.seed(42)
    n = 500
    df_test = pd.DataFrame({
        "id": range(n),
        "publication_year": np.random.randint(2016, 2026, n),
        "primary_topic": np.random.choice(["NLP", "ML", "Computer Vision"], n),
        "region": np.random.choice(["Gulf", "Maghreb", "Mashreq", "Levant"], n),
        "is_arabic_focused": np.random.choice([True, False], n, p=[0.3, 0.7]),
        "citations_count": np.random.exponential(50, n).astype(int),
        "num_authors": np.random.randint(1, 8, n),
        "source": np.random.choice(["arXiv", "Scopus", "IEEE"], n),
        "pillar": np.random.choice(["Sciences", "Éducation", "Culture"], n),
    })
    
    config = {
        "generation": {"organization": "ALECSO"},
        "outputs": {"regional_dir": "outputs/agent3/regional"},
    }
    
    gen = RegionalProfilesGenerator(config, Path("outputs/agent3/regional"))
    paths = gen.generate_all(df_test, language="ar")  # Test en arabe !
    
    print(f"\n✅ {len(paths)} fiches régionales générées :")
    for p in paths:
        print(f"   {p}")