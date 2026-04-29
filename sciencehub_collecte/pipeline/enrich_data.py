"""
Enrichissement OPTIMISÉ - Détection arabe améliorée
Version 2.0 : Taux détection attendu ~20-25%
"""

import os
import re
from datetime import datetime
from database_postgresql import Database
import logging
from tqdm import tqdm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MOTS-CLÉS ARABES ÉTENDUS (VERSION COMPLÈTE)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ARABIC_KEYWORDS = {
    # Termes génériques
    'arabic', 'arab', 'arabian', 'arabic language', 'arab world',
    'arabic-speaking', 'arabophone', 'arabic text', 'arabic speech',
    
    # Dialectes régionaux
    'levantine', 'levantine arabic', 'shami',
    'egyptian', 'egyptian arabic', 'masri',
    'maghrebi', 'maghrebi arabic', 'darija', 'tunisian', 'moroccan', 'algerian',
    'gulf', 'gulf arabic', 'khaliji', 'emirati', 'saudi',
    'iraqi', 'iraqi arabic',
    'sudanese', 'sudanese arabic',
    'palestinian', 'jordanian', 'lebanese', 'syrian',
    
    # Standard
    'msa', 'modern standard arabic', 'classical arabic', 'fusha',
    
    # NLP spécifique
    'arabic nlp', 'arabic natural language processing',
    'arabic machine translation', 'arabic sentiment analysis',
    'arabic named entity recognition', 'arabic ner',
    'arabic information retrieval', 'arabic text mining',
    'arabic speech recognition', 'arabic asr',
    
    # Modèles et outils
    'arabert', 'arbert', 'camel', 'camel tools', 'cameltools',
    'bert-arabic', 'arabic-bert', 'marbert', 'qarbert',
    'farasa', 'madamira', 'safar',
    
    # Datasets connus
    'madar', 'padic', 'arsas', 'labr', 'sanad',
    'arabic gigaword', 'artwitter', 'osact',
    'wanlp', 'arabic treebank', 'atb',
    
    # Géographie
    'mena', 'mena region', 'middle east', 'north africa',
    'gcc', 'gcc countries', 'gulf cooperation council',
    'arab states', 'arabic countries',
    
    # Organisations
    'alecso', 'arab league',
    
    # Code-switching
    'arabic-english', 'arabizi', 'franco-arabic',
    
    # Linguistique
    'semitic', 'semitic languages',
    'diglossia', 'diglossic',
    'arabic morphology', 'arabic syntax', 'arabic phonology',
    'root-and-pattern', 'tri-consonantal',
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# INSTITUTIONS ÉTENDUES (100+ universités/instituts)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

INSTITUTION_COUNTRY_MAP = {
    # ═══════════════════════════════════════════════════════════
    # ARABIE SAOUDITE
    # ═══════════════════════════════════════════════════════════
    'KAUST': 'Saudi Arabia',
    'King Abdullah University': 'Saudi Arabia',
    'King Saud University': 'Saudi Arabia',
    'King Abdulaziz University': 'Saudi Arabia',
    'King Fahd University': 'Saudi Arabia',
    'KFUPM': 'Saudi Arabia',
    'Imam University': 'Saudi Arabia',
    'Imam Muhammad': 'Saudi Arabia',
    'Umm Al-Qura': 'Saudi Arabia',
    'Princess Nourah': 'Saudi Arabia',
    'Taibah University': 'Saudi Arabia',
    'King Khalid University': 'Saudi Arabia',
    'Qassim University': 'Saudi Arabia',
    
    # ═══════════════════════════════════════════════════════════
    # ÉMIRATS ARABES UNIS
    # ═══════════════════════════════════════════════════════════
    'MBZUAI': 'UAE',
    'Mohamed bin Zayed University': 'UAE',
    'UAE University': 'UAE',
    'United Arab Emirates University': 'UAE',
    'Khalifa University': 'UAE',
    'American University of Sharjah': 'UAE',
    'University of Sharjah': 'UAE',
    'Zayed University': 'UAE',
    'NYU Abu Dhabi': 'UAE',
    'Rochester Institute of Technology Dubai': 'UAE',
    'Heriot-Watt Dubai': 'UAE',
    
    # ═══════════════════════════════════════════════════════════
    # QATAR
    # ═══════════════════════════════════════════════════════════
    'QCRI': 'Qatar',
    'Qatar Computing Research Institute': 'Qatar',
    'Qatar University': 'Qatar',
    'Hamad Bin Khalifa University': 'Qatar',
    'HBKU': 'Qatar',
    'Carnegie Mellon Qatar': 'Qatar',
    'Georgetown Qatar': 'Qatar',
    'Texas A&M Qatar': 'Qatar',
    'Weill Cornell Qatar': 'Qatar',
    
    # ═══════════════════════════════════════════════════════════
    # TUNISIE
    # ═══════════════════════════════════════════════════════════
    'University of Tunis': 'Tunisia',
    'Tunis University': 'Tunisia',
    'ISAMM': 'Tunisia',
    'ENIT': 'Tunisia',
    'INSAT': 'Tunisia',
    'ESPRIT': 'Tunisia',
    'University of Sfax': 'Tunisia',
    'Sfax University': 'Tunisia',
    'University of Sousse': 'Tunisia',
    'Sousse University': 'Tunisia',
    'University of Monastir': 'Tunisia',
    'Carthage University': 'Tunisia',
    'Manouba University': 'Tunisia',
    'ISI': 'Tunisia',
    'ISSATSO': 'Tunisia',
    
    # ═══════════════════════════════════════════════════════════
    # MAROC
    # ═══════════════════════════════════════════════════════════
    'Mohammed V University': 'Morocco',
    'Mohamed V': 'Morocco',
    'Hassan II University': 'Morocco',
    'Cadi Ayyad University': 'Morocco',
    'Al Akhawayn University': 'Morocco',
    'Ibn Tofail University': 'Morocco',
    'Abdelmalek Essaadi University': 'Morocco',
    'Sidi Mohamed Ben Abdellah': 'Morocco',
    'ENSIAS': 'Morocco',
    'INPT': 'Morocco',
    
    # ═══════════════════════════════════════════════════════════
    # ALGÉRIE
    # ═══════════════════════════════════════════════════════════
    'University of Algiers': 'Algeria',
    'Algiers University': 'Algeria',
    'USTHB': 'Algeria',
    'Houari Boumediene': 'Algeria',
    'Constantine University': 'Algeria',
    'Oran University': 'Algeria',
    'Batna University': 'Algeria',
    'Tlemcen University': 'Algeria',
    
    # ═══════════════════════════════════════════════════════════
    # ÉGYPTE
    # ═══════════════════════════════════════════════════════════
    'Cairo University': 'Egypt',
    'Alexandria University': 'Egypt',
    'American University in Cairo': 'Egypt',
    'AUC': 'Egypt',
    'Ain Shams University': 'Egypt',
    'Helwan University': 'Egypt',
    'Mansoura University': 'Egypt',
    'Assiut University': 'Egypt',
    'Zagazig University': 'Egypt',
    'Suez Canal University': 'Egypt',
    'Benha University': 'Egypt',
    'Nile University': 'Egypt',
    
    # ═══════════════════════════════════════════════════════════
    # LIBAN
    # ═══════════════════════════════════════════════════════════
    'AUB': 'Lebanon',
    'American University of Beirut': 'Lebanon',
    'Lebanese American University': 'Lebanon',
    'LAU': 'Lebanon',
    'Lebanese University': 'Lebanon',
    'Université Saint-Joseph': 'Lebanon',
    'USJ': 'Lebanon',
    'Notre Dame University': 'Lebanon',
    'USEK': 'Lebanon',
    
    # ═══════════════════════════════════════════════════════════
    # JORDANIE
    # ═══════════════════════════════════════════════════════════
    'University of Jordan': 'Jordan',
    'Jordan University': 'Jordan',
    'Jordan University of Science and Technology': 'Jordan',
    'JUST': 'Jordan',
    'Yarmouk University': 'Jordan',
    'German-Jordanian University': 'Jordan',
    'Princess Sumaya University': 'Jordan',
    
    # ═══════════════════════════════════════════════════════════
    # PALESTINE
    # ═══════════════════════════════════════════════════════════
    'Birzeit University': 'Palestine',
    'An-Najah University': 'Palestine',
    'Najah University': 'Palestine',
    'Islamic University of Gaza': 'Palestine',
    'Al-Quds University': 'Palestine',
    'Bethlehem University': 'Palestine',
    
    # ═══════════════════════════════════════════════════════════
    # IRAQ
    # ═══════════════════════════════════════════════════════════
    'University of Baghdad': 'Iraq',
    'Baghdad University': 'Iraq',
    'Mustansiriya University': 'Iraq',
    'University of Basrah': 'Iraq',
    'University of Mosul': 'Iraq',
    'University of Technology Iraq': 'Iraq',
    
    # ═══════════════════════════════════════════════════════════
    # SYRIE
    # ═══════════════════════════════════════════════════════════
    'Damascus University': 'Syria',
    'University of Damascus': 'Syria',
    'Aleppo University': 'Syria',
    'University of Aleppo': 'Syria',
    'Tishreen University': 'Syria',
    
    # ═══════════════════════════════════════════════════════════
    # KOWEÏT
    # ═══════════════════════════════════════════════════════════
    'Kuwait University': 'Kuwait',
    'American University of Kuwait': 'Kuwait',
    
    # ═══════════════════════════════════════════════════════════
    # BAHREÏN
    # ═══════════════════════════════════════════════════════════
    'University of Bahrain': 'Bahrain',
    'Arabian Gulf University': 'Bahrain',
    
    # ═══════════════════════════════════════════════════════════
    # OMAN
    # ═══════════════════════════════════════════════════════════
    'Sultan Qaboos University': 'Oman',
    'SQU': 'Oman',
    
    # ═══════════════════════════════════════════════════════════
    # LIBYE
    # ═══════════════════════════════════════════════════════════
    'University of Tripoli': 'Libya',
    'Benghazi University': 'Libya',
    
    # ═══════════════════════════════════════════════════════════
    # SOUDAN
    # ═══════════════════════════════════════════════════════════
    'University of Khartoum': 'Sudan',
    'Khartoum University': 'Sudan',
    
    # ═══════════════════════════════════════════════════════════
    # YÉMEN
    # ═══════════════════════════════════════════════════════════
    'Sana\'a University': 'Yemen',
    'University of Sana\'a': 'Yemen',
    
    # ═══════════════════════════════════════════════════════════
    # INTERNATIONAL (top institutions NLP)
    # ═══════════════════════════════════════════════════════════
    'MIT': 'USA',
    'Stanford': 'USA',
    'Stanford University': 'USA',
    'Berkeley': 'USA',
    'UC Berkeley': 'USA',
    'CMU': 'USA',
    'Carnegie Mellon': 'USA',
    'Harvard': 'USA',
    'Princeton': 'USA',
    'Yale': 'USA',
    'Columbia': 'USA',
    'NYU': 'USA',
    'University of Washington': 'USA',
    'Google': 'USA',
    'Microsoft': 'USA',
    'Meta': 'USA',
    'Facebook': 'USA',
    
    'Cambridge': 'UK',
    'University of Cambridge': 'UK',
    'Oxford': 'UK',
    'University of Oxford': 'UK',
    'Imperial College': 'UK',
    'UCL': 'UK',
    'University College London': 'UK',
    'Edinburgh': 'UK',
    'DeepMind': 'UK',
    
    'ETH Zurich': 'Switzerland',
    'EPFL': 'Switzerland',
    
    'Sorbonne': 'France',
    'INRIA': 'France',
    
    'Max Planck': 'Germany',
    'TU Munich': 'Germany',
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ALGORITHME AMÉLIORÉ : CLASSIFICATION ARABE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def is_arabic_focused_v2(title, abstract, keywords):
    """
    Classification arabe VERSION 2.0 (plus permissive)
    
    Changements :
    1. Liste mots-clés ÉTENDUE (80+ termes)
    2. Contexte NLP OPTIONNEL (pas obligatoire)
    3. Seuil occurrences RÉDUIT (1+ au lieu de 3+)
    4. Rejection multilangue ASSOUPLIE
    
    Retourne : True si article focalisé monde arabe
    """
    
    text = f"{title} {abstract} {keywords}".lower()
    
    # ────────────────────────────────────────────────────────────
    # ÉTAPE 1 : Détection mots-clés arabes
    # ────────────────────────────────────────────────────────────
    
    matches = []
    for keyword in ARABIC_KEYWORDS:
        if keyword in text:
            matches.append(keyword)
    
    if not matches:
        return False
    
    # ────────────────────────────────────────────────────────────
    # ÉTAPE 2 : Scoring de pertinence
    # ────────────────────────────────────────────────────────────
    
    score = 0
    
    # Bonus mots-clés forts (spécifiques)
    strong_keywords = [
        'arabic nlp', 'arabic language', 'arabert', 'arabic text',
        'levantine', 'egyptian arabic', 'maghrebi', 'gulf arabic',
        'msa', 'modern standard arabic', 'arabic speech',
        'madar', 'camel', 'wanlp'
    ]
    
    for kw in strong_keywords:
        if kw in text:
            score += 2
    
    # Points pour occurrences génériques
    score += text.count('arabic') * 0.5
    score += text.count('arab') * 0.3
    
    # Bonus titre
    if any(kw in title.lower() for kw in ['arabic', 'arab', 'arabert']):
        score += 3
    
    # ────────────────────────────────────────────────────────────
    # ÉTAPE 3 : Pénalités (rejets)
    # ────────────────────────────────────────────────────────────
    
    # Pénalité mentions multilangues MASSIVES
    multilang_patterns = [
        r'100\+?\s+(languages|langs)',
        r'multilingual.*?(chinese|french|german|spanish).*?arabic',
        r'arabic.*?(chinese|french|german|spanish)',
    ]
    
    for pattern in multilang_patterns:
        if re.search(pattern, text):
            score -= 2
    
    # Pénalité mention passagère
    if text.count('arabic') == 1 and 'including arabic' in text:
        score -= 3
    
    # ────────────────────────────────────────────────────────────
    # ÉTAPE 4 : Décision finale
    # ────────────────────────────────────────────────────────────
    
    # Seuil : score >= 2 → arabe
    return score >= 2


def extract_countries_v2(authors, title, abstract):
    """
    Extraction pays VERSION 2.0 (100+ institutions)
    """
    
    countries = []
    text = f"{authors} {title} {abstract}"
    
    # Match institutions → pays
    for institution, country in INSTITUTION_COUNTRY_MAP.items():
        if institution.lower() in text.lower():
            if country not in countries:
                countries.append(country)
    
    # Détection patterns géographiques supplémentaires
    geo_patterns = {
        r'\btunis\b': 'Tunisia',
        r'\bcairo\b': 'Egypt',
        r'\briyadh\b': 'Saudi Arabia',
        r'\bdubai\b': 'UAE',
        r'\babu dhabi\b': 'UAE',
        r'\bdoha\b': 'Qatar',
        r'\bbeirut\b': 'Lebanon',
        r'\bamman\b': 'Jordan',
        r'\brabat\b': 'Morocco',
        r'\bcasablanca\b': 'Morocco',
        r'\balgiers\b': 'Algeria',
        r'\bbaghdad\b': 'Iraq',
        r'\bdamascus\b': 'Syria',
    }
    
    for pattern, country in geo_patterns.items():
        if re.search(pattern, text, re.IGNORECASE):
            if country not in countries:
                countries.append(country)
    
    return countries


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# RESTE DU CODE (inchangé)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

COUNTRY_REGION_MAP = {
    'Saudi Arabia': 'Gulf', 'UAE': 'Gulf', 'Qatar': 'Gulf',
    'Kuwait': 'Gulf', 'Bahrain': 'Gulf', 'Oman': 'Gulf',
    'Tunisia': 'Maghreb', 'Morocco': 'Maghreb', 'Algeria': 'Maghreb',
    'Libya': 'Maghreb', 'Mauritania': 'Maghreb',
    'Egypt': 'Mashreq', 'Sudan': 'Mashreq',
    'Lebanon': 'Levant', 'Syria': 'Levant', 'Jordan': 'Levant',
    'Palestine': 'Levant', 'Iraq': 'Levant',
    'Yemen': 'Mashreq',
    'USA': 'International', 'UK': 'International', 'France': 'International',
    'Germany': 'International', 'Switzerland': 'International',
}

TOPIC_KEYWORDS = {
    'Large Language Models': ['llm', 'gpt', 'bert', 'transformer', 'language model'],
    'Machine Translation': ['translation', 'nmt', 'neural translation'],
    'Sentiment Analysis': ['sentiment', 'opinion mining', 'emotion'],
    'Named Entity Recognition': ['ner', 'entity recognition'],
    'Speech Recognition': ['asr', 'speech recognition'],
    'Dialect Processing': ['dialect', 'dialectal'],
    'Educational Technology': ['e-learning', 'mooc'],
    'Question Answering': ['qa', 'question answering'],
    'Text Classification': ['text classification'],
    'Information Extraction': ['information extraction'],
}

def classify_topics(title, abstract, keywords):
    text = f"{title} {abstract} {keywords}".lower()
    detected = []
    for topic, kws in TOPIC_KEYWORDS.items():
        if any(kw in text for kw in kws):
            detected.append(topic)
    return detected

def determine_publication_type(source, venue):
    if source == 'arXiv':
        return 'Preprint'
    elif source == 'ACL':
        return 'Workshop' if 'workshop' in venue.lower() else 'Conference'
    elif source == 'Zenodo':
        return 'Repository'
    elif source == 'ERIC':
        return 'Report'
    else:
        return 'Conference'

def calculate_citation_velocity(citations, publication_year):
    if not publication_year or not citations:
        return 0.0
    current_year = datetime.now().year
    years_since = max(1, current_year - publication_year)
    return round(citations / years_since, 2)

def determine_academic_year(publication_date):
    if not publication_date:
        return None
    try:
        if isinstance(publication_date, str):
            date = datetime.strptime(publication_date[:10], '%Y-%m-%d')
        else:
            date = publication_date
        return date.year if date.month >= 9 else date.year - 1
    except:
        return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ENRICHISSEMENT PRINCIPAL (utilise nouvelles fonctions V2)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def enrich_all_articles():

    window_hours = int(os.getenv("PIPELINE_WINDOW_HOURS", 0))
    
    """Enrichit tous les articles (VERSION 2.0)"""
    
    db = Database()
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # Reset enrichissement pour tout recalculer
    cursor.execute('UPDATE articles SET enriched_at = NULL')
    conn.commit()
    
    where_extra = f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""
    cursor.execute(f'''
        SELECT id, title, authors, abstract, keywords, source, venue,
               publication_date, publication_year, citations_count
        FROM articles
        WHERE enriched_at IS NULL
        {where_extra}
    ''')
    
    articles = cursor.fetchall()
    
    logger.info(f"🔧 Enrichissement V2.0 de {len(articles)} articles...")
    logger.info("   → Détection arabe AMÉLIORÉE (80+ mots-clés)")
    logger.info("   → Institutions ÉTENDUES (100+ universités)")
    
    enriched = 0
    arabic_count = 0
    
    for article in tqdm(articles, desc="Enrichissement V2"):
        aid, title, authors, abstract, keywords, source, venue, pub_date, pub_year, citations = article
        
        try:
            # ✅ NOUVELLE VERSION
            is_arabic_focused = is_arabic_focused_v2(title or '', abstract or '', keywords or '')
            countries = extract_countries_v2(authors or '', title or '', abstract or '')
            
            if is_arabic_focused:
                arabic_count += 1
            
            region = COUNTRY_REGION_MAP.get(countries[0]) if countries else None
            topics = classify_topics(title or '', abstract or '', keywords or '')
            primary_topic = topics[0] if topics else None
            secondary_topics = topics[1:] if len(topics) > 1 else []
            pub_type = determine_publication_type(source, venue or '')
            citation_velocity = calculate_citation_velocity(citations, pub_year)
            academic_year = determine_academic_year(pub_date)
            
            cursor.execute('''
                UPDATE articles SET
                    is_arabic_focused = %s,
                    country_affiliations = %s,
                    region = %s,
                    primary_topic = %s,
                    secondary_topics = %s,
                    publication_type = %s,
                    citation_velocity = %s,
                    academic_year = %s,
                    enriched_at = %s
                WHERE id = %s
            ''', (
                is_arabic_focused, countries, region, primary_topic, secondary_topics,
                pub_type, citation_velocity, academic_year,
                datetime.now(), aid
            ))
            
            enriched += 1
            
            if enriched % 100 == 0:
                conn.commit()
                logger.info(f"   → {enriched} articles traités, {arabic_count} arabes détectés ({arabic_count/enriched*100:.1f}%)")
        
        except Exception as e:
            logger.error(f"Erreur article {aid}: {e}")
            continue
    
    conn.commit()
    conn.close()
    
    logger.info(f"\n✅ ENRICHISSEMENT TERMINÉ !")
    logger.info(f"   → {enriched} articles enrichis")
    logger.info(f"   → {arabic_count} articles arabes ({arabic_count/enriched*100:.1f}%)")
    logger.info(f"   → Taux attendu : 20-25% → {'✅ OK' if arabic_count/enriched >= 0.15 else '⚠️ Vérifier'}")

if __name__ == "__main__":
    enrich_all_articles()