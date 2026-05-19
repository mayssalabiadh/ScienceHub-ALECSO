"""
ScienceHub ALECSO - Bootstrap Initial
Collecte historique 2016-2026 (à lancer UNE fois)
"""
import sys
from pathlib import Path

# Ajout du dossier parent (sciencehub_collecte) au PYTHONPATH
current_file = Path(__file__).resolve()
project_root = current_file.parent.parent  
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import logging
import logging.config
from datetime import datetime
from config.config_pipeline import LOGGING_CONFIG
from database_postgresql import Database
from collectors import (
    OpenAlexCollector, ArxivCollector, EricCollector,
    SemanticScholarCollector, ZenodoCollector, ACLCollector, BaseCollector
)

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)

def run_bootstrap():
    """Lance la collecte initiale"""
    
    print("\n" + "="*70)
    print("SCIENCEHUB ALECSO - COLLECTE INITIALE (BOOTSTRAP)")
    print("="*70)
    print("\nCette collecte va charger les données historiques 2016-2026")
    print("Durée estimée: 1-2 heures")
    print("Résultat attendu: 15,000-25,000 articles")
    print("\n" + "="*70 + "\n")
    
    response = input("Continuer ? (o/n): ")
    if response.lower() != 'o':
        print("Annulé")
        return
    
    db = Database()
    
    collectors_config = [
        # PILIER SCIENCES
        (OpenAlexCollector('sciences', db), '2016-01-01', 4000),
        (ArxivCollector(db), '2016-01-01', 3000),
        (ACLCollector('sciences', db), '2016-01-01', 2000),  
        (SemanticScholarCollector('sciences', db), '2016-01-01', 3000),
        
        # PILIER EDUCATION
        (EricCollector(db), '2016-01-01', 4000),
        (OpenAlexCollector('education', db), '2016-01-01', 3000),
        (ACLCollector('education', db), '2016-01-01', 2000),
        
        # PILIER CULTURE
        (OpenAlexCollector('culture', db), '2016-01-01', 3000),
        (ZenodoCollector(db), '2016-01-01', 2000),
    ]
    
    results = []
    total_saved = 0
    
    for collector, from_date, max_results in collectors_config:
        print(f"\n{'='*70}")
        print(f"Collecte: {collector.source_name} ({collector.pillar})")
        print(f"{'='*70}")
        
        result = collector.run_collection(from_date=from_date, max_results=max_results)
        results.append(result)
        total_saved += result['saved']
        
        print(f"Résultat: {result['saved']} nouveaux articles ({result['duration']}s)")
    
    stats = db.get_stats()
    
    print("\n" + "="*70)
    print("COLLECTE INITIALE TERMINÉE")
    print("="*70)
    print(f"\nTotal en base: {stats['total_articles']} articles")
    print(f"\nPar pilier:")
    for pillar, count in stats['by_pillar'].items():
        print(f"  {pillar}: {count} articles")
    print(f"\nPar source:")
    for source, count in stats['by_source'].items():
        print(f"  {source}: {count} articles")
    print("\n" + "="*70)
    print("\nProchaine étape:")
    print("  → python collect_daily.py (collecte incrémentale)")
    print("  → python scheduler_windows.py (automatisation)")
    print("="*70 + "\n")

if __name__ == "__main__":
    run_bootstrap()