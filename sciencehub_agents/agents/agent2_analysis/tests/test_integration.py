"""
ScienceHub ALECSO — Agent 2 : Tests d'intégration
"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path


# -----------------------------------------------
# Fixtures
# -----------------------------------------------

@pytest.fixture(scope="module")
def config():
    from utils.config_loader import load_config
    return load_config("config/agent2.yaml")


@pytest.fixture(scope="module")
def engine(config):
    from agents.agent2_analysis.analysis_engine import AnalysisEngine
    return AnalysisEngine(config)


@pytest.fixture(scope="module")
def loaded_engine(engine):
    engine.load_data()
    return engine


# -----------------------------------------------
# Tests
# -----------------------------------------------

@pytest.mark.integration
def test_1_db_connection():
    """Test connexion PostgreSQL."""
    from database.db import test_connection
    assert test_connection(), "Connexion PostgreSQL échouée"


@pytest.mark.integration
def test_2_load_data(loaded_engine):
    """Test chargement données depuis PostgreSQL."""
    df = loaded_engine.df_articles
    assert df is not None, "df_articles est None"
    assert len(df) > 1000, f"Trop peu d'articles : {len(df)}"
    assert "publication_year" in df.columns
    assert "citation_count" in df.columns
    assert "is_arabic" in df.columns
    assert "region" in df.columns
    print(f"\n✅ Articles chargés : {len(df)}")
    print(f"   Arabophones : {df['is_arabic'].sum()}")
    print(f"   Années : {df['publication_year'].min()} → {df['publication_year'].max()}")


@pytest.mark.integration
def test_3_output_dirs(loaded_engine):
    """Test création dossiers outputs."""
    for key, path in loaded_engine.config["outputs"].items():
        assert Path(path).exists(), f"Dossier absent : {path}"
    print("\n✅ Tous les dossiers outputs existent")


@pytest.mark.integration
def test_4_descriptive_stats(loaded_engine):
    """Test module statistiques descriptives."""
    results = loaded_engine.run_module("descriptive")
    assert "error" not in results
    assert "global" in results
    assert results["global"]["total_articles"] > 0
    assert results["global"]["pct_arabic"] > 0
    print(f"\n✅ Stats descriptives OK")
    print(f"   Total : {results['global']['total_articles']}")
    print(f"   % arabophones : {results['global']['pct_arabic']}%")
    print(f"   Citations moy : {results['global']['citation_mean']}")


@pytest.mark.integration
def test_5_temporal_trends(loaded_engine):
    """Test module tendances temporelles."""
    results = loaded_engine.run_module("temporal")
    assert "error" not in results
    assert "linear_trend" in results
    assert "annual_summary" in results
    trend = results["linear_trend"]
    print(f"\n✅ Tendances temporelles OK")
    print(f"   Pente : {trend['slope']} articles/an")
    print(f"   R² : {trend['r_squared']}")
    print(f"   Significatif : {trend['significant']}")


@pytest.mark.integration
def test_6_comparative_analysis(loaded_engine):
    """Test module analyse comparative."""
    results = loaded_engine.run_module("comparative")
    assert "error" not in results
    assert "citations" in results
    cit = results["citations"]
    print(f"\n✅ Analyse comparative OK")
    print(f"   Test utilisé : {cit.get('test_used')}")
    print(f"   p-value : {cit.get('p_value')}")
    print(f"   Significatif : {cit.get('significant')}")
    print(f"   Effet : {cit.get('effect_interp')}")


@pytest.mark.integration
def test_7_figures_generated(config):
    """Test que les figures ont bien été générées."""
    figures_dir = Path(config["outputs"]["figures_dir"])
    figures = list(figures_dir.glob("*.png"))
    assert len(figures) > 0, "Aucune figure générée"
    print(f"\n✅ Figures générées : {len(figures)}")
    for f in figures:
        print(f"   {f.name}")