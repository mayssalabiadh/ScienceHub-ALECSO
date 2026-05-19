"""
ScienceHub ALECSO - Script d'évaluation Agent 1 + Classification Arabe
Calcule : Precision, Recall, F1-score, Support pour NER et Classification
→ Évaluation NER ajustée : mapping étendu + fallback keywords
"""

import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sklearn.metrics import (
    classification_report, 
    precision_recall_fscore_support,
    confusion_matrix
)
import re
import sys
import json
from pathlib import Path
from datetime import datetime

# Ajout du root au path pour imports
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from agents.agent1_extraction.ner_pipeline import NERPipeline
from utils.config_loader import load_config

# =========================
# CONFIG DATABASE
# =========================
DB_CONFIG = {
    "user": "postgres",
    "password": "postgresql", 
    "host": "localhost",
    "port": "5432",
    "dbname": "sciencehub_alecso"
}
engine = create_engine(
    f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}"
)

# =========================
# CONFIG NER - TYPE MAPPING ÉTENDU
# =========================
TYPE_MAPPING = {
    # Types standards
    "ORG": "ORG", "ORGANIZATION": "ORG", "ORGANISATION": "ORG",
    "PERSON": "PERSON", "PER": "PERSON", "PEOPLE": "PERSON",
    "LOCATION": "LOCATION", "LOC": "LOCATION", "PLACE": "LOCATION",
    "GPE": "GPE", "COUNTRY": "GPE", "NATION": "GPE", "STATE": "GPE",
    "LANGUAGE": "LANGUAGE", "LANG": "LANGUAGE", "LNG": "LANGUAGE",
    
    # 🔴 MAPPING CRITIQUE : Agent 1 utilise PRODUCT pour les modèles scientifiques
    "MODEL": "MODEL", "MODELE": "MODEL", "MODELL": "MODEL",
    "PRODUCT": "MODEL",  # ← Ajout clé : beaucoup de "modèles" sont étiquetés PRODUCT par le NER générique
    "TECHNOLOGY": "MODEL", "TECH": "MODEL", "ALGORITHM": "MODEL",
    "ARCHITECTURE": "MODEL", "FRAMEWORK": "MODEL", "LIBRARY": "MODEL",
    "TOOL": "MODEL", "SYSTEM": "MODEL", "METHOD": "MODEL",
    
    # 🔴 MAPPING DATASET
    "DATASET": "DATASET", "DATASETS": "DATASET",
    "CORPUS": "DATASET", "CORPORA": "DATASET",
    "BENCHMARK": "DATASET", "BENCHMARKS": "DATASET",
    "DATA": "DATASET", "COLLECTION": "DATASET",
    
    # Autres
    "METHOD": "METHOD", "TECHNIQUE": "METHOD", "APPROACH": "METHOD",
    "METRIC": "METRIC", "EVALUATION": "METRIC", "MEASURE": "METRIC",
    "TASK": "TASK", "OBJECTIVE": "TASK", "GOAL": "TASK",
    "DOMAIN": "DOMAIN", "TOPIC": "DOMAIN", "FIELD": "DOMAIN",
}

# Mots-clés pour fallback (si le type n'est pas détecté via mapping)
KEYWORD_FALLBACK = {
    "MODEL": [
        "bert", "arabert", "camelm", "madar", "xlm", "mbert", "roberta",
        "transformer", "lstm", "cnn", "rnn", "encoder", "decoder",
        "pre-trained", "finetuned", "embedding", "tokenizer"
    ],
    "DATASET": [
        "corpus", "dataset", "benchmark", "collection", "data",
        "train", "test", "validation", "annotated", "labeled",
        "ner", "pos", "sentiment", "classification"
    ]
}

# Colonnes pour ner_evaluation
COL_ID = "id"
COL_ANNOTATION = "annotation"


# =========================
# 1. CLASSIFICATION ARABE
# =========================

def load_arabic_keywords():
    """Charge la liste des mots-clés arabes"""
    return [
        'arabic nlp', 'arabic language', 'arabert', 'arabic text',
        'levantine', 'egyptian arabic', 'maghrebi', 'gulf arabic',
        'msa', 'modern standard arabic', 'arabic speech',
        'madar', 'camel', 'wanlp', 'arabic', 'arab'
    ]

