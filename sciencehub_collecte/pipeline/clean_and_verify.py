"""
clean_and_verify.py — Nettoyage complet + vérification du corpus ScienceHub ALECSO
══════════════════════════════════════════════════════════════════════════════════════
Usage :
    python clean_and_verify.py            → nettoyage + rapport final
    python clean_and_verify.py --verify   → vérification seule (sans modifier la DB)
    python clean_and_verify.py --report   → génère rapport HTML de qualité
"""

import os
import re
import sys
import json
import logging
import argparse
from datetime import datetime
from collections import defaultdict
from database_postgresql import Database
from tqdm import tqdm

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s — %(levelname)s — %(message)s'
)
logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════
# SECTION 1 — FONCTIONS DE NETTOYAGE
# ══════════════════════════════════════════════════════════════════════

def strip_html(text: str) -> str:
    """Supprime balises HTML et décode entités"""
    if not text:
        return ''
    # Balises HTML
    text = re.sub(r'<[^>]+>', ' ', text)
    # Entités HTML courantes
    entities = {
        '&amp;': '&', '&lt;': '<', '&gt;': '>',
        '&quot;': '"', '&#x27;': "'", '&nbsp;': ' ',
        '&#39;': "'", '&apos;': "'", '&mdash;': '—',
        '&ndash;': '–', '&hellip;': '…', '&#x2019;': "'",
        '&#x201C;': '"', '&#x201D;': '"',
    }
    for entity, char in entities.items():
        text = text.replace(entity, char)
    # Caractères de contrôle
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # Espaces multiples
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def clean_title(title: str) -> str:
    """Nettoie un titre d'article"""
    if not title:
        return ''
    title = strip_html(title)
    # Supprimer suffixes parasites (volume, pages)
    title = re.sub(r'\s*[-–]\s*(Vol\.?\s*\d+|pp?\.\s*\d+).*$', '', title, flags=re.IGNORECASE)
    # Supprimer année entre parenthèses en fin de titre
    title = re.sub(r'\s*\(\d{4}\)\s*$', '', title)
    # Supprimer guillemets englobants
    title = re.sub(r'^["\'""](.+)["\'""]$', r'\1', title)
    # Normaliser les tirets
    title = re.sub(r'\s+[-–—]\s+', ' - ', title)
    return title.strip()


def clean_abstract(abstract: str) -> str:
    """Nettoie un abstract"""
    if not abstract:
        return ''
    abstract = strip_html(abstract)
    # Supprimer labels parasites en début
    abstract = re.sub(
        r'^(abstract|summary|background|introduction|overview)[:\.\s]+',
        '', abstract, flags=re.IGNORECASE
    )
    # Supprimer mentions de copyright
    abstract = re.sub(r'©\s*\d{4}[^\n]*', '', abstract)
    abstract = re.sub(r'All rights reserved\.?', '', abstract, flags=re.IGNORECASE)
    # Supprimer URLs parasites isolées
    abstract = re.sub(r'https?://\S+', '', abstract)
    # Normaliser espaces
    abstract = re.sub(r'\s+', ' ', abstract).strip()
    return abstract


def normalize_authors(authors: str, source: str) -> str:
    """
    Normalise les auteurs vers le format unifié : 'Prénom Nom | Prénom Nom'
    
    Formats d'entrée par source :
    - OpenAlex      : 'Prénom Nom | Prénom Nom'  (déjà bon)
    - arXiv         : 'Prénom Nom | Prénom Nom'  (déjà bon)
    - ACL           : 'Prénom Nom, Prénom Nom'   (séparateur virgule)
    - ERIC          : 'Nom, Prénom | Nom, Prénom' (inversé)
    - Zenodo        : 'Nom, Prénom | Prénom Nom'  (mixte)
    - SemanticScholar: 'Prénom Nom | Prénom Nom'  (déjà bon)
    """
    if not authors:
        return ''

    # Déterminer le séparateur
    if source == 'ACL' and '|' not in authors and ',' in authors:
        # ACL peut utiliser des virgules comme séparateur
        parts = [a.strip() for a in authors.split(',') if a.strip()]
    else:
        parts = [a.strip() for a in authors.split('|') if a.strip()]

    cleaned = []
    for author in parts:
        if not author or len(author) < 3:
            continue

        # Format "Nom, Prénom" → "Prénom Nom" (ERIC, Zenodo)
        if source in ('ERIC', 'Zenodo') and ',' in author:
            segments = author.split(',', 1)
            if len(segments) == 2:
                prenom = segments[1].strip()
                nom    = segments[0].strip()
                if prenom and nom:
                    author = f"{prenom} {nom}"

        # Supprimer caractères parasites (chiffres, crochets)
        author = re.sub(r'[\d\[\](){}*†‡§¶]', '', author).strip()
        # Supprimer affiliations entre parenthèses
        author = re.sub(r'\s*\([^)]*\)', '', author).strip()
        # Normaliser espaces internes
        author = re.sub(r'\s+', ' ', author).strip()

        if len(author) >= 3:
            cleaned.append(author)

    return ' | '.join(cleaned)


def normalize_date(date_val, source: str):
    """
    Normalise les dates au format YYYY-MM-DD.
    Retourne (date_str, year) ou (None, None) si impossible.
    """
    if not date_val:
        return None, None

    date_str = str(date_val).strip()

    # Format YYYY-MM-DD (idéal)
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        year = int(date_str[:4])
        if 2010 <= year <= 2026:    
            return date_str, year
        return None, None           

    # Format YYYY-MM
    m = re.match(r'^(\d{4})-(\d{2})$', date_str)
    if m:
        year = int(m.group(1))
        if 2010 <= year <= 2026:   
            return f"{year}-{m.group(2)}-01", year
        return None, None

    # Année seule (entier ou string)
    m = re.match(r'^(\d{4})$', date_str)
    if m:
        year = int(m.group(1))
        if 2010 <= year <= 2026:    # FIX
            return f"{year}-01-01", year
        return None, None

    # Format DD/MM/YYYY ou MM/DD/YYYY
    m = re.match(r'^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$', date_str)
    if m:
        year = int(m.group(3))
        if 2010 <= year <= 2026:    
            return f"{year}-01-01", year
        return None, None

    return None, None

def clean_keywords(keywords: str) -> str:
    """Normalise les mots-clés"""
    if not keywords:
        return ''
    keywords = strip_html(keywords)
    # Normaliser séparateurs
    keywords = re.sub(r'[;,]\s*', ' | ', keywords)
    # Supprimer doublons
    parts = [k.strip().lower() for k in keywords.split('|') if k.strip()]
    seen = set()
    unique = []
    for p in parts:
        if p not in seen and len(p) > 1:
            seen.add(p)
            unique.append(p)
    return ' | '.join(unique)


def normalize_title_for_dedup(title: str) -> str:
    """Normalise un titre pour la comparaison de doublons"""
    if not title:
        return ''
    t = title.lower()
    t = re.sub(r'[^\w\s]', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t


# ══════════════════════════════════════════════════════════════════════
# SECTION 2 — NETTOYAGE PRINCIPAL
# ══════════════════════════════════════════════════════════════════════

def run_cleaning(dry_run: bool = False) -> dict:
    """
    Nettoie tous les articles de la base.
    dry_run=True : analyse sans modifier la base (pour preview)
    """
    #window_hours déclaré APRÈS la docstring (était avant → syntax error)
    window_hours = int(os.getenv("PIPELINE_WINDOW_HOURS", 0))

    db   = Database()
    conn = db.get_connection()
    cur  = conn.cursor()

    cur.execute('''
        ALTER TABLE articles
        ADD COLUMN IF NOT EXISTS is_duplicate BOOLEAN DEFAULT FALSE;
    ''')
    conn.commit()

    where = f"WHERE collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""

    cur.execute(f'''
        SELECT id, title, abstract, authors, keywords,
               source, publication_date, publication_year
        FROM articles
        {where}
        ORDER BY
            CASE source
                WHEN 'ACL'   THEN 1
                WHEN 'arXiv' THEN 2
                WHEN 'OpenAlex' THEN 3
                WHEN 'SemanticScholar' THEN 4
                WHEN 'ERIC'  THEN 5
                WHEN 'Zenodo' THEN 6
                ELSE 7
            END,
            id
    ''')
    rows = cur.fetchall()
    logger.info(f"📥 {len(rows)} articles chargés")

    stats = defaultdict(int)
    seen_titles = {}   # normalized_title → (id, source)
    updates     = []

    for row in tqdm(rows, desc="Nettoyage"):
        (aid, title, abstract, authors, keywords,
         source, pub_date, pub_year) = row

        new_title    = clean_title(title)
        new_abstract = clean_abstract(abstract)
        new_authors  = normalize_authors(authors or '', source)
        new_keywords = clean_keywords(keywords or '')
        new_date, new_year = normalize_date(pub_date or pub_year, source)

        # Comptages
        if new_title    != (title    or ''): stats['titles_cleaned']    += 1
        if new_abstract != (abstract or ''): stats['abstracts_cleaned'] += 1
        if new_authors  != (authors  or ''): stats['authors_normalized'] += 1
        if new_year and new_year != pub_year: stats['dates_fixed']      += 1

        # Détection doublon inter-sources
        norm = normalize_title_for_dedup(new_title)
        is_dup = False
        if len(norm) >= 20:
            if norm in seen_titles:
                is_dup = True
                stats['duplicates_found'] += 1
                logger.debug(
                    f"DOUBLON : '{new_title[:60]}' "
                    f"[{source}] déjà vu dans [{seen_titles[norm][1]}]"
                )
            else:
                seen_titles[norm] = (aid, source)

        updates.append((
            new_title    or title,
            new_abstract or abstract,
            new_authors  or authors,
            new_keywords or keywords,
            new_date,
            is_dup,
            aid
        ))

    stats['total'] = len(rows)

    # Appliquer les modifications
    if not dry_run:
        logger.info("💾 Application des modifications en base...")
        batch_size = 500
        for i in range(0, len(updates), batch_size):
            batch = updates[i:i + batch_size]
            for u in batch:
                cur.execute('''
                    UPDATE articles SET
                        title            = %s,
                        abstract         = %s,
                        authors          = %s,
                        keywords         = %s,
                        publication_date = COALESCE(%s::date, publication_date),
                        is_duplicate     = %s
                    WHERE id = %s
                ''', u)
            conn.commit()
            logger.info(f"   Batch {i//batch_size + 1} appliqué ({min(i+batch_size, len(updates))}/{len(updates)})")

    conn.close()

    logger.info("\n✅ NETTOYAGE TERMINÉ")
    logger.info(f"   Total articles     : {stats['total']:,}")
    logger.info(f"   Titres nettoyés    : {stats['titles_cleaned']:,}")
    logger.info(f"   Abstracts nettoyés : {stats['abstracts_cleaned']:,}")
    logger.info(f"   Auteurs normalisés : {stats['authors_normalized']:,}")
    logger.info(f"   Dates corrigées    : {stats['dates_fixed']:,}")
    logger.info(f"   Doublons détectés  : {stats['duplicates_found']:,}")

    return dict(stats)


# ══════════════════════════════════════════════════════════════════════
# SECTION 3 — VÉRIFICATION QUALITÉ
# ══════════════════════════════════════════════════════════════════════

def run_verification() -> dict:
    """
    Analyse complète de la qualité du corpus.
    Retourne un dictionnaire de métriques.
    """
    db   = Database()
    conn = db.get_connection()
    cur  = conn.cursor()

    report = {}

    # ── 1. Volume global ──────────────────────────────────────────────
    cur.execute("SELECT COUNT(*) FROM articles")
    report['total'] = cur.fetchone()[0]

    # ── 2. Complétude par champ ───────────────────────────────────────
    fields = {
        'title':            "title IS NOT NULL AND LENGTH(title) > 3",
        'abstract':         "abstract IS NOT NULL AND LENGTH(abstract) > 50",
        'authors':          "authors IS NOT NULL AND LENGTH(authors) > 2",
        'keywords':         "keywords IS NOT NULL AND LENGTH(keywords) > 2",
        'publication_year': "publication_year BETWEEN 2010 AND 2026",
        'doi':              "doi IS NOT NULL AND doi != ''",
        'pdf_downloaded':   "pdf_downloaded = TRUE",
        'is_arabic_focused':"is_arabic_focused IS NOT NULL",
        'primary_topic':    "primary_topic IS NOT NULL",
        'country_affiliations': "country_affiliations IS NOT NULL AND array_length(country_affiliations,1) > 0",
        'region':           "region IS NOT NULL",
    }

    report['completeness'] = {}
    for field, condition in fields.items():
        cur.execute(f"SELECT COUNT(*) FROM articles WHERE {condition}")
        count = cur.fetchone()[0]
        report['completeness'][field] = {
            'count': count,
            'pct':   round(100.0 * count / report['total'], 1)
        }

    # ── 3. Doublons ───────────────────────────────────────────────────
    cur.execute("SELECT COUNT(*) FROM articles WHERE is_duplicate = TRUE")
    report['duplicates'] = cur.fetchone()[0]

    cur.execute('''
        SELECT COUNT(*) FROM (
            SELECT LOWER(TRIM(title))
            FROM articles
            WHERE LENGTH(title) > 20
            GROUP BY LOWER(TRIM(title))
            HAVING COUNT(*) > 1
        ) t
    ''')
    report['duplicate_title_groups'] = cur.fetchone()[0]

    # ── 4. Répartition par source ─────────────────────────────────────
    cur.execute('''
        SELECT source, COUNT(*) as n,
               COUNT(*) FILTER (WHERE LENGTH(abstract) > 50) as with_abstract,
               COUNT(*) FILTER (WHERE publication_year BETWEEN 2016 AND 2026) as valid_year,
               COUNT(*) FILTER (WHERE is_duplicate = TRUE) as duplicates
        FROM articles
        GROUP BY source
        ORDER BY n DESC
    ''')
    report['by_source'] = [
        {'source': r[0], 'total': r[1], 'with_abstract': r[2],
         'valid_year': r[3], 'duplicates': r[4]}
        for r in cur.fetchall()
    ]

    # ── 5. Années invalides ───────────────────────────────────────────
    cur.execute('''
        SELECT COUNT(*) FROM articles
        WHERE publication_year IS NULL
           OR publication_year < 2010
           OR publication_year > 2026
    ''')
    report['invalid_years'] = cur.fetchone()[0]

    # ── 6. Abstracts courts (<50 chars) ──────────────────────────────
    cur.execute('''
        SELECT source, COUNT(*) as n
        FROM articles
        WHERE abstract IS NULL OR LENGTH(abstract) < 50
        GROUP BY source
        ORDER BY n DESC
    ''')
    report['short_abstracts_by_source'] = [
        {'source': r[0], 'count': r[1]} for r in cur.fetchall()
    ]

    # ── 7. Focus arabe ────────────────────────────────────────────────
    cur.execute('''
        SELECT
            COUNT(*) FILTER (WHERE is_arabic_focused = TRUE)  as arabic,
            COUNT(*) FILTER (WHERE is_arabic_focused = FALSE) as other,
            COUNT(*) FILTER (WHERE is_arabic_focused IS NULL) as unknown
        FROM articles
    ''')
    r = cur.fetchone()
    report['arabic_focus'] = {'arabic': r[0], 'other': r[1], 'unknown': r[2]}

    # ── 8. Distribution régions ───────────────────────────────────────
    cur.execute('''
        SELECT region, COUNT(*) as n
        FROM articles
        WHERE region IS NOT NULL
        GROUP BY region
        ORDER BY n DESC
    ''')
    report['regions'] = [{'region': r[0], 'count': r[1]} for r in cur.fetchall()]

    # ── 9. Top topics ─────────────────────────────────────────────────
    cur.execute('''
        SELECT primary_topic, COUNT(*) as n
        FROM articles
        WHERE primary_topic IS NOT NULL
        GROUP BY primary_topic
        ORDER BY n DESC
        LIMIT 10
    ''')
    report['top_topics'] = [{'topic': r[0], 'count': r[1]} for r in cur.fetchall()]

    # ── 10. Distribution annuelle ─────────────────────────────────────
    cur.execute('''
        SELECT publication_year, COUNT(*) as n
        FROM articles
        WHERE publication_year BETWEEN 2016 AND 2026
        GROUP BY publication_year
        ORDER BY publication_year
    ''')
    report['yearly'] = [{'year': r[0], 'count': r[1]} for r in cur.fetchall()]

    # ── 11. Score global de qualité ───────────────────────────────────
    scores = []
    for field, data in report['completeness'].items():
        weight = 2 if field in ('title', 'abstract', 'publication_year') else 1
        scores.append(data['pct'] * weight)

    dup_penalty = min(20, 100.0 * report['duplicates'] / report['total'])
    report['quality_score'] = round(
        (sum(scores) / (len(scores) * 2)) - dup_penalty / 10, 1
    )

    conn.close()
    return report


def print_verification_report(r: dict):
    """Affiche le rapport de vérification dans la console"""
    sep = "═" * 80

    print(f"\n{sep}")
    print(f"{'RAPPORT DE QUALITÉ — SCIENCEHUB ALECSO':^80}")
    print(sep)

    print(f"\n📊 VOLUME TOTAL : {r['total']:,} articles")
    print(f"   Score de qualité global : {r['quality_score']}/100")

    print(f"\n{'─'*80}")
    print("COMPLÉTUDE DES CHAMPS :")
    print(f"{'─'*80}")
    for field, data in r['completeness'].items():
        bar  = '█' * int(data['pct'] / 5)
        flag = '✅' if data['pct'] >= 80 else ('⚠️ ' if data['pct'] >= 50 else '❌')
        print(f"  {flag} {field:<28}: {data['count']:>7,} ({data['pct']:5.1f}%) {bar}")

    print(f"\n{'─'*80}")
    print("DOUBLONS :")
    print(f"{'─'*80}")
    dup_pct = round(100.0 * r['duplicates'] / r['total'], 2)
    print(f"  Doublons flaggés       : {r['duplicates']:>7,} ({dup_pct}%)")
    print(f"  Groupes titres dupliqués: {r['duplicate_title_groups']:>7,}")

    print(f"\n{'─'*80}")
    print("QUALITÉ PAR SOURCE :")
    print(f"{'─'*80}")
    print(f"  {'Source':<18} {'Total':>7} {'Avec abstract':>14} {'Année valide':>13} {'Doublons':>9}")
    print(f"  {'─'*18} {'─'*7} {'─'*14} {'─'*13} {'─'*9}")
    for s in r['by_source']:
        ab_pct  = round(100.0 * s['with_abstract'] / s['total'], 1) if s['total'] else 0
        yr_pct  = round(100.0 * s['valid_year']    / s['total'], 1) if s['total'] else 0
        dup_pct = round(100.0 * s['duplicates']    / s['total'], 1) if s['total'] else 0
        print(
            f"  {s['source']:<18} {s['total']:>7,} "
            f"{s['with_abstract']:>7,} ({ab_pct:4.0f}%) "
            f"{s['valid_year']:>6,} ({yr_pct:4.0f}%) "
            f"{s['duplicates']:>5,} ({dup_pct:3.0f}%)"
        )

    print(f"\n{'─'*80}")
    print("FOCUS ARABE :")
    print(f"{'─'*80}")
    af = r['arabic_focus']
    tot = af['arabic'] + af['other'] + af['unknown']
    print(f"  Arabe   : {af['arabic']:>7,} ({af['arabic']/tot*100:.1f}%)")
    print(f"  Autre   : {af['other']:>7,} ({af['other']/tot*100:.1f}%)")
    print(f"  Inconnu : {af['unknown']:>7,} ({af['unknown']/tot*100:.1f}%)")

    print(f"\n{'─'*80}")
    print("DISTRIBUTION ANNUELLE (2016–2026) :")
    print(f"{'─'*80}")
    max_n = max((y['count'] for y in r['yearly']), default=1)
    for y in r['yearly']:
        bar = '█' * int(40 * y['count'] / max_n)
        print(f"  {y['year']} : {y['count']:>5,}  {bar}")

    print(f"\n{'─'*80}")
    print("TOP TOPICS :")
    print(f"{'─'*80}")
    for t in r['top_topics']:
        bar = '█' * int(t['count'] / 30)
        print(f"  {t['topic']:<35}: {t['count']:>5,}  {bar}")

    print(f"\n{'─'*80}")
    print("ANOMALIES DÉTECTÉES :")
    print(f"{'─'*80}")
    if r['invalid_years'] > 0:
        print(f"  ⚠️  Années invalides (<2010 ou >2026) : {r['invalid_years']:,}")
    else:
        print("  ✅  Toutes les années sont dans la plage 2016–2026")
    for s in r['short_abstracts_by_source']:
        pct = 0
        for src in r['by_source']:
            if src['source'] == s['source']:
                pct = round(100.0 * s['count'] / src['total'], 1)
        flag = '⚠️ ' if pct > 30 else '✅'
        print(f"  {flag} Abstracts courts — {s['source']:<18}: {s['count']:>6,} ({pct}%)")

    print(f"\n{sep}")

    # Verdict final
    if r['quality_score'] >= 75:
        print("🎉 CORPUS PRÊT POUR LES AGENTS (score ≥ 75)")
    elif r['quality_score'] >= 55:
        print("⚠️  CORPUS ACCEPTABLE — quelques améliorations recommandées")
    else:
        print("❌ CORPUS À AMÉLIORER AVANT UTILISATION (score < 55)")
    print(sep + "\n")


def save_report_json(r: dict, path: str = "quality_report.json"):
    """Sauvegarde le rapport au format JSON"""
    r['generated_at'] = datetime.now().isoformat()
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    logger.info(f"📄 Rapport JSON sauvegardé : {path}")


# ══════════════════════════════════════════════════════════════════════
# SECTION 4 — MAIN
# ══════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Nettoyage et vérification du corpus ScienceHub ALECSO"
    )
    parser.add_argument(
        '--verify', action='store_true',
        help="Vérification seule, sans modifier la base"
    )
    parser.add_argument(
        '--dry-run', action='store_true',
        help="Analyse le nettoyage sans appliquer les changements"
    )
    parser.add_argument(
        '--report', action='store_true',
        help="Génère quality_report.json après vérification (désormais automatique)"
    )
    args = parser.parse_args()

    if not args.verify:
        print("\n" + "═"*80)
        print("ÉTAPE 1 — NETTOYAGE DU CORPUS")
        print("═"*80)
        cleaning_stats = run_cleaning(dry_run=args.dry_run)

    print("\n" + "═"*80)
    print("ÉTAPE 2 — VÉRIFICATION DE LA QUALITÉ")
    print("═"*80)
    verification = run_verification()
    print_verification_report(verification)

    # Sauvegarde systématique du rapport JSON pour recalculate_score.py
    report_path = "quality_report.json"
    save_report_json(verification, report_path)
    logger.info(f"✅ Rapport qualité disponible pour l'étape suivante : {report_path}")
