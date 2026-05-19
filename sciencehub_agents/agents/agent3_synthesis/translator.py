"""
translator.py — Gestion multilingue FR / EN / AR (RTL) — v3.0
Agent 3 — ScienceHub ALECSO
Dépendances :
pip install deep-translator arabic-reshaper python-bidi

Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════
LANG_CODES = {"fr": "fr", "en": "en", "ar": "ar"}
RTL_LANGUAGES = {"ar"}

# Cache de traduction (évite appels répétés à l'API)
_TRANS_CACHE: Dict[str, str] = {}


# ══════════════════════════════════════════════════════════════════════════════
# ① TRADUCTIONS STATIQUES — Dashboard + PDF/PPTX
# ══════════════════════════════════════════════════════════════════════════════
TR: Dict[str, Dict[str, str]] = {
    # ── Application ──────────────────────────────────────────────────────
    "app_title": {
        "fr": "ScienceHub ALECSO — Tableau de Bord Analytique",
        "en": "ScienceHub ALECSO — Analytics Dashboard",
        "ar": "ScienceHub ألكسو — لوحة التحليلات",
    },
    "app_sub": {
        "fr": "Analyse du corpus scientifique arabophone",
        "en": "Arabic scientific corpus analysis",
        "ar": "تحليل المجموعة العلمية العربية",
    },
    "app_org": {
        "fr": "Organisation Arabe pour l'Éducation, la Culture et les Sciences",
        "en": "Arab Organisation for Education, Culture and Science",
        "ar": "المنظمة العربية للتربية والثقافة والعلوم",
    },
    "db_error": {
        "fr": "❌ Connexion base de données impossible. Vérifiez PostgreSQL et les variables d'environnement.",
        "en": "❌ Cannot connect to database. Check PostgreSQL and environment variables.",
        "ar": "❌ تعذّر الاتصال بقاعدة البيانات. تحقق من PostgreSQL ومتغيرات البيئة.",
    },
    # Agent 3 — Boutons avancés
    "sec_advanced": {
        "fr": "🎯 Rapports avancés",
        "en": "🎯 Advanced Reports", 
        "ar": "🎯 تقارير متقدمة"
    },
    # traduire les labels des boutons :
    "btn_summary_label": {
        "fr": "📄 Résumé exécutif",
        "en": "📄 Executive Summary",
        "ar": "📄 ملخص تنفيذي"
    },
    "btn_regional_label": {
        "fr": "🌍 Fiches régionales", 
        "en": "🌍 Regional Profiles",
        "ar": "🌍 ملفات إقليمية"
    },
    # ── Sidebar / Filtres ───────────────────────────────────────────────
    "sec_filters": {"fr": "Filtres", "en": "Filters", "ar": "المرشحات"},
    "period": {"fr": "Période", "en": "Period", "ar": "الفترة"},
    "pillar": {"fr": "Pilier", "en": "Pillar", "ar": "الركيزة"},
    "region_f": {"fr": "Région", "en": "Region", "ar": "المنطقة"},
    "topic_f": {"fr": "Thématique", "en": "Topic", "ar": "الموضوع"},
    "corpus_type": {"fr": "Type corpus", "en": "Corpus type", "ar": "نوع المجموعة"},
    "all": {"fr": "Tous", "en": "All", "ar": "الكل"},
    "arabic_only": {"fr": "Arabophones", "en": "Arabic only", "ar": "عربي فقط"},
    "intl_only": {"fr": "Internationales", "en": "International", "ar": "دولي فقط"},
    "both": {"fr": "Complet", "en": "Full corpus", "ar": "الكامل"},
    "reset": {"fr": "↺ Réinitialiser", "en": "↺ Reset", "ar": "↺ إعادة"},
    "active_filters": {"fr": "filtres actifs", "en": "active filters", "ar": "مرشحات نشطة"},
    # ── Exports ─────────────────────────────────────────────────────────
    "sec_export": {"fr": "Exports", "en": "Exports", "ar": "التصدير"},
    "export_lang": {"fr": "Langue doc.", "en": "Doc language", "ar": "لغة الوثيقة"},
    "btn_pdf": {"fr": "📄 Rapport PDF", "en": "📄 PDF Report", "ar": "📄 تقرير PDF"},
    "btn_pptx": {"fr": "📊 Présentation PPT", "en": "📊 PPT", "ar": "📊 عرض PPT"},
    "dl_pdf": {"fr": "⬇ Télécharger PDF", "en": "⬇ Download PDF", "ar": "⬇ تحميل PDF"},
    "dl_pptx": {"fr": "⬇ Télécharger PPT", "en": "⬇ Download PPT", "ar": "⬇ تحميل PPT"},
    "dl_csv": {"fr": "⬇ Exporter CSV", "en": "⬇ Export CSV", "ar": "⬇ تصدير CSV"},
    "pdf_ready": {"fr": "✅ PDF prêt", "en": "✅ PDF ready", "ar": "✅ PDF جاهز"},
    "pptx_ready": {"fr": "✅ PPT prêt", "en": "✅ PPT ready", "ar": "✅ PPT جاهز"},
    "generating": {"fr": "Chargement...", "en": "Loading...", "ar": "جارٍ التحميل..."},
    "pdf_error": {"fr": "Erreur PDF", "en": "PDF error", "ar": "خطأ PDF"},
    # ── KPIs ────────────────────────────────────────────────────────────
    "kpi_total": {"fr": "Articles analysés", "en": "Articles analysed", "ar": "المقالات"},
    "kpi_arabic": {"fr": "Arabophones", "en": "Arabic pubs", "ar": "العربية"},
    "kpi_intl": {"fr": "Internationales", "en": "International", "ar": "الدولية"},
    "kpi_cit": {"fr": "Citations moy.", "en": "Avg citations", "ar": "متوسط الاستشهادات"},
    "kpi_zero": {"fr": "Sans citation", "en": "Zero citations", "ar": "بدون استشهادات"},
    "kpi_authors": {"fr": "Auteurs/article", "en": "Authors/article", "ar": "مؤلفون/مقالة"},
    # ── Onglets ─────────────────────────────────────────────────────────
    "tab_overview": {"fr": "📊 Vue d'ensemble", "en": "📊 Overview", "ar": "📊 نظرة عامة"},
    "tab_geo": {"fr": "🌍 Géographie", "en": "🌍 Geography", "ar": "🌍 الجغرافيا"},
    "tab_topics": {"fr": "🎯 Thématiques", "en": "🎯 Topics", "ar": "🎯 المواضيع"},
    "tab_impact": {"fr": "📈 Impact", "en": "📈 Impact", "ar": "📈 التأثير"},
    "tab_insights": {"fr": "💡 Insights", "en": "💡 Insights", "ar": "💡 الرؤى"},
    "tab_data": {"fr": "🗂️ Données", "en": "🗂️ Data", "ar": "🗂️ البيانات"},
    "tab_glossary": {"fr": "📖 Glossaire", "en": "📖 Glossary", "ar": "📖 المصطلحات"},
    "tab_chat": {"fr": "💬 Assistant AI", "en": "💬 AI Assistant", "ar": "💬 المساعد الذكي"}, 
    # ── Graphiques ──────────────────────────────────────────────────────
    "g_pub_year": {"fr": "Publications annuelles", "en": "Annual Publications", "ar": "المنشورات السنوية"},
    "g_pct_ar": {"fr": "Part arabophone (%)", "en": "Arabic Share (%)", "ar": "الحصة العربية (%)"},
    "g_sources": {"fr": "Répartition par source", "en": "By Source", "ar": "حسب المصدر"},
    "g_pillar": {"fr": "Par pilier ALECSO", "en": "By ALECSO Pillar", "ar": "حسب الركيزة"},
    "g_region": {"fr": "Comparaison régionale", "en": "Regional Comparison", "ar": "المقارنة الإقليمية"},
    "g_heatmap": {"fr": "Thématiques × Régions (%)", "en": "Topics × Regions (%)", "ar": "المواضيع × المناطق (%)"},
    "g_region_evo": {"fr": "Évolution par région", "en": "Evolution by Region", "ar": "التطور حسب المنطقة"},
    "g_topic_bub": {"fr": "Volume · Citations · Taux arabophone", "en": "Volume · Citations · Arabic Rate", "ar": "الحجم · الاستشهادات · النسبة"},
    "g_topic_vol": {"fr": "Volume par thématique", "en": "Volume by Topic", "ar": "الحجم حسب الموضوع"},
    "g_topic_pct": {"fr": "Taux arabophone (%)", "en": "Arabic Rate (%)", "ar": "النسبة العربية (%)"},
    "g_topic_evo": {"fr": "Évolution des thématiques", "en": "Topics Evolution", "ar": "تطور المواضيع"},
    "g_cit_gap": {"fr": "Écart citations : arabe vs intl", "en": "Citation Gap: Arabic vs Intl", "ar": "فجوة الاستشهادات"},
    "g_cit_box": {"fr": "Distribution citations par thématique", "en": "Citation Distribution by Topic", "ar": "توزيع الاستشهادات"},
    "g_cit_hist": {"fr": "Histogramme des citations", "en": "Citation Histogram", "ar": "مدرج الاستشهادات"},
    # ── Labels ──────────────────────────────────────────────────────────
    "lbl_year": {"fr": "Année", "en": "Year", "ar": "السنة"},
    "lbl_total": {"fr": "Total", "en": "Total", "ar": "الإجمالي"},
    "lbl_arabic": {"fr": "Arabophone", "en": "Arabic", "ar": "عربي"},
    "lbl_intl": {"fr": "International", "en": "International", "ar": "دولي"},
    "lbl_pct": {"fr": "% Arabophone", "en": "% Arabic", "ar": "% عربي"},
    "lbl_cit_moy": {"fr": "Cit. moy.", "en": "Avg cit.", "ar": "متوسط الاستشهادات"},
    "lbl_cit_med": {"fr": "Méd. cit.", "en": "Med. cit.", "ar": "وسيط الاستشهادات"},
    "lbl_region": {"fr": "Région", "en": "Region", "ar": "المنطقة"},
    "lbl_topic": {"fr": "Thématique", "en": "Topic", "ar": "الموضوع"},
    "lbl_source": {"fr": "Source", "en": "Source", "ar": "المصدر"},
    "lbl_pillar": {"fr": "Pilier", "en": "Pillar", "ar": "الركيزة"},
    "lbl_authors": {"fr": "Auteurs", "en": "Authors", "ar": "المؤلفون"},
    "lbl_country": {"fr": "Pays", "en": "Country", "ar": "البلد"},
    "lbl_nb_countries": {"fr": "Nombre de pays", "en": "Number of countries", "ar": "عدد الدول"},
    "g_country_heatmap": {"fr": "Répartition thématique par pays", "en": "Topic Distribution by Country", "ar": "التوزيع الموضوعي حسب البلد"},
    "g_country_evo": {"fr": "Évolution des publications par pays", "en": "Publications Evolution by Country", "ar": "تطور المنشورات حسب البلد"},
    "sec_countries": {"fr": "Analyse par pays", "en": "Country Analysis", "ar": "التحليل حسب البلد"},
    # ── Tri / Données ───────────────────────────────────────────────────
    "sort_by": {"fr": "Trier par", "en": "Sort by", "ar": "ترتيب حسب"},
    "sort_desc": {"fr": "↓ Décroissant", "en": "↓ Descending", "ar": "↓ تنازلي"},
    "sort_asc": {"fr": "↑ Croissant", "en": "↑ Ascending", "ar": "↑ تصاعدي"},
    "rows_shown": {"fr": "{n:,} lignes affichées", "en": "{n:,} rows shown", "ar": "{n:,} صف معروض"},
    "no_data": {"fr": "⚠️ Aucun article pour ces filtres.", "en": "⚠️ No articles match.", "ar": "⚠️ لا توجد مقالات."},
    "sort_citations": {"fr": "Citations", "en": "Citations", "ar": "الاستشهادات"},
    "sort_year": {"fr": "Année", "en": "Year", "ar": "السنة"},
    "sort_authors": {"fr": "Auteurs", "en": "Authors", "ar": "المؤلفون"},
    # ── Colonnes tableau ────────────────────────────────────────────────
    "col_year": {"fr": "Année", "en": "Year", "ar": "السنة"},
    "col_topic": {"fr": "Thématique", "en": "Topic", "ar": "الموضوع"},
    "col_region": {"fr": "Région", "en": "Region", "ar": "المنطقة"},
    "col_arabic": {"fr": "Type", "en": "Type", "ar": "النوع"},
    "col_cit": {"fr": "Citations", "en": "Citations", "ar": "الاستشهادات"},
    "col_authors": {"fr": "Auteurs", "en": "Authors", "ar": "المؤلفون"},
    "col_source": {"fr": "Source", "en": "Source", "ar": "المصدر"},
    "col_pillar": {"fr": "Pilier", "en": "Pillar", "ar": "الركيزة"},
    # ── PDF ─────────────────────────────────────────────────────────────
    "pdf_title": {"fr": "Analyse du Corpus Scientifique Arabophone", "en": "Arabic Scientific Corpus Analysis", "ar": "تحليل المجموعة العلمية العربية"},
    "pdf_org": {"fr": "ALECSO", "en": "ALECSO", "ar": "ألكسو"},
    "pdf_filters": {"fr": "Filtres", "en": "Filters", "ar": "المرشحات"},
    "pdf_s2": {"fr": "Tendances temporelles", "en": "Temporal Trends", "ar": "الاتجاهات الزمنية"},
    "pdf_s3": {"fr": "Analyse géographique", "en": "Geographic Analysis", "ar": "التحليل الجغرافي"},
    "pdf_s4": {"fr": "Analyse thématique", "en": "Thematic Analysis", "ar": "التحليل الموضوعي"},
    "pdf_s5": {"fr": "Recommandations", "en": "Recommendations", "ar": "التوصيات"},
    "pdf_s6": {"fr": "Analyse narrative (IA)", "en": "AI Narrative Analysis", "ar": "التحليل السردي (ذكاء اصطناعي)"},
    "pdf_gen_by": {"fr": "Généré par ScienceHub ALECSO — Agent 3", "en": "Generated by ScienceHub ALECSO — Agent 3", "ar": "تم الإنشاء بواسطة ScienceHub ألكسو"},
    "pdf_obs": {"fr": "Observation clé", "en": "Key observation", "ar": "ملاحظة رئيسية"},
    # ── PPTX ────────────────────────────────────────────────────────────
    "ppt_title": {"fr": "Analyse du Corpus Scientifique Arabophone", "en": "Arabic Scientific Corpus Analysis", "ar": "تحليل المجموعة العلمية العربية"},
    "ppt_org": {"fr": "ALECSO", "en": "ALECSO", "ar": "ألكسو"},
    "ppt_filters": {"fr": "Filtres", "en": "Filters", "ar": "المرشحات"},
    "ppt_s1": {"fr": "Vue d'ensemble", "en": "Overview", "ar": "نظرة عامة"},
    "ppt_s2": {"fr": "Tendances temporelles", "en": "Temporal Trends", "ar": "الاتجاهات الزمنية"},
    "ppt_s3": {"fr": "Analyse géographique", "en": "Geographic Analysis", "ar": "التحليل الجغرافي"},
    "ppt_s4": {"fr": "Analyse thématique", "en": "Thematic Analysis", "ar": "التحليل الموضوعي"},
    "ppt_s5": {"fr": "Recommandations", "en": "Recommendations", "ar": "التوصيات"},
    "ppt_thanks": {"fr": "Merci pour votre attention", "en": "Thank you", "ar": "شكراً على انتباهكم"},
    "ppt_gen_by": {"fr": "Généré par ScienceHub ALECSO — Agent 3", "en": "Generated by ScienceHub ALECSO — Agent 3", "ar": "تم الإنشاء بواسطة ScienceHub ألكسو"},
    # ── Insights ────────────────────────────────────────────────────────
    "ins_section_kpi": {"fr": "Chiffres clés", "en": "Key figures", "ar": "الأرقام الرئيسية"},
    "ins_section_analysis": {"fr": "Analyses approfondies", "en": "In-depth analyses", "ar": "تحليلات معمّقة"},
    "ins_section_reco": {"fr": "Recommandations stratégiques", "en": "Strategic Recommendations", "ar": "التوصيات الاستراتيجية"},
    "btn_narrative": {"fr": "🤖 Générer analyse narrative (Claude AI)", "en": "🤖 Generate narrative analysis (Claude AI)", "ar": "🤖 إنشاء تحليل سردي (Claude AI)"},
    "narrative_generating": {"fr": "⏳ Claude génère l'analyse...", "en": "⏳ Claude is generating...", "ar": "⏳ جارٍ الإنشاء..."},
    "narrative_ready": {"fr": "✅ Analyse narrative générée", "en": "✅ Narrative analysis ready", "ar": "✅ التحليل السردي جاهز"},
    "narrative_error": {"fr": "⚠️ Erreur API Claude. Analyse template utilisée.", "en": "⚠️ Claude API error. Template analysis used.", "ar": "⚠️ خطأ في API Claude. تم استخدام القالب."},
    # ── Glossaire ───────────────────────────────────────────────────────
    "glos_title": {"fr": "Glossaire des termes statistiques et techniques", "en": "Glossary of Statistical and Technical Terms", "ar": "مصطلحات إحصائية وتقنية"},
    "glos_sub": {"fr": "Définitions des indicateurs avec leurs valeurs sur le corpus filtré.", "en": "Indicator definitions with their values on the filtered corpus.", "ar": "تعريفات المؤشرات مع قيمها على المجموعة المفلترة."},
    "glos_filter": {"fr": "Filtrer par catégorie", "en": "Filter by category", "ar": "تصفية حسب الفئة"},
    "glos_search": {"fr": "Rechercher un terme...", "en": "Search a term...", "ar": "ابحث عن مصطلح..."},
    "glos_dl": {"fr": "⬇ Télécharger le glossaire (CSV)", "en": "⬇ Download glossary (CSV)", "ar": "⬇ تحميل المصطلحات CSV"},
    # ── Footer ──────────────────────────────────────────────────────────
    "footer": {"fr": "© 2026 ScienceHub ALECSO — Organisation Arabe pour l'Éducation, la Culture et les Sciences.", "en": "© 2026 ScienceHub ALECSO — Arab Organisation for Education, Culture and Science.", "ar": "© 2026 ScienceHub ألكسو — المنظمة العربية للتربية والثقافة والعلوم."},
    # ── Rapports (PDF/PPTX generators) ──────────────────────────────────
    "report_title": {"fr": "Analyse du Corpus Scientifique Arabophone", "en": "Arabic Scientific Corpus Analysis", "ar": "تحليل المجموعة العلمية العربية"},
    "executive_summary": {"fr": "Résumé Exécutif", "en": "Executive Summary", "ar": "الملخص التنفيذي"},
    "table_of_contents": {"fr": "Table des Matières", "en": "Table of Contents", "ar": "جدول المحتويات"},
    "introduction": {"fr": "Introduction et Contexte", "en": "Introduction & Context", "ar": "المقدمة والسياق"},
    "descriptive_stats": {"fr": "Statistiques Descriptives", "en": "Descriptive Statistics", "ar": "الإحصاءات الوصفية"},
    "temporal_trends": {"fr": "Tendances Temporelles", "en": "Temporal Trends", "ar": "الاتجاهات الزمنية"},
    "comparative_analysis": {"fr": "Analyse Comparative", "en": "Comparative Analysis", "ar": "التحليل المقارن"},
    "clustering": {"fr": "Clustering Thématique", "en": "Thematic Clustering", "ar": "التجميع الموضوعي"},
    "regression": {"fr": "Modélisation Explicative (OLS)", "en": "Explanatory Modelling (OLS)", "ar": "النمذجة التفسيرية"},
    "conclusion": {"fr": "Conclusions & Recommandations", "en": "Conclusions & Recommendations", "ar": "الخلاصة والتوصيات"},
    "publications": {"fr": "Publications", "en": "Publications", "ar": "المنشورات"},
    "citations": {"fr": "Citations", "en": "Citations", "ar": "الاستشهادات"},
    "arabic": {"fr": "Arabophone", "en": "Arabic-focused", "ar": "عربي"},
    "international": {"fr": "International", "en": "International", "ar": "دولي"},
    "topic": {"fr": "Thématique", "en": "Topic", "ar": "الموضوع"},
    "region": {"fr": "Région", "en": "Region", "ar": "المنطقة"},
    "authors": {"fr": "Auteurs", "en": "Authors", "ar": "المؤلفون"},
    "entities": {"fr": "Entités", "en": "Entities", "ar": "الكيانات"},
    "total_articles": {"fr": "Total articles", "en": "Total articles", "ar": "إجمالي المقالات"},
    "arabic_share": {"fr": "Part arabophone", "en": "Arabic share", "ar": "الحصة العربية"},
    "avg_citations": {"fr": "Citations moyennes", "en": "Average citations", "ar": "متوسط الاستشهادات"},
    "structural_break": {"fr": "Rupture structurelle", "en": "Structural break", "ar": "كسر هيكلي"},
    "prepared_by": {"fr": "Préparé par", "en": "Prepared by", "ar": "أعدّه"},
    "date": {"fr": "Date", "en": "Date", "ar": "التاريخ"},
    "technical_report": {"fr": "Rapport Technique", "en": "Technical Report", "ar": "التقرير التقني"},
    "executive_report": {"fr": "Rapport Exécutif", "en": "Executive Report", "ar": "التقرير التنفيذي"},
    # ── Régions (noms propres) ──────────────────────────────────────────
    "Gulf": {"fr": "Golfe", "en": "Gulf", "ar": "الخليج"},
    "Maghreb": {"fr": "Maghreb", "en": "Maghreb", "ar": "المغرب العربي"},
    "Mashreq": {"fr": "Machreq", "en": "Mashreq", "ar": "المشرق"},
    "Levant": {"fr": "Levant", "en": "Levant", "ar": "بلاد الشام"},
    "International": {"fr": "International", "en": "International", "ar": "دولي"},
    # ── Recommandations ─────────────────────────────────────────────────
    "rec_increase_collaboration": {"fr": "Renforcer les collaborations internationales", "en": "Strengthen international collaborations", "ar": "تعزيز التعاون الدولي"},
    "rec_boost_citations": {"fr": "Améliorer la visibilité des publications arabophones", "en": "Improve visibility of Arabic publications", "ar": "تحسين رؤية المنشورات العربية"},
    "rec_focus_nlp": {"fr": "Concentrer les efforts sur le TAL arabophone", "en": "Focus efforts on Arabic NLP", "ar": "تركيز الجهود على معالجة اللغة العربية"},
        # ── ChatBot Agent 4 — Clés unifiées avec le dashboard ─────────────
    "chat_title": {"fr": "Assistant ScienceHub", "en": "ScienceHub Assistant", "ar": "مساعد ساينس هب العلمي"},
    "chat_subtitle": {
        "fr": "Posez vos questions en langage naturel sur le corpus des publications scientifiques.",
        "en": "Ask questions in natural language about the corpus of scientific publications.",
        "ar": "اطرح أسئلتك باللغة الطبيعية حول مجموعة المنشورات العلمية.",
    },
    "chat_placeholder": {
        "fr": "Ex: Quelles sont les tendances en NLP arabophone depuis 2020 ?",
        "en": "Ex: What are the trends in Arabic NLP since 2020?",
        "ar": "مثال: ما هي اتجاهات معالجة اللغة العربية منذ 2020؟",
    },
    "chat_sources": {"fr": "Sources utilisées", "en": "Sources used", "ar": "المصادر المستخدمة"},
    "chat_suggestions": {"fr": "Questions suggérées", "en": "Suggested questions", "ar": "أسئلة مقترحة"},
    "chat_error": {"fr": "Erreur lors du traitement", "en": "Processing error", "ar": "خطأ في المعالجة"},
    "chat_conversations": {"fr": "Conversations", "en": "Conversations", "ar": "المحادثات"},
    "chat_clear": {"fr": "Effacer", "en": "Clear", "ar": "مسح"},
    "chat_ollama_offline": {"fr": "Ollama hors ligne", "en": "Ollama offline", "ar": "أولاما غير متصل"},
    "chat_limit_reached": {
        "fr": "Limite de {max_history} conversations atteinte",
        "en": "Limit of {max_history} conversations reached",
        "ar": "تم الوصول إلى حد {max_history} محادثة",
    },
    "chat_view_article": {"fr": "Voir l'article", "en": "View article", "ar": "عرض المقالة"},
    "chat_arabic": {"fr": "Arabophone", "en": "Arabic-focused", "ar": "عربي"},
    "chat_suggestions_label": {"fr": "💡 Suggestions", "en": "💡 Suggestions", "ar": "💡 اقتراحات"},
    "chat_no_sources": {"fr": "Aucune source trouvée", "en": "Nso sources found", "ar": "لم يتم العثور على مصادر"},
}

# Traductions pour le ChatBot Agent 4
TRANSLATIONS_CHAT = {
    "fr": {
        "chat_title": "Assistant ScienceHub",
        "chat_subtitle": "Posez vos questions en langage naturel sur le corpus des publications scientifiques.",
        "chat_placeholder": "Ex: Quelles sont les tendances en NLP arabophone depuis 2020 ?",
        "chat_sources": "Sources utilisées",
        "chat_suggestions": "Questions suggérées",
        "chat_error": "Erreur lors du traitement de votre question",
        "chat_help_title": "Comment utiliser ce ChatBot ?",
        "chat_help_examples": "Exemples de questions",
        "chat_help_limits": "Limites du système",
        "lbl_country": "Pays",
        "g_country_heatmap": "Répartition thématique par pays",
        "g_country_evo": "Évolution des publications par pays",
        "sec_countries": "Analyse par pays",
    },
    "en": {
        "chat_title": "ScienceHub Assistant",
        "chat_subtitle": "Ask questions in natural language about the corpus of scientific publications.",
        "chat_placeholder": "Ex: What are the trends in Arabic NLP since 2020?",
        "chat_sources": "Sources used",
        "chat_suggestions": "Suggested questions",
        "chat_error": "Error processing your question",
        "chat_help_title": "How to use this ChatBot?",
        "chat_help_examples": "Example questions",
        "chat_help_limits": "System limitations",
        "lbl_country": "Country",
        "g_country_heatmap": "Topic Distribution by Country",
        "g_country_evo": "Publications Evolution by Country",
        "sec_countries": "Country Analysis",
    },
    "ar": {
        "chat_title": "مساعد ساينس هب",
        "chat_subtitle": "اطرح أسئلتك باللغة الطبيعية حول مجموعة المنشورات العلمية.",
        "chat_placeholder": "مثال: ما هي اتجاهات معالجة اللغة العربية منذ 2020؟",
        "chat_sources": "المصادر المستخدمة",
        "chat_suggestions": "أسئلة مقترحة",
        "chat_error": "خطأ في معالجة سؤالك",
        "chat_help_title": "كيفية استخدام هذا الشات بوت؟",
        "chat_help_examples": "أمثلة على الأسئلة",
        "chat_help_limits": "حدود النظام",
        "lbl_country": "البلد",
        "g_country_heatmap": "توزيع المواضيع حسب البلد",
        "g_country_evo": "تطور المنشورات حسب البلد",
        "sec_countries": "التحليل حسب البلد",
    }
}

# Fonction helper pour récupérer les traductions chat
def T_chat(key: str, lang: str) -> str:
    return TRANSLATIONS_CHAT.get(lang, TRANSLATIONS_CHAT["fr"]).get(key, key)

# ══════════════════════════════════════════════════════════════════════════════
# ② TRADUCTION DYNAMIQUE — deep-translator (gratuit, sans clé API)
# ══════════════════════════════════════════════════════════════════════════════
def auto_translate(text: str, target_lang: str, source_lang: str = "auto") -> str:
    """
    Traduit automatiquement avec Google Translate (deep-translator, gratuit).
    Cache local pour éviter les appels répétés.
    Fallback : retourne le texte original si la traduction échoue.
    
    Args:
        text: Texte à traduire
        target_lang: Langue cible (fr, en, ar)
        source_lang: Langue source (défaut: auto-détection)
    
    Returns:
        Texte traduit ou original si erreur
    """
    if not text or target_lang in ("fr", source_lang):
        return text
    
    # Cache key (limite à 80 chars pour éviter clés trop longues)
    cache_key = f"{source_lang}:{target_lang}:{text[:80]}"
    if cache_key in _TRANS_CACHE:
        return _TRANS_CACHE[cache_key]
    
    try:
        from deep_translator import GoogleTranslator
        result = GoogleTranslator(source=source_lang, target=target_lang).translate(text)
        _TRANS_CACHE[cache_key] = result or text
        return _TRANS_CACHE[cache_key]
    except ImportError:
        logger.warning("⚠️ deep-translator non installé — pip install deep-translator")
        _TRANS_CACHE[cache_key] = text
        return text
    except Exception as e:
        logger.warning(f"⚠️ Traduction échouée: {e}")
        _TRANS_CACHE[cache_key] = text
        return text


def translate_label(text: str, lang: str) -> str:
    """
    Traduit un label dynamique (topic, région, pilier) vers la langue cible.
    Utilise le cache pour éviter les appels répétés.
    
    Args:
        text: Label à traduire (ex: "Natural Language Processing")
        lang: Langue cible (fr, en, ar)
    
    Returns:
        Texte traduit ou original
    """
    if lang == "fr":
        return text  # Français = langue source, pas de traduction
    return auto_translate(text, target_lang=lang, source_lang="fr")


def clear_cache() -> None:
    """Vide le cache de traduction (utile pour tests ou changement de session)."""
    _TRANS_CACHE.clear()
    logger.info("✓ Cache de traduction vidé")


# ══════════════════════════════════════════════════════════════════════════════
# ③ FONCTION T() — Lookup avec fallback et formatage
# ══════════════════════════════════════════════════════════════════════════════
def T(key: str, lang: str, **kw) -> str:
    """
    Lookup de traduction avec fallback et formatage optionnel.
    
    Args:
        key: Clé de traduction (ex: "kpi_total")
        lang: Langue cible (fr, en, ar)
        **kw: Arguments de formatage (ex: n=100 pour "{n:,}")
    
    Returns:
        Texte traduit et formaté
    """
    val = TR.get(key, {}).get(lang) or TR.get(key, {}).get("fr") or key
    try:
        return val.format(**kw) if kw else val
    except Exception:
        return val


# ══════════════════════════════════════════════════════════════════════════════
# ④ CLASSE Translator — Pour PDF/PPTX generators
# ══════════════════════════════════════════════════════════════════════════════
class Translator:
    """
    Classe Translator pour PDF/PPTX generators.
    Supporte FR/EN/AR avec détection RTL automatique.
    """

    def __init__(self, language: str = "fr"):
        if language not in ("fr", "en", "ar"):
            logger.warning(f"Langue inconnue '{language}', fallback sur 'fr'")
            language = "fr"
        self.language = language
        self.is_rtl = language in RTL_LANGUAGES
        logger.info(f"Translator initialisé — langue: {language}, RTL: {self.is_rtl}")

    def t(self, key: str, fallback: str | None = None) -> str:
        """
        Traduit une clé statique depuis le dict TR.
        
        Args:
            key: Clé de traduction
            fallback: Valeur de fallback si clé inconnue
        
        Returns:
            Texte traduit
        """
        entry = TR.get(key)
        if entry is None:
            return fallback if fallback is not None else key
        return entry.get(self.language, entry.get("fr", key))

    def translate_dynamic(self, text: str) -> str:
        """
        Traduit un texte dynamique (ex: nom de topic inconnu).
        
        Args:
            text: Texte à traduire
        
        Returns:
            Texte traduit
        """
        return translate_label(text, self.language)

    def get_html_dir(self) -> str:
        """Retourne la direction HTML (rtl/ltr)."""
        return "rtl" if self.is_rtl else "ltr"

    def get_css_direction(self) -> str:
        """Retourne le CSS pour direction texte."""
        return "direction: rtl; text-align: right;" if self.is_rtl else ""

    @staticmethod
    def available_languages() -> list[str]:
        """Retourne la liste des langues disponibles."""
        return ["fr", "en", "ar"]


# ══════════════════════════════════════════════════════════════════════════════
# ⑤ RTL HELPERS — Pour PDF/PPTX (arabic-reshaper + bidi)
# ══════════════════════════════════════════════════════════════════════════════
def apply_rtl(text: str, lang: str) -> str:
    """
    Applique le reshaping + bidi pour l'arabe.
    À utiliser dans PDF/PPTX generators pour affichage correct.
    
    Args:
        text: Texte à traiter
        lang: Langue du texte
    
    Returns:
        Texte avec RTL appliqué si arabe
    """
    if lang != "ar" or not text:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except ImportError:
        logger.warning("⚠️ arabic-reshaper/bidi non installé — pip install arabic-reshaper python-bidi")
        return text
    except Exception as e:
        logger.warning(f"⚠️ RTL processing failed: {e}")
        return text


# ══════════════════════════════════════════════════════════════════════════════
# UTILS — Debug / Tests
# ══════════════════════════════════════════════════════════════════════════════
def list_available_keys() -> list[str]:
    """Retourne la liste de toutes les clés de traduction disponibles."""
    return list(TR.keys())


def test_translations(lang: str = "fr") -> None:
    """
    Teste les traductions pour une langue donnée.
    Utile pour debug et validation.
    """
    print(f"\n{'='*60}")
    print(f"TEST TRADUCTIONS — {lang.upper()}")
    print(f"{'='*60}\n")
    
    test_keys = [
        "app_title", "kpi_total", "btn_pdf", "tab_overview",
        "pdf_title", "ppt_title", "ins_section_kpi"
    ]
    
    for key in test_keys:
        translated = T(key, lang)
        print(f"{key:25} → {translated}")
    
    # Test traduction dynamique
    print(f"\n{'─'*60}")
    print("TRADUCTION DYNAMIQUE:")
    dynamic_texts = ["Natural Language Processing", "Machine Learning", "Gulf", "Maghreb"]
    for txt in dynamic_texts:
        translated = translate_label(txt, lang)
        print(f"  {txt:35} → {translated}")
    
    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    # Test rapide
    import sys
    lang = sys.argv[1] if len(sys.argv) > 1 else "fr"
    test_translations(lang)