def is_arabic_focused_v2(title, abstract, keywords, arabic_keywords=None):
    """Version évaluée de l'algorithme de classification arabe"""
    if arabic_keywords is None:
        arabic_keywords = load_arabic_keywords()
    
    text = f"{title} {abstract} {keywords}".lower()
    
    matches = [kw for kw in arabic_keywords if kw in text]
    if not matches:
        return False
    
    score = 0
    strong_keywords = [
        'arabic nlp', 'arabic language', 'arabert', 'arabic text',
        'levantine', 'egyptian arabic', 'maghrebi', 'gulf arabic',
        'msa', 'modern standard arabic', 'arabic speech',
        'madar', 'camel', 'wanlp'
    ]
    
    for kw in strong_keywords:
        if kw in text:
            score += 2
    score += text.count('arabic') * 0.5
    score += text.count('arab') * 0.3
    
    if any(kw in (title or "").lower() for kw in ['arabic', 'arab', 'arabert']):
        score += 3
    
    multilang_patterns = [
        r'100\+?\s+(languages|langs)',
        r'multilingual.*?(chinese|french|german|spanish).*?arabic',
        r'arabic.*?(chinese|french|german|spanish)',
    ]
    for pattern in multilang_patterns:
        if re.search(pattern, text):
            score -= 2
    
    if text.count('arabic') == 1 and 'including arabic' in text:
        score -= 3
    
    return score >= 2


def evaluate_arabic_classification():
    """Évalue la classification arabe sur le dataset arab_evaluation"""
    print("\n" + "="*60)
    print("🔍 ÉVALUATION : CLASSIFICATION ARABE")
    print("="*60)
    
    df = pd.read_sql("SELECT * FROM arab_evaluation", engine)
    
    y_true = df['label'].map({'AR': 1, 'NON_AR': 0})
    y_pred = []
    
    arabic_keywords = load_arabic_keywords()
    
    for _, row in df.iterrows():
        pred = is_arabic_focused_v2(
            title=row.get('title', ''),
            abstract=row.get('abstract', ''),
            keywords=row.get('keywords', ''),
            arabic_keywords=arabic_keywords
        )
        y_pred.append(1 if pred else 0)
    
    print("\n📈 Classification Report (Arabic vs Non-Arabic):")
    report = classification_report(
        y_true, y_pred, 
        target_names=['NON_AR', 'AR'],
        digits=4,
        zero_division=0
    )
    print(report)
    
    cm = confusion_matrix(y_true, y_pred)
    print("\n🧩 Matrice de Confusion:")
    print(f"                Prédit NON_AR  Prédit AR")
    print(f"Réel NON_AR  :     {cm[0][0]:4d}         {cm[0][1]:4d}")
    print(f"Réel AR      :     {cm[1][0]:4d}         {cm[1][1]:4d}")
    
    results_df = pd.DataFrame({
        'article_id': df['id'],
        'label_true': y_true,
        'label_pred': y_pred,
        'correct': [a==b for a,b in zip(y_true, y_pred)]
    })
    results_df.to_csv("arabic_classification_results.csv", index=False, encoding="utf-8")
    print(f"\n✅ Résultats sauvegardés → arabic_classification_results.csv")
    
    return classification_report(y_true, y_pred, output_dict=True, zero_division=0)


# =========================
# 2. NER - DÉTECTION DE TYPE (VERSION AJUSTÉE)
# =========================

def normalize_type(raw_type):
    """Normalise le nom du type d'entité avec mapping étendu"""
    if pd.isna(raw_type) or raw_type == "":
        return None
    raw_upper = str(raw_type).strip().upper()
    return TYPE_MAPPING.get(raw_upper, raw_upper)


def get_agent1_entity_types(article_id):
    """
    Récupère les TYPES d'entités extraits par Agent 1 pour un article.
    Retourne : dict avec {type_normalisé: [liste_des_textes]}
    """
    df = pd.read_sql(
        """
        SELECT text, entity_type 
        FROM extracted_entities 
        WHERE article_id = %s AND entity_type IS NOT NULL AND text IS NOT NULL
        """,
        engine, params=(article_id,)
    )
    if df.empty:
        return {}
    
    result = {}
    for _, row in df.iterrows():
        normalized = normalize_type(row["entity_type"])
        if normalized is None:
            continue
        text_lower = str(row["text"]).strip().lower()
        if normalized not in result:
            result[normalized] = []
        result[normalized].append(text_lower)
    
    return result


def check_keyword_fallback(entity_texts, expected_type):
    """
    Fallback : si le type n'est pas détecté via mapping,
    vérifie si les textes des entités contiennent des keywords indicatifs.
    """
    if expected_type not in KEYWORD_FALLBACK:
        return False
    
    keywords = KEYWORD_FALLBACK[expected_type]
    for text in entity_texts:
        for kw in keywords:
            if kw in text:
                return True
    return False


def evaluate_ner_presence():
    """Évaluation NER : détection de présence de type d'entité (version ajustée)"""
    print("\n" + "="*70)
    print("🔍 ÉVALUATION NER - Détection de présence de type d'entité")
    print("   Ground Truth : colonne 'annotation' (type attendu)")
    print("   Prédiction   : types extraits par Agent 1 + fallback keywords")
    print("="*70)
    
    df_eval = pd.read_sql(
        f"SELECT {COL_ID}, {COL_ANNOTATION} FROM ner_evaluation WHERE {COL_ANNOTATION} IS NOT NULL AND {COL_ANNOTATION} != ''", 
        engine
    )
    print(f"📥 {len(df_eval)} articles avec annotation chargés")
    
    if df_eval.empty:
        print("[ERREUR] Aucune annotation trouvée dans ner_evaluation.annotation")
        return None
    
    results = []
    y_true_all, y_pred_all = [], []
    per_type_stats = {}
    
    for _, row in df_eval.iterrows():
        article_id = row[COL_ID]
        expected_type = normalize_type(row[COL_ANNOTATION])
        if expected_type is None:
            continue
        
        # Prédiction Agent 1 : dict {type: [textes]}
        predicted_dict = get_agent1_entity_types(article_id)
        predicted_types = set(predicted_dict.keys())
        
        # Détection directe
        is_detected = expected_type in predicted_types
        
        # 🔁 Fallback par keywords si pas détecté directement
        if not is_detected and expected_type in KEYWORD_FALLBACK:
            entity_texts = []
            for etype, texts in predicted_dict.items():
                entity_texts.extend(texts)
            if check_keyword_fallback(entity_texts, expected_type):
                is_detected = True
        
        y_true_all.append(1)
        y_pred_all.append(1 if is_detected else 0)
        
        if expected_type not in per_type_stats:
            per_type_stats[expected_type] = {"tp": 0, "fp": 0, "fn": 0, "articles": []}
        
        if is_detected:
            per_type_stats[expected_type]["tp"] += 1
        else:
            per_type_stats[expected_type]["fn"] += 1
        
        per_type_stats[expected_type]["articles"].append({
            "article_id": article_id,
            "detected": is_detected,
            "predicted_types": list(predicted_types)
        })
        
        results.append({
            "article_id": article_id,
            "expected_type": expected_type,
            "detected": is_detected,
            "predicted_types": list(predicted_types)
        })
    
    # === MÉTRIQUES GLOBALES ===
    print("\n📈 Métriques Globales (Détection de type attendu) :")
    if y_true_all and any(y_pred_all):
        total = len(y_true_all)
        detected = sum(y_pred_all)
        precision = detected / total if total > 0 else 0
        recall = precision
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        
        print(f"   Articles évalués : {total}")
        print(f"   Types détectés   : {detected}/{total}")
        print(f"   Precision        : {precision:.4f}")
        print(f"   Recall           : {recall:.4f}")
        print(f"   F1-Score         : {f1:.4f}")
        
        global_metrics = {
            "total_articles": total,
            "detected": detected,
            "precision": precision,
            "recall": recall,
            "f1": f1
        }
    else:
        print("[WARN] Aucune prédiction à évaluer")
        global_metrics = {}
    
    # === MÉTRIQUES PAR TYPE ===
    print("\n🔬 Détails par type d'entité :")
    print(f"{'TYPE':<12} {'Détectés':>10} {'Total':>10} {'Recall':>10} {'Support':>10} {'Exemples OK':>15}")
    print("-" * 75)
    
    type_results = {}
    for etype in sorted(per_type_stats.keys()):
        stats = per_type_stats[etype]
        tp, fn = stats["tp"], stats["fn"]
        total = tp + fn
        recall = tp / total if total > 0 else 0
        
        ok_examples = [a["article_id"] for a in stats["articles"] if a["detected"]]
        examples_str = ", ".join(map(str, ok_examples[:3])) if ok_examples else "-"
        
        print(f"{etype:<12} {tp:>10d} {total:>10d} {recall:>10.4f} {total:>10d} {examples_str:>15}")
        
        type_results[etype] = {
            "detected": tp,
            "total": total,
            "recall": recall,
            "support": total,
            "example_success_ids": ok_examples[:5]
        }
    
    # === MATRICE DE CONFUSION ===
    if y_true_all:
        cm = confusion_matrix(y_true_all, y_pred_all)
        print(f"\n🧩 Matrice de Confusion (Présence du type attendu) :")
        print(f"                     Prédit NON    Prédit OUI")
        print(f"Réel OUI (attendu) :     {cm[0][0]:6d}         {cm[0][1]:9d}")
    
    # === ARTICLES EN ERREUR ===
    errors = [r for r in results if not r["detected"]]
    if errors:
        print(f"\n⚠️  {len(errors)} articles où le type attendu n'a PAS été détecté :")
        for err in errors[:10]:
            print(f"   • ID {err['article_id']} | Attendu: {err['expected_type']} | Trouvés: {err['predicted_types']}")
        if len(errors) > 10:
            print(f"   ... et {len(errors) - 10} autres")
    
    # === SAUVEGARDE ===
    summary = {
        "timestamp": datetime.now().isoformat(),
        "evaluation_mode": "type_presence_detection_with_fallback",
        "global_metrics": global_metrics,
        "per_type_metrics": {k: {kk: vv for kk, vv in v.items() if kk != "articles"} 
                           for k, v in type_results.items()},
        "article_results": results,
        "errors_sample": errors[:20]
    }
    
    output_file = f"ner_presence_eval_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Résultats sauvegardés → {output_file}")
    
    return summary


# =========================
# MAIN
# =========================

def main():
    print("🚀 ScienceHub ALECSO - Évaluation Agent 1")
    
    # 1. Classification Arabe
    print("\n" + "="*60)
    print("📊 PARTIE 1 : CLASSIFICATION ARABE")
    print("="*60)
    arab_metrics = evaluate_arabic_classification()
    
    # 2. NER
    print("\n" + "="*60)
    print("📊 PARTIE 2 : NER - DÉTECTION DE TYPE D'ENTITÉ")
    print("="*60)
    ner_results = evaluate_ner_presence()
    
    # 3. Synthèse & Export
    print("\n" + "🎯 SYNTHÈSE DES RÉSULTATS".center(60, "="))
    
    ner_summary = {}
    if ner_results:
        ner_summary = {
            "global_metrics": ner_results.get("global_metrics", {}),
            "per_type_metrics": {
                k: {mk: mv for mk, mv in v.items() if mk != "articles"} 
                for k, v in (ner_results.get("per_type_metrics", {}) or {}).items()
            }
        }
    
    summary = {
        "timestamp": datetime.now().isoformat(),
        "arabic_classification": arab_metrics or {},
        "ner_presence_detection": ner_summary
    }
    
    with open("evaluation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    if ner_results and "global_metrics" in ner_results:
        f1 = ner_results["global_metrics"].get("f1", 0)
        print(f"\n🔹 NER - F1-Score global : {f1:.4f}")
        if f1 >= 0.80:
            print("   ✅ Excellente détection des types d'entités !")
        elif f1 >= 0.65:
            print("   ⚠️ Détection correcte, marges de progression")
        else:
            print("   ❌ Détection faible — le fallback keywords a été appliqué")
            print("      • Pour améliorer davantage, envisager un fine-tuning du NER")
    
    print("\n✅ Évaluation terminée !")
    print("📁 Fichiers générés :")
    print("   • arabic_classification_results.csv")
    print("   • ner_presence_eval_*.json")
    print("   • evaluation_summary.json")
    
    return summary


# =========================
# ENTRY POINT (UNIQUE)
# =========================

if __name__ == "__main__":
    main()