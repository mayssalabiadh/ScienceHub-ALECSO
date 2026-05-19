"""
ScienceHub ALECSO — Extraction exemples de bruit corpus (Chapitre 3)
====================================================================

Génère automatiquement :
  1. Exemples HTML bruit
  2. Exemples incohérences auteurs
  3. Détection doublons arXiv
  4. Cas multilingues

Sortie :
    ./images/quality_examples.txt
"""

import re
import pandas as pd
from pathlib import Path
from collections import defaultdict

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
OUTPUT_DIR = Path("images")
OUTPUT_FILE = OUTPUT_DIR / "quality_examples.txt"


# ─────────────────────────────────────────────
# DB ACCESS (SAFE PARAMETRIZED VERSION)
# ─────────────────────────────────────────────
def run_query(sql: str, params=None):
    from database.db import get_cursor
    with get_cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
    return pd.DataFrame(rows, columns=cols)


# ─────────────────────────────────────────────
# 1. HTML NOISE
# ─────────────────────────────────────────────
def extract_html_noise(limit=10):
    sql = """
        SELECT id, abstract
        FROM articles
        WHERE abstract IS NOT NULL
        AND (
            abstract LIKE %s OR
            abstract LIKE %s OR
            abstract LIKE %s
        )
        LIMIT %s;
    """

    df = run_query(sql, (
        "%<%",
        "%&%",
        "%&#%",
        limit
    ))

    examples = []
    for _, row in df.iterrows():
        raw = str(row["abstract"])

        clean = re.sub(r"<[^>]+>", "", raw)
        clean = re.sub(r"&[a-zA-Z#0-9]+;", " ", clean)

        examples.append((raw[:300], clean[:300]))

    return examples


# ─────────────────────────────────────────────
# 2. AUTEURS HÉTÉROGÈNES
# ─────────────────────────────────────────────
def extract_authors_noise(limit=10):
    sql = """
        SELECT source, authors
        FROM articles
        WHERE authors IS NOT NULL
        LIMIT %s;
    """

    df = run_query(sql, (limit,))

    examples = []
    for _, row in df.iterrows():
        a = str(row["authors"])

        # bruit détecté
        if re.search(r"\d|\||¹|;|&", a):
            examples.append((row["source"], a))

    return examples


# ─────────────────────────────────────────────
# 3. DOUBLONS ARXIV
# ─────────────────────────────────────────────
def extract_arxiv_duplicates(limit=10):
    sql = """
        SELECT title, external_id
        FROM articles
        WHERE source = 'arXiv'
    """

    df = run_query(sql)

    groups = defaultdict(list)

    for _, row in df.iterrows():
        base_id = re.sub(r"v\d+$", "", str(row["external_id"]))
        groups[base_id].append(row["title"])

    duplicates = []
    for k, titles in groups.items():
        if len(titles) > 1:
            duplicates.append((k, titles[:3]))

    return duplicates[:limit]


# ─────────────────────────────────────────────
# 4. MULTILINGUE (mix scripts)
# ─────────────────────────────────────────────
def extract_multilingual(limit=10):
    sql = """
        SELECT title, abstract
        FROM articles
        WHERE title ~ '[\u0600-\u06FF]'
          AND title ~ '[A-Za-z]'
        LIMIT %s;
    """

    df = run_query(sql, (limit,))

    return list(df.itertuples(index=False, name=None))


# ─────────────────────────────────────────────
# EXPORT TEXTE
# ─────────────────────────────────────────────
def export_report():
    OUTPUT_DIR.mkdir(exist_ok=True)

    html = extract_html_noise()
    authors = extract_authors_noise()
    dup = extract_arxiv_duplicates()
    multi = extract_multilingual()

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:

        f.write("=== BRUIT HTML ===\n\n")
        for r, c in html:
            f.write(f"BRUT: {r}\nPROPRE: {c}\n\n")

        f.write("\n=== AUTEURS HETEROGENES ===\n\n")
        for s, a in authors:
            f.write(f"{s} : {a}\n")

        f.write("\n=== DOUBLONS ARXIV ===\n\n")
        for k, titles in dup:
            f.write(f"{k}\n")
            for t in titles:
                f.write(f" - {t}\n")
            f.write("\n")

        f.write("\n=== MULTILINGUE ===\n\n")
        for t, a in multi:
            f.write(f"TITRE: {t}\nABSTRACT: {str(a)[:200]}\n\n")

    print(f"✔ Export terminé : {OUTPUT_FILE}")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    export_report()