#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de mise à jour des annotations dans ner_evaluation
Basé sur les requêtes SQL fournies
"""

import logging
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Connexion à la base
engine = create_engine(
    "postgresql://postgres:postgresql@localhost:5432/sciencehub_alecso"
)

# Liste des mises à jour : (id, label)
# Extraites de tes requêtes SQL fournies
UPDATES = [
    # Premier bloc
    (84774, 'MODEL'),
    (82509, 'PERSON'),
    (74146, 'DATASET'),
    (74306, 'MODEL'),
    (71575, 'PRODUCT'),
    (80939, 'GPE'),
    (72687, 'GPE'),
    (71334, 'MODEL'),
    (81077, 'GPE'),
    (78958, 'GPE'),
    (77661, 'PERSON'),
    (98653, 'MODEL'),
    (74369, 'PRODUCT'),
    (80031, 'DATASET'),
    
    # Deuxième bloc (BEGIN)
    (85130, 'MODEL'),
    (83292, 'GPE'),
    (87974, 'PERSON'),
    (74786, 'MODEL'),
    (75801, 'DATASET'),
    (88472, 'MODEL'),
    (87531, 'DATASET'),
    (83309, 'GPE'),
    (82318, 'PRODUCT'),
    (81130, 'GPE'),
    
    # Troisième bloc (BEGIN)
    (101230, 'MODEL'),
    (79621, 'GPE'),
    (75352, 'MODEL'),
    (69197, 'GPE'),
    (83091, 'MODEL'),
    (76879, 'DATASET'),
    (83316, 'GPE'),
    (73129, 'DATASET'),
    (77471, 'ORG'),
    (71301, 'MODEL'),
    (104399, 'PRODUCT'),
    
    # Quatrième bloc (BEGIN)
    (87365, 'MODEL'),
    (87495, 'GPE'),
    (100717, 'MODEL'),
    (74217, 'MODEL'),
    (83946, 'ORG'),
    (94145, 'MODEL'),
    (79799, 'PERSON'),
    (74731, 'MODEL'),
    (72696, 'MODEL'),
    (86329, 'MODEL'),
    (89999, 'PRODUCT'),
    
    # Cinquième bloc (BEGIN)
    (75264, 'MODEL'),
    (69816, 'PRODUCT'),
    (80192, 'GPE'),
    (105232, 'PRODUCT'),
    (104475, 'MODEL'),
    (78033, 'ORG'),
    (79434, 'GPE'),
    (69795, 'PRODUCT'),
    (69548, 'MODEL'),
    (86593, 'MODEL'),
    (72959, 'DATASET'),
    
    # Sixième bloc (BEGIN)
    (87021, 'MODEL'),
    (77846, 'MODEL'),
    (90537, 'MODEL'),
    (69765, 'PRODUCT'),
    (88624, 'MODEL'),
    (88607, 'PRODUCT'),
    (74075, 'MODEL'),
    (71813, 'MODEL'),
    (96983, 'MODEL'),
    (82253, 'PRODUCT'),
    (69933, 'DATASET'),
    
    # Septième bloc (BEGIN)
    (86887, 'MODEL'),
    (82573, 'PRODUCT'),
    (70954, 'MODEL'),
    (104435, 'MODEL'),
    (75995, 'MODEL'),
    (81880, 'MODEL'),
    (87810, 'DATASET'),
    (85903, 'MODEL'),
    (77892, 'MODEL'),
    
    # Huitième bloc (BEGIN)
    (74145, 'DATASET'),
    (72889, 'MODEL'),
    (80903, 'MODEL'),
    (73682, 'MODEL'),
    (80020, 'MODEL'),
    (70902, 'MODEL'),
    (99292, 'PRODUCT'),
    (88048, 'DATASET'),
    (87512, 'MODEL'),
    (71052, 'MODEL'),
    (79907, 'MODEL'),
    
    # Neuvième bloc (BEGIN)
    (74665, 'MODEL'),
    (75375, 'MODEL'),
    (75205, 'DATASET'),
    (78497, 'MODEL'),
    (69474, 'MODEL'),
    (84041, 'MODEL'),
    (83319, 'MODEL'),
    (105653, 'MODEL'),
    (86436, 'MODEL'),
    (88379, 'MODEL'),
    (74717, 'MODEL'),
    (75173, 'MODEL'),
]


def update_annotations(engine, updates: list[tuple[int, str]], table: str = "ner_evaluation"):
    """
    Exécute les mises à jour d'annotations dans la table spécifiée.
    
    Args:
        engine: SQLAlchemy engine connecté à la base
        updates: Liste de tuples (id, label)
        table: Nom de la table à mettre à jour
    """
    success_count = 0
    error_count = 0
    
    with engine.begin() as conn:  # Transaction automatique avec rollback en cas d'erreur
        for record_id, label in updates:
            try:
                # Requête paramétrée pour éviter les injections SQL
                stmt = text(
                    f"UPDATE {table} SET annotation = :label WHERE id = :id"
                )
                result = conn.execute(stmt, {"label": label, "id": record_id})
                
                if result.rowcount == 0:
                    logger.warning(f"Aucune ligne mise à jour pour id={record_id} (vérifiez que l'ID existe)")
                    error_count += 1
                else:
                    logger.info(f"✓ id={record_id} → annotation='{label}'")
                    success_count += 1
                    
            except SQLAlchemyError as e:
                logger.error(f"Erreur pour id={record_id}: {e}")
                error_count += 1
                # La transaction sera automatiquement rollbackée par engine.begin()
    
    logger.info(f"\n{'='*50}")
    logger.info(f"Résumé : {success_count} mises à jour réussies, {error_count} erreurs/avertissements")
    logger.info(f"{'='*50}")
    
    return success_count, error_count


if __name__ == "__main__":
    logger.info("Démarrage de la mise à jour des annotations...")
    
    success, errors = update_annotations(engine, UPDATES)
    
    if errors == 0:
        logger.info("✅ Toutes les mises à jour ont été appliquées avec succès !")
    else:
        logger.warning("⚠️ Certaines mises à jour ont échoué ou concernaient des IDs inexistants.")