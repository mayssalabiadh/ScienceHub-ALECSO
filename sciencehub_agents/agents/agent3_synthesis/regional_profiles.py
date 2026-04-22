"""
regional_profiles.py — Fiches Régionales PDF (Gulf, Maghreb, Mashreq, Levant)
Agent 3 — ScienceHub ALECSO v3.0
Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import io
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List

import pandas as pd
from reportlab.lib import colors as rl
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak
)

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

# Couleurs par région
REGION_COLORS = {
    "Gulf": "#1B3A6B",      # Bleu foncé
    "Maghreb": "#C8A951",   # Or
    "Mashreq": "#2D5A9E",   # Bleu moyen
    "Levant": "#27AE60",    # Vert
    "International": "#6B7280",  # Gris
}

# Pays par région
REGION_COUNTRIES = {
    "Gulf": ["Arabie Saoudite", "EAU", "Qatar", "Koweït", "Bahreïn", "Oman"],
    "Maghreb": ["Maroc", "Algérie", "Tunisie", "Libye", "Mauritanie"],
    "Mashreq": ["Égypte", "Irak", "Syrie", "Jordanie", "Palestine", "Soudan"],
    "Levant": ["Liban", "Jordanie", "Palestine", "Syrie"],
}


def _rgb(hex_color: str) -> rl.Color:
    """Convertit hex color (#RRGGBB) → ReportLab Color."""
    h = hex_color.lstrip("#")
    return rl.Color(int(h[:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:], 16) / 255)


class RegionalProfilesGenerator:
    """Génère des fiches PDF régionales professionnelles (une par région)."""

    def __init__(self, config: dict, output_dir: Path, translator=None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.t = translator
        
        # Configuration
        self.org = config.get("generation", {}).get("organization", "ALECSO")
        self.regions = ["Gulf", "Maghreb", "Mashreq", "Levant"]

    # ─── Helpers UTF-8 & RTL ─────────────────────────────────────────────
    def safe_str(self, s) -> str:
        """Convertit n'importe quelle entrée en string UTF-8 safe."""
        if s is None:
            return ""
        if isinstance(s, (int, float, bool)):
            return str(s)
        if isinstance(s, bytes):
            try:
                return s.decode('utf-8')
            except UnicodeDecodeError:
                return s.decode('latin-1', errors='replace').encode('utf-8', errors='replace').decode('utf-8')
        try:
            return str(s).encode('utf-8').decode('utf-8')
        except Exception:
            return str(s).encode('latin-1', errors='replace').decode('utf-8', errors='replace')

    def _rtl(self, text: str, lang: str) -> str:
        """Applique le reshaping + bidi pour l'arabe si disponible."""
        if lang != "ar" or not text:
            return text
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            reshaped = arabic_reshaper.reshape(text)
            return get_display(reshaped)
        except ImportError:
            logger.warning("⚠️ arabic-reshaper/bidi non installé — RTL désactivé")
            return text
        except Exception as e:
            logger.warning(f"⚠️ RTL processing failed: {e}")
            return text

    def _tx(self, key: str, lang: str) -> str:
        """Traduction statique avec fallback."""
        translations = {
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
                "ar": "تم الإنشاء بواسطة ScienceHub ألكسو",
            },
            "lbl_rank": {"fr": "#", "en": "#", "ar": "#"},
            "lbl_topic": {"fr": "Thématique", "en": "Topic", "ar": "الموضوع"},
        }
        val = translations.get(key, {}).get(lang) or translations.get(key, {}).get("fr") or key
        return self._rtl(self.safe_str(val), lang)

    # ─── Génération PDF ──────────────────────────────────────────────────
    def generate_all(
        self,
        df: pd.DataFrame,
        language: str = "fr",
    ) -> List[Path]:
        """
        Génère les fiches PDF pour toutes les régions.
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible (fr, en, ar)
        
        Returns:
            Liste des chemins PDF générés
        """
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
        """
        Génère une fiche PDF pour une région spécifique.
        
        Args:
            df: DataFrame du corpus filtré
            region: Nom de la région (Gulf, Maghreb, Mashreq, Levant)
            language: Langue cible
            filename: Nom de fichier optionnel
        
        Returns:
            Chemin du PDF généré ou None si erreur
        """
        if df.empty:
            logger.warning(f"⚠️ DataFrame vide — fiche {region} non générée")
            return None
        
        # Filtrer par région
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
        
        # Buffer output
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4,
            leftMargin=2*cm, rightMargin=2*cm,
            topMargin=2.5*cm, bottomMargin=2*cm,
            title=f"Fiche Régionale — {region}",
            author="ScienceHub ALECSO"
        )
        
        W = doc.width
        
        # Styles
        sty = {
            "cover_title": ParagraphStyle("CT", fontSize=20, textColor=RL_WHITE,
                                          fontName="Helvetica-Bold", spaceAfter=6,
                                          alignment=TA_CENTER, leading=26),
            "h2": ParagraphStyle("H2", fontSize=11, textColor=RL_COLOR,
                                 fontName="Helvetica-Bold", spaceAfter=4, spaceBefore=8),
            "body": ParagraphStyle("B", fontSize=10, leading=16, spaceAfter=6,
                                   alignment=TA_JUSTIFY, textColor=RL_DARK),
            "cap": ParagraphStyle("C", fontSize=8, textColor=RL_GRAY,
                                  alignment=TA_CENTER, spaceAfter=6),
            "bullet": ParagraphStyle("BU", fontSize=9.5, leading=15, spaceAfter=3,
                                     leftIndent=16, textColor=RL_DARK),
        }
        
        def section_header(txt, color=RL_COLOR):
            t = Table([[Paragraph(txt, ParagraphStyle("HW", fontSize=11, textColor=RL_WHITE,
                                                      fontName="Helvetica-Bold"))]],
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
        
        def data_table(hdrs, rows, cws=None):
            if cws is None:
                cws = [W / len(hdrs)] * len(hdrs)
            t = Table([hdrs] + rows, colWidths=cws)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), RL_COLOR),
                ("TEXTCOLOR", (0, 0), (-1, 0), RL_WHITE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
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
        
        avg_aut_region = df_region["num_authors"].mean()
        
        # Top topics région
        by_topic = df_region.groupby("primary_topic").size().sort_values(ascending=False)
        top_topics = by_topic.head(5).index.tolist()
        top_topics_counts = by_topic.head(5).tolist()
        
        # Top institutions (si disponible)
        if "country_affiliations" in df_region.columns:
            institutions = []
            for affs in df_region["country_affiliations"].dropna():
                if isinstance(affs, list):
                    institutions.extend(affs)
            from collections import Counter
            top_institutions = [inst for inst, _ in Counter(institutions).most_common(5)]
        else:
            top_institutions = []
        
        # Pays
        countries = REGION_COUNTRIES.get(region, [])
        
        # Forces/faiblesses dynamiques
        strengths = []
        weaknesses = []
        
        if pct_region > 20:
            strengths.append(f"Volume important : {pct_region:.1f}% du corpus total")
        if cit_factor > 1.1:
            strengths.append(f"Impact élevé : {cit_factor:.2f}× la moyenne corpus")
        if avg_aut_region > 3.5:
            strengths.append(f"Collaboration forte : {avg_aut_region:.2f} auteurs/article")
        if pct_arabic_region > 50:
            strengths.append(f"Focus arabophone : {pct_arabic_region:.1f}% des publications")
        
        if cit_factor < 0.9:
            weaknesses.append(f"Visibilité à améliorer : {cit_factor:.2f}× moyenne corpus")
        if avg_aut_region < 2.5:
            weaknesses.append(f"Collaboration limitée : {avg_aut_region:.2f} auteurs/article")
        if total_region < total_corpus * 0.1:
            weaknesses.append(f"Volume faible : {pct_region:.1f}% du corpus")
        
        # Defaults si vide
        if not strengths:
            strengths.append(f"Présence dans {len(top_topics)} thématiques actives")
        if not weaknesses:
            weaknesses.append("Aucun point critique identifié")
        
        story = []
        
        # ── Page de couverture ─────────────────────────────────────────
        region_name = self._rtl(self.safe_str(region), lang)
        
        story.append(Table([[Paragraph(self._tx("reg_org", lang).upper(),
                                       ParagraphStyle("OW", fontSize=15, textColor=RL_WHITE,
                                                      fontName="Helvetica-Bold",
                                                      alignment=TA_CENTER))]],
                           colWidths=[W],
                           style=TableStyle([
                               ("BACKGROUND", (0, 0), (-1, -1), RL_COLOR),
                               ("TOPPADDING", (0, 0), (-1, -1), 14),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                           ])))
        
        story.append(HRFlowable(width=W, thickness=4, color=RL_GOLD,
                                spaceAfter=0, spaceBefore=0))
        
        title_txt = self._tx("reg_title", lang).format(region=region_name)
        story.append(Table([[Paragraph(title_txt, sty["cover_title"])]],
                           colWidths=[W],
                           style=TableStyle([
                               ("BACKGROUND", (0, 0), (-1, -1), RL_COLOR),
                               ("TOPPADDING", (0, 0), (-1, -1), 22),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 22),
                           ])))
        
        story.append(HRFlowable(width=W, thickness=4, color=RL_GOLD,
                                spaceAfter=16, spaceBefore=0))
        
        countries_txt = ", ".join(countries) if countries else "N/A"
        story.append(Paragraph(f"{self._tx('reg_countries', lang)} : {self._rtl(countries_txt, lang)}", sty["cap"]))
        story.append(Paragraph(datetime.now().strftime("%d/%m/%Y"), sty["cap"]))
        story.append(Spacer(1, 0.8 * cm))
        
        # KPIs couverture
        kpi_data = [
            [self._tx("reg_pubs", lang), f"{total_region:,}",
             self._tx("reg_corpus_pct", lang), f"{pct_region:.1f}%"],
            [self._tx("reg_cit_avg", lang), f"{avg_cit_region:,.0f}",
             "Méd. cit.", f"{med_cit_region:,.0f}"],
            [self._tx("reg_topics", lang), str(len(top_topics)),
             "Auteurs moy.", f"{avg_aut_region:.2f}"],
            ["Impact", f"{cit_factor:.2f}×",
             "Arabophone", f"{pct_arabic_region:.1f}%"],
        ]
        
        kt = Table(kpi_data, colWidths=[W * 0.28, W * 0.22, W * 0.28, W * 0.22])
        kt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), RL_LIGHT),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("TEXTCOLOR", (1, 0), (1, -1), RL_COLOR),
            ("TEXTCOLOR", (3, 0), (3, -1), RL_COLOR),
            ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
            ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
            ("FONTSIZE", (1, 0), (1, -1), 16),
            ("FONTSIZE", (3, 0), (3, -1), 16),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.4, rl.HexColor("#cccccc")),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [RL_LIGHT, RL_WHITE]),
        ]))
        
        story.append(kt)
        story.append(Spacer(1, 0.6 * cm))
        story.append(gold_bar())
        story.append(Paragraph(self._tx("reg_gen_by", lang), sty["cap"]))
        story.append(PageBreak())
        
        # ── Section 1 : Thématiques principales ────────────────────────
        story.append(section_header(self._tx("reg_top_topics", lang), RL_COLOR))
        story.append(Spacer(1, 0.3 * cm))
        
        if top_topics:
            hdrs = [self._tx("lbl_rank", lang), self._tx("lbl_topic", lang), "Publications"]
            rows = [[str(i+1), self._rtl(self.safe_str(topic), lang), f"{count:,}"]
                    for i, (topic, count) in enumerate(zip(top_topics, top_topics_counts))]
            story.append(data_table(hdrs, rows, [W * 0.12, W * 0.58, W * 0.30]))
        else:
            story.append(Paragraph("Aucune donnée disponible", sty["body"]))
        
        story.append(Spacer(1, 0.6 * cm))
        
        # ── Section 2 : Forces ─────────────────────────────────────────
        story.append(section_header(self._tx("reg_strengths", lang), _rgb("#27AE60")))
        story.append(Spacer(1, 0.3 * cm))
        
        for s in strengths:
            story.append(Paragraph(f"✓ {self._rtl(self.safe_str(s), lang)}", sty["bullet"]))
        
        story.append(Spacer(1, 0.6 * cm))
        
        # ── Section 3 : Points à améliorer ─────────────────────────────
        story.append(section_header(self._tx("reg_weaknesses", lang), _rgb("#C0392B")))
        story.append(Spacer(1, 0.3 * cm))
        
        for w in weaknesses:
            story.append(Paragraph(f"⚠ {self._rtl(self.safe_str(w), lang)}", sty["bullet"]))
        
        story.append(Spacer(1, 0.8 * cm))
        
        # Footer
        story.append(gold_bar())
        story.append(Paragraph(
            f"{self._tx('reg_gen_by', lang)}  ·  {datetime.now().strftime('%d/%m/%Y  %H:%M')}",
            sty["cap"]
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

    def generate_bytes(
        self,
        df: pd.DataFrame,
        region: str,
        language: str = "fr",
    ) -> Optional[bytes]:
        """
        Génère une fiche PDF et retourne les bytes.
        
        Args:
            df: DataFrame du corpus filtré
            region: Nom de la région
            language: Langue cible
        
        Returns:
            Bytes du PDF ou None si erreur
        """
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
    # Test avec données factices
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
    paths = gen.generate_all(df_test, language="fr")
    
    print(f"\n✅ {len(paths)} fiches régionales générées :")
    for p in paths:
        print(f"   {p}")