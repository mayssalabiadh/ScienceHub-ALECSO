import pandas as pd
from sqlalchemy import create_engine
import os
import random

# =========================
# CONFIGURATION DATABASE
# =========================
DB_USER = "postgres"
DB_PASSWORD = "postgres"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "sciencehub_alecso"

engine = create_engine(
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# =========================
# REPRODUCTIBILITÉ
# =========================
SEED = 42
random.seed(SEED)

# =========================
# 1. EXTRACTION NER (100 articles)
# =========================
query_ner = """
SELECT *
FROM articles
ORDER BY RANDOM()
LIMIT 100;
"""

ner_df = pd.read_sql(query_ner, engine)

# sauvegarde NER
ner_output_path = "ner_dataset_100.csv"
ner_df.to_csv(ner_output_path, index=False, encoding="utf-8")

print(f"[OK] NER dataset saved → {ner_output_path}")
print(f"[INFO] NER size: {len(ner_df)}")

# =========================
# 2. EXTRACTION CLASSIFICATION ARABE (500 articles)
# =========================

# OPTION PROPRE : équilibrage arabe / non-arabe
query_arab_balanced = """
(
    SELECT *
    FROM articles
    WHERE is_arabic_focused = true
    ORDER BY RANDOM()
    LIMIT 250
)
UNION ALL
(
    SELECT *
    FROM articles
    WHERE is_arabic_focused = false
    ORDER BY RANDOM()
    LIMIT 250
);
"""

arab_df = pd.read_sql(query_arab_balanced, engine)

# si dataset insuffisant → fallback automatique
if len(arab_df) < 500:
    print("[WARN] Balanced sampling incomplete, falling back to simple sampling")

    query_arab_fallback = """
    SELECT *
    FROM articles
    ORDER BY RANDOM()
    LIMIT 500;
    """

    arab_df = pd.read_sql(query_arab_fallback, engine)

# sauvegarde Arabic classification
arab_output_path = "arabic_classification_500.csv"
arab_df.to_csv(arab_output_path, index=False, encoding="utf-8")

print(f"[OK] Arabic dataset saved → {arab_output_path}")
print(f"[INFO] Arabic classification size: {len(arab_df)}")

# =========================
# 3. VALIDATION RAPIDE DATASETS
# =========================

print("\n===== DATASET SUMMARY =====")
print(f"NER articles: {len(ner_df)}")
print(f"Arabic classification articles: {len(arab_df)}")

print("\nColumns available:")
print(ner_df.columns.tolist())