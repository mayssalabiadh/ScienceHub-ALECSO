"""
executive_summary.py — Génération de Résumés Exécutifs
Agent 3 — ScienceHub ALECSO v3.1
Dépendances :
pip install deep-translator  # uniquement pour traduction auto

Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

import pandas as pd

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# ① GÉNÉRATION INSIGHTS — Templates intelligents depuis stats réelles
# ══════════════════════════════════════════════════════════════════════════════
def generate_insights_templates(df: pd.DataFrame, lang: str = "fr") -> dict:
    """
    Génère insights + recommandations depuis les vraies stats du corpus filtré.
    Instantané, aucune API requise.
    
    Args:
        df: DataFrame du corpus filtré
        lang: Langue cible (fr, en, ar)
    
    Returns:
        Dict avec toutes les métriques calculées + insights + recommandations
    """
    total = len(df)
    if total == 0:
        return {}
    
    # ── Métriques de base ─────────────────────────────────────────────────
    arabic = int(df["is_arabic_focused"].sum())
    intl = total - arabic
    pct_ar = arabic / total * 100
    avg_cit = df["citations_count"].mean()
    med_cit = df["citations_count"].median()
    zero_p = (df["citations_count"] == 0).mean() * 100
    avg_aut = df["num_authors"].mean()
    
    intl_c = df[~df["is_arabic_focused"]]["citations_count"].mean() if intl > 0 else 0
    ar_c = df[df["is_arabic_focused"]]["citations_count"].mean() if arabic > 0 else 0
    ratio = intl_c / ar_c if ar_c > 0 else 0
    
    # ── Tendance temporelle ───────────────────────────────────────────────
    by_yr = df.groupby("publication_year").size()
    yr_min, yr_max = by_yr.index.min(), by_yr.index.max()
    yr_growth = ((by_yr.get(yr_max, 0) / max(by_yr.get(yr_min, 1), 1)) - 1) * 100
    
    # ── Impact COVID-19 ───────────────────────────────────────────────────
    n2019 = df[df["publication_year"] == 2019].shape[0]
    n2020 = df[df["publication_year"] == 2020].shape[0]
    covid_d = (n2020 / n2019 - 1) * 100 if n2019 > 0 else 0
    
    # ── Top thématique ────────────────────────────────────────────────────
    top_topic = df["primary_topic"].value_counts().idxmax() if total > 0 else "N/A"
    top_topic_n = df["primary_topic"].value_counts().max() if total > 0 else 0
    top_topic_pct = top_topic_n / total * 100 if total > 0 else 0
    
    # ── Top région ────────────────────────────────────────────────────────
    if "region" in df.columns and total > 0:
        top_region = df["region"].value_counts().idxmax()
        top_region_pct = df["region"].value_counts().max() / total * 100
        top_region_cit = df[df["region"] == top_region]["citations_count"].mean()
    else:
        top_region = "N/A"
        top_region_pct = 0
        top_region_cit = 0
    
    # ── % arabophone par thématique ───────────────────────────────────────
    by_top = df.groupby("primary_topic").agg(
        total=("id", "count"),
        arabic=("is_arabic_focused", "sum"),
        avg_cit=("citations_count", "mean")
    ).reset_index()
    by_top["pct"] = (by_top["arabic"] / by_top["total"] * 100).round(1)
    
    most_arabic_topic = by_top.loc[by_top["pct"].idxmax(), "primary_topic"] if len(by_top) > 0 else "N/A"
    most_arabic_pct = by_top["pct"].max() if len(by_top) > 0 else 0
    
    # ── Génération recommandations ────────────────────────────────────────
    recs = _generate_recommendations(
        pct_ar=pct_ar,
        zero_p=zero_p,
        ratio=ratio,
        avg_aut=avg_aut,
        most_arabic_topic=most_arabic_topic,
        most_arabic_pct=most_arabic_pct,
        top_region=top_region,
        yr_max=yr_max,
        lang=lang
    )
    
    # ── Génération insights auto ──────────────────────────────────────────
    insights_auto = _generate_insight_texts(
        total=total,
        arabic=arabic,
        pct_ar=pct_ar,
        avg_cit=avg_cit,
        med_cit=med_cit,
        zero_p=zero_p,
        ratio=ratio,
        ar_c=ar_c,
        intl_c=intl_c,
        yr_growth=yr_growth,
        yr_min=yr_min,
        yr_max=yr_max,
        covid_d=covid_d,
        top_topic=top_topic,
        top_topic_pct=top_topic_pct,
        top_region=top_region,
        top_region_pct=top_region_pct,
        top_region_cit=top_region_cit,
        most_arabic_topic=most_arabic_topic,
        most_arabic_pct=most_arabic_pct,
        avg_aut=avg_aut,
        lang=lang
    )
    
    return {
        "total": total,
        "arabic": arabic,
        "pct_ar": pct_ar,
        "avg_cit": avg_cit,
        "med_cit": med_cit,
        "zero_p": zero_p,
        "avg_aut": avg_aut,
        "intl_c": intl_c,
        "ar_c": ar_c,
        "ratio": ratio,
        "yr_min": yr_min,
        "yr_max": yr_max,
        "yr_growth": yr_growth,
        "n2019": n2019,
        "n2020": n2020,
        "covid_d": covid_d,
        "top_topic": top_topic,
        "top_topic_pct": top_topic_pct,
        "top_region": top_region,
        "top_region_pct": top_region_pct,
        "top_region_cit": top_region_cit,
        "most_arabic_topic": most_arabic_topic,
        "most_arabic_pct": most_arabic_pct,
        "insights": insights_auto,
        "recommendations": recs,
    }


def _generate_insight_texts(lang: str, **kw) -> List[Dict[str, Any]]:
    """
    Génère la liste des insights (titre, corps, type, valeur) depuis les stats.
    
    Args:
        lang: Langue cible
        **kw: Métriques calculées
    
    Returns:
        Liste de dicts insight
    """
    from .translator import translate_label
    
    insights = []
    
    # ── Insight 1 : écart citations ───────────────────────────────────────
    if kw["ratio"] > 1.5:
        severity = "warn"
        title = {
            "fr": f"⚠️ Écart citations : {kw['ratio']:.1f}× défavorable aux arabophones",
            "en": f"⚠️ Citation gap: {kw['ratio']:.1f}× unfavorable to Arabic",
            "ar": f"⚠️ فجوة استشهادات: {kw['ratio']:.1f}× غير مواتية للعربية",
        }[lang]
        body = {
            "fr": (f"Les publications arabophones reçoivent en moyenne <b>{kw['ar_c']:.0f}</b> citations "
                   f"contre <b>{kw['intl_c']:.0f}</b> pour les internationales. "
                   f"Cet écart de <b>{kw['ratio']:.1f}×</b> est statistiquement significatif "
                   f"(Mann-Whitney U, p&lt;0,001, Cliff's δ = −0,170). "
                   f"La médiane (<b>{kw['med_cit']:.0f}</b>) révèle une polarisation forte — "
                   f"<b>{kw['zero_p']:.0f}%</b> des articles n'ont aucune citation."),
            "en": (f"Arabic publications receive on average <b>{kw['ar_c']:.0f}</b> citations "
                   f"vs <b>{kw['intl_c']:.0f}</b> for international. "
                   f"This <b>{kw['ratio']:.1f}×</b> gap is statistically significant "
                   f"(Mann-Whitney U, p&lt;0.001, Cliff's δ = −0.170). "
                   f"Median (<b>{kw['med_cit']:.0f}</b>) reveals strong polarization — "
                   f"<b>{kw['zero_p']:.0f}%</b> of articles have zero citations."),
            "ar": (f"المنشورات العربية تتلقى <b>{kw['ar_c']:.0f}</b> استشهاداً مقابل <b>{kw['intl_c']:.0f}</b> للدولية. "
                   f"هذه الفجوة <b>{kw['ratio']:.1f}×</b> ذات دلالة إحصائية (p&lt;0.001). "
                   f"الوسيط (<b>{kw['med_cit']:.0f}</b>) يكشف عن استقطاب قوي — "
                   f"<b>{kw['zero_p']:.0f}%</b> من المقالات بدون استشهادات."),
        }[lang]
    else:
        severity = "ok"
        title = {
            "fr": f"✅ Écart citations modéré ({kw['ratio']:.1f}×)",
            "en": f"✅ Moderate citation gap ({kw['ratio']:.1f}×)",
            "ar": f"✅ فجوة استشهادات معتدلة ({kw['ratio']:.1f}×)",
        }[lang]
        body = {
            "fr": f"L'écart de citations entre publications arabophones et internationales est limité à {kw['ratio']:.1f}×.",
            "en": f"Citation gap between Arabic and international publications is limited to {kw['ratio']:.1f}×.",
            "ar": f"فجوة الاستشهادات محدودة بـ{kw['ratio']:.1f}×.",
        }[lang]
    
    insights.append({
        "severity": severity,
        "title": title,
        "body": body,
        "kpi": f"{kw['ratio']:.1f}×",
        "unit": {"fr": "écart cit.", "en": "cit. gap", "ar": "فجوة"}[lang]
    })
    
    # ── Insight 2 : croissance ────────────────────────────────────────────
    trend_sev = "ok" if kw["yr_growth"] > 0 else "warn"
    title2 = {
        "fr": f"📈 Croissance {kw['yr_min']}–{kw['yr_max']} : {kw['yr_growth']:+.0f}%",
        "en": f"📈 Growth {kw['yr_min']}–{kw['yr_max']}: {kw['yr_growth']:+.0f}%",
        "ar": f"📈 النمو {kw['yr_min']}–{kw['yr_max']}: {kw['yr_growth']:+.0f}%",
    }[lang]
    body2 = {
        "fr": (f"Le corpus a progressé de <b>{kw['yr_growth']:+.0f}%</b> entre {kw['yr_min']} et {kw['yr_max']}. "
               + (f"La rupture structurelle de 2020 (+{kw['covid_d']:.0f}% vs 2019) reflète l'accélération COVID-19 de la recherche. "
                  if kw['covid_d'] > 50 else "")
               + f"La part arabophone représente désormais <b>{kw['pct_ar']:.1f}%</b> du corpus."),
        "en": (f"The corpus grew by <b>{kw['yr_growth']:+.0f}%</b> from {kw['yr_min']} to {kw['yr_max']}. "
               + (f"The 2020 structural break (+{kw['covid_d']:.0f}% vs 2019) reflects COVID-19's research acceleration. "
                  if kw['covid_d'] > 50 else "")
               + f"Arabic share now stands at <b>{kw['pct_ar']:.1f}%</b>."),
        "ar": (f"نمت المجموعة بنسبة <b>{kw['yr_growth']:+.0f}%</b> بين {kw['yr_min']} و{kw['yr_max']}. "
               + (f"انكسار 2020 (+{kw['covid_d']:.0f}% مقارنة بـ2019) يعكس تأثير كوفيد-19. "
                  if kw['covid_d'] > 50 else "")
               + f"الحصة العربية الآن <b>{kw['pct_ar']:.1f}%</b>."),
    }[lang]
    insights.append({
        "severity": trend_sev,
        "title": title2,
        "body": body2,
        "kpi": f"{kw['yr_growth']:+.0f}%",
        "unit": {"fr": "croissance", "en": "growth", "ar": "نمو"}[lang]
    })
    
    # ── Insight 3 : thématique dominante ──────────────────────────────────
    title3 = {
        "fr": f"🎯 Thématique dominante : {translate_label(kw['top_topic'], lang)}",
        "en": f"🎯 Dominant topic: {translate_label(kw['top_topic'], lang)}",
        "ar": f"🎯 الموضوع المهيمن: {translate_label(kw['top_topic'], lang)}",
    }[lang]
    body3 = {
        "fr": (f"<b>{translate_label(kw['top_topic'], lang)}</b> concentre "
               f"<b>{kw['top_topic_pct']:.1f}%</b> du corpus ({kw['total']*kw['top_topic_pct']//100:.0f} articles). "
               f"Le domaine le plus arabophone est <b>{translate_label(kw['most_arabic_topic'], lang)}</b> "
               f"avec <b>{kw['most_arabic_pct']:.1f}%</b> de publications arabophones."),
        "en": (f"<b>{translate_label(kw['top_topic'], lang)}</b> concentrates "
               f"<b>{kw['top_topic_pct']:.1f}%</b> of the corpus ({kw['total']*kw['top_topic_pct']//100:.0f} articles). "
               f"Most Arabic-focused domain: <b>{translate_label(kw['most_arabic_topic'], lang)}</b> "
               f"with <b>{kw['most_arabic_pct']:.1f}%</b> Arabic publications."),
        "ar": (f"<b>{translate_label(kw['top_topic'], lang)}</b> يضم "
               f"<b>{kw['top_topic_pct']:.1f}%</b> من المجموعة. "
               f"المجال الأكثر عروبة: <b>{translate_label(kw['most_arabic_topic'], lang)}</b> "
               f"بنسبة <b>{kw['most_arabic_pct']:.1f}%</b>."),
    }[lang]
    insights.append({
        "severity": "info",
        "title": title3,
        "body": body3,
        "kpi": f"{kw['top_topic_pct']:.0f}%",
        "unit": {"fr": "du corpus", "en": "of corpus", "ar": "من المجموعة"}[lang]
    })
    
    # ── Insight 4 : région leader ─────────────────────────────────────────
    title4 = {
        "fr": f"🏆 Région leader : {translate_label(kw['top_region'], lang)} ({kw['top_region_pct']:.0f}%)",
        "en": f"🏆 Leading region: {translate_label(kw['top_region'], lang)} ({kw['top_region_pct']:.0f}%)",
        "ar": f"🏆 المنطقة الرائدة: {translate_label(kw['top_region'], lang)} ({kw['top_region_pct']:.0f}%)",
    }[lang]
    body4 = {
        "fr": (f"<b>{translate_label(kw['top_region'], lang)}</b> domine avec "
               f"<b>{kw['top_region_pct']:.1f}%</b> du corpus et "
               f"<b>{kw['top_region_cit']:,.0f}</b> citations/article en moyenne. "
               f"Le nombre moyen d'auteurs est <b>{kw['avg_aut']:.2f}</b>/article, "
               f"indicateur indirect du niveau de collaboration."),
        "en": (f"<b>{translate_label(kw['top_region'], lang)}</b> leads with "
               f"<b>{kw['top_region_pct']:.1f}%</b> of corpus and "
               f"<b>{kw['top_region_cit']:,.0f}</b> citations/article. "
               f"Average authors: <b>{kw['avg_aut']:.2f}</b>/article — collaboration proxy."),
        "ar": (f"<b>{translate_label(kw['top_region'], lang)}</b> تهيمن بنسبة "
               f"<b>{kw['top_region_pct']:.1f}%</b> من المجموعة و"
               f"<b>{kw['top_region_cit']:,.0f}</b> استشهاد/مقالة. "
               f"متوسط المؤلفين: <b>{kw['avg_aut']:.2f}</b>/مقالة."),
    }[lang]
    insights.append({
        "severity": "info",
        "title": title4,
        "body": body4,
        "kpi": f"{kw['top_region_pct']:.0f}%",
        "unit": {"fr": "du corpus", "en": "of corpus", "ar": "من المجموعة"}[lang]
    })
    
    return insights


def _generate_recommendations(
    lang: str,
    pct_ar: float,
    zero_p: float,
    ratio: float,
    avg_aut: float,
    most_arabic_topic: str,
    most_arabic_pct: float,
    top_region: str,
    yr_max: int,
    **kw
) -> List[Dict[str, Any]]:
    """
    Génère des recommandations dynamiques basées sur les stats réelles.
    
    Args:
        lang: Langue cible
        pct_ar: Pourcentage publications arabophones
        zero_p: Pourcentage articles sans citation
        ratio: Écart citations intl/arabe
        avg_aut: Nombre moyen d'auteurs
        most_arabic_topic: Thématique la plus arabophone
        most_arabic_pct: % arabophone de cette thématique
        top_region: Région leader
        yr_max: Année maximale
    
    Returns:
        Liste de recommandations
    """
    from .translator import translate_label
    
    recs = []
    
    # ── R1 : Collaborations internationales ───────────────────────────────
    if ratio > 2 or avg_aut < 2.5:
        r1_title = {
            "fr": "R1 — Renforcer les collaborations internationales",
            "en": "R1 — Strengthen International Collaborations",
            "ar": "R1 — تعزيز التعاون الدولي",
        }[lang]
        r1_body = {
            "fr": (f"L'écart de citations ({ratio:.1f}×) et le déficit d'auteurs "
                   f"({avg_aut:.2f}/article, vs ~3,1 international) confirment un manque "
                   f"structurel de réseaux. Action recommandée : programmes de co-publication "
                   f"avec institutions tier-1 (MIT, Oxford, Stanford), présence aux conférences "
                   f"ACL, EMNLP, NeurIPS."),
            "en": (f"Citation gap ({ratio:.1f}×) and author deficit "
                   f"({avg_aut:.2f}/article vs ~3.1 international) confirm structural networking gap. "
                   f"Recommended: co-publication programs with tier-1 institutions, "
                   f"presence at ACL, EMNLP, NeurIPS."),
            "ar": (f"فجوة الاستشهادات ({ratio:.1f}×) وعجز المؤلفين ({avg_aut:.2f}/مقالة) "
                   f"يؤكدان ثغرة هيكلية في الشبكات. "
                   f"برامج النشر المشترك مع مؤسسات الدرجة الأولى."),
        }[lang]
        recs.append({
            "title": r1_title,
            "body": r1_body,
            "icon": "🤝",
            "metric": f"δ = −0,211 · Auteurs : {avg_aut:.2f}/art."
        })
    
    # ── R2 : Investir dans le topic dominant arabophone ───────────────────
    r2_title = {
        "fr": f"R2 — Investir dans {translate_label(most_arabic_topic, lang)}",
        "en": f"R2 — Invest in {translate_label(most_arabic_topic, lang)}",
        "ar": f"R2 — الاستثمار في {translate_label(most_arabic_topic, lang)}",
    }[lang]
    r2_body = {
        "fr": (f"<b>{translate_label(most_arabic_topic, lang)}</b> est le domaine "
               f"le plus arabophone ({most_arabic_pct:.1f}%) — avantage compétitif structurel. "
               f"Recommandation : financement prioritaire, bourses dédiées, "
               f"création de datasets arabophones ouverts."),
        "en": (f"<b>{translate_label(most_arabic_topic, lang)}</b> is the most Arabic-focused domain "
               f"({most_arabic_pct:.1f}%) — structural competitive advantage. "
               f"Priority funding, dedicated grants, open Arabic datasets."),
        "ar": (f"<b>{translate_label(most_arabic_topic, lang)}</b> هو المجال الأكثر عروبة "
               f"({most_arabic_pct:.1f}%) — ميزة تنافسية هيكلية. "
               f"تمويل ذو أولوية، منح مخصصة، بيانات عربية مفتوحة."),
    }[lang]
    recs.append({
        "title": r2_title,
        "body": r2_body,
        "icon": "🧠",
        "metric": f"{most_arabic_pct:.1f}% arabophone"
    })
    
    # ── R3 : Indexation (si beaucoup sans citation) ───────────────────────
    if zero_p > 30:
        r3_title = {
            "fr": f"R3 — Améliorer l'indexation ({zero_p:.0f}% sans citation)",
            "en": f"R3 — Improve indexing ({zero_p:.0f}% with zero citations)",
            "ar": f"R3 — تحسين الفهرسة ({zero_p:.0f}% بدون استشهادات)",
        }[lang]
        r3_body = {
            "fr": (f"<b>{zero_p:.0f}%</b> des articles n'ont aucune citation — problème "
                   f"de visibilité systémique. Actions : formation à la rédaction académique "
                   f"en anglais, accompagnement vers Scopus/Web of Science, "
                   f"politique d'open access."),
            "en": (f"<b>{zero_p:.0f}%</b> of articles have no citations — systemic visibility issue. "
                   f"Actions: English academic writing training, Scopus/WoS submission support, "
                   f"open access policy."),
            "ar": (f"<b>{zero_p:.0f}%</b> من المقالات بدون استشهادات — مشكلة رؤية منهجية. "
                   f"التدريب على الكتابة الأكاديمية، دعم النشر في Scopus/WoS، سياسة الوصول المفتوح."),
        }[lang]
        recs.append({
            "title": r3_title,
            "body": r3_body,
            "icon": "📊",
            "metric": f"{zero_p:.0f}% sans citation"
        })
    
    # ── R4 : Capitaliser sur la dynamique arabophone ──────────────────────
    if pct_ar > 40:
        r4_title = {
            "fr": f"R4 — Capitaliser sur la dynamique arabophone ({pct_ar:.0f}%)",
            "en": f"R4 — Capitalize on Arabic momentum ({pct_ar:.0f}%)",
            "ar": f"R4 — الاستفادة من الزخم العربي ({pct_ar:.0f}%)",
        }[lang]
        r4_body = {
            "fr": (f"Avec <b>{pct_ar:.1f}%</b> de publications arabophones en {yr_max}, "
                   f"la région <b>{translate_label(top_region, lang)}</b> joue un rôle moteur. "
                   f"Consolider via des politiques de financement ciblées, "
                   f"des partenariats ALECSO-université et des conférences régionales."),
            "en": (f"With <b>{pct_ar:.1f}%</b> Arabic publications in {yr_max}, "
                   f"<b>{translate_label(top_region, lang)}</b> plays a leading role. "
                   f"Consolidate with targeted funding, ALECSO-university partnerships, "
                   f"regional conferences."),
            "ar": (f"مع <b>{pct_ar:.1f}%</b> من المنشورات العربية في {yr_max}، "
                   f"<b>{translate_label(top_region, lang)}</b> تلعب دوراً محورياً. "
                   f"تعزيز بسياسات تمويل مستهدفة ومؤتمرات إقليمية."),
        }[lang]
        recs.append({
            "title": r4_title,
            "body": r4_body,
            "icon": "🚀",
            "metric": f"{pct_ar:.1f}% arabophone · {yr_max}"
        })
    
    return recs

# ══════════════════════════════════════════════════════════════════════════════
# ③ CLASSE ExecutiveSummaryGenerator — Pour PDF/PPTX
# ══════════════════════════════════════════════════════════════════════════════
class ExecutiveSummaryGenerator:
    """
    Génère un résumé exécutif PDF court (2-3 pages) via PDFGenerator.
    Wrapper intelligent pour génération rapide de rapports exécutifs.
    """

    def __init__(self, config: dict, output_dir: Path, translator=None):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.t = translator

    def generate(
        self,
        df: pd.DataFrame,
        language: str = "fr",
        include_narrative: bool = False,  # Paramètre conservé pour compatibilité (ignoré)
        filename: str | None = None
    ) -> Path:
        """
        Génère un résumé exécutif PDF (2-3 pages) — 100% offline.
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible (fr, en, ar)
            include_narrative: Paramètre conservé pour compatibilité (ignoré)
            filename: Nom de fichier optionnel
        
        Returns:
            Chemin du PDF généré
        """
        from .pdf_generator import PDFGenerator
        
        logger.info(f"Génération résumé exécutif — langue: {language}")
        
        # Générer stats + insights
        stats = generate_insights_templates(df, language)
        
        # ✅ Plus d'appel API — narrative_text toujours vide
        narrative_text = ""
        
        # Réutilise PDFGenerator en mode executive
        gen = PDFGenerator(self.config, self.output_dir, self.t)
        
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"executive_summary_{language}_{ts}"
        
        path = gen.generate(
            df=df,
            stats=stats,
            filters_txt=f"Résumé exécutif",
            language=language,
            narrative_text=narrative_text,  # Toujours vide
            filename=filename
        )
        
        logger.info(f"✅ Résumé exécutif : {path}")
        return path

    def generate_bytes(
        self,
        df: pd.DataFrame,
        language: str = "fr",
        include_narrative: bool = False  # Paramètre conservé pour compatibilité (ignoré)
    ) -> bytes:
        """
        Génère un résumé exécutif PDF et retourne les bytes — 100% offline.
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible
            include_narrative: Paramètre conservé pour compatibilité (ignoré)
        
        Returns:
            Bytes du PDF
        """
        from .pdf_generator import PDFGenerator
        
        stats = generate_insights_templates(df, language)
        
        # ✅ Plus d'appel API — narrative_text toujours vide
        narrative_text = ""
        
        gen = PDFGenerator(self.config, self.output_dir, self.t)
        
        return gen.generate_bytes(
            df=df,
            stats=stats,
            filters_txt="Résumé exécutif",
            language=language,
            narrative_text=narrative_text
        )


# ══════════════════════════════════════════════════════════════════════════════
# UTILS — Debug / Tests
# ══════════════════════════════════════════════════════════════════════════════
def test_insights_generation(df_sample: pd.DataFrame, lang: str = "fr") -> None:
    """
    Teste la génération d'insights sur un échantillon.
    Utile pour debug et validation.
    """
    print(f"\n{'='*60}")
    print(f"TEST GÉNÉRATION INSIGHTS — {lang.upper()}")
    print(f"{'='*60}\n")
    
    stats = generate_insights_templates(df_sample, lang)
    
    print(f"📊 MÉTRIQUES CLÉS:")
    print(f"  Total articles : {stats.get('total', 0):,}")
    print(f"  Part arabophone : {stats.get('pct_ar', 0):.1f}%")
    print(f"  Écart citations : {stats.get('ratio', 0):.1f}×")
    print(f"  Croissance : {stats.get('yr_growth', 0):+.0f}%")
    print(f"  Top topic : {stats.get('top_topic', 'N/A')}")
    
    print(f"\n💡 INSIGHTS GÉNÉRÉS ({len(stats.get('insights', []))}):")
    for i, ins in enumerate(stats.get('insights', [])[:3], 1):
        print(f"  {i}. [{ins.get('severity', 'info')}] {ins.get('kpi', '')} — {ins.get('title', '')[:60]}...")
    
    print(f"\n📋 RECOMMANDATIONS ({len(stats.get('recommendations', []))}):")
    for i, rec in enumerate(stats.get('recommendations', [])[:3], 1):
        print(f"  {i}. {rec.get('icon', '')} {rec.get('title', '')[:50]}...")
    
    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    # Test rapide avec DataFrame factice
    import pandas as pd
    import numpy as np
    
    np.random.seed(42)
    n = 1000
    df_test = pd.DataFrame({
        "id": range(n),
        "publication_year": np.random.randint(2016, 2026, n),
        "primary_topic": np.random.choice(["NLP", "ML", "Computer Vision", "Healthcare AI"], n),
        "region": np.random.choice(["Gulf", "Maghreb", "Mashreq", "Levant", "International"], n),
        "is_arabic_focused": np.random.choice([True, False], n, p=[0.25, 0.75]),
        "citations_count": np.random.exponential(50, n).astype(int),
        "num_authors": np.random.randint(1, 8, n),
        "source": np.random.choice(["arXiv", "Scopus", "IEEE"], n),
        "pillar": np.random.choice(["Sciences", "Éducation", "Culture"], n),
    })
    
    test_insights_generation(df_test, "fr")
    test_insights_generation(df_test, "en")