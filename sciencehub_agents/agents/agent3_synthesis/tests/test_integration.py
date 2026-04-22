"""
ScienceHub ALECSO — Agent 3 v2 : Tests d'intégration
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))


@pytest.fixture(scope="module")
def config():
    from utils.config_loader import load_config
    return load_config("config/agent3.yaml")


@pytest.fixture(scope="module")
def engine(config):
    from agents.agent3_synthesis.synthesis_engine import SynthesisEngine
    return SynthesisEngine(config)


@pytest.fixture(scope="module")
def results(engine):
    return engine.load_agent2_results()


@pytest.mark.integration
def test_1_load_results(results):
    """Test chargement résultats Agent 2."""
    assert results is not None
    assert "descriptive" in results
    desc = results.get("descriptive", {})
    glb  = desc.get("global", desc)
    total = glb.get("total_articles", 0)
    assert total > 1000, f"Trop peu d'articles : {total}"
    print(f"\n✅ Résultats Agent 2 chargés : {total:,} articles")


@pytest.mark.integration
def test_2_pdf_generation(engine, results):
    """Test génération PDF réel via fpdf2."""
    from agents.agent3_synthesis.pdf_generator import PDFGenerator
    from agents.agent3_synthesis.translator import Translator
    t   = Translator("fr")
    gen = PDFGenerator(engine.config, Path("outputs/agent3/pdf"), t)
    pdf_bytes = gen.generate_bytes(results, level="technical", language="fr")
    assert len(pdf_bytes) > 10000, "PDF vide ou trop petit"
    assert pdf_bytes[:4] == b"%PDF", "Pas un vrai PDF"
    print(f"\n✅ PDF généré : {len(pdf_bytes):,} bytes")


@pytest.mark.integration
def test_3_pptx_generation(engine, results):
    """Test génération PPTX réel."""
    from agents.agent3_synthesis.pptx_generator import PPTXGenerator
    from agents.agent3_synthesis.translator import Translator
    t   = Translator("fr")
    gen = PPTXGenerator(engine.config, Path("outputs/agent3/pptx"), t)
    pptx_bytes = gen.generate_bytes(results, level="technical", language="fr")
    assert len(pptx_bytes) > 5000, "PPTX vide ou trop petit"
    # PPTX est un ZIP
    assert pptx_bytes[:2] == b"PK", "Pas un vrai PPTX"
    print(f"\n✅ PPTX généré : {len(pptx_bytes):,} bytes")


@pytest.mark.integration
def test_4_dashboard_generation(engine):
    """Test génération dashboard Streamlit."""
    from agents.agent3_synthesis.dashboard import DashboardGenerator
    from agents.agent3_synthesis.translator import Translator
    t   = Translator("fr")
    gen = DashboardGenerator(engine.config, Path("outputs/agent3/dashboard"), t)
    path = gen.generate()
    assert path.exists(), f"Dashboard non créé : {path}"
    content = path.read_text(encoding="utf-8")
    assert "run_dashboard" in content
    assert "plotly" in content
    assert "download_button" in content
    print(f"\n✅ Dashboard généré : {path}")


@pytest.mark.integration
def test_5_regional_profiles(engine, results):
    """Test génération fiches régionales PDF."""
    from agents.agent3_synthesis.regional_profiles import RegionalProfilesGenerator
    from agents.agent3_synthesis.translator import Translator
    t   = Translator("fr")
    gen = RegionalProfilesGenerator(engine.config, Path("outputs/agent3/regional"), t)
    paths = gen.generate_all(results, language="fr")
    assert len(paths) == 4, f"Attendu 4 fiches, obtenu {len(paths)}"
    for p in paths:
        assert p.exists(), f"Fiche non créée : {p}"
        assert p.stat().st_size > 5000, f"Fiche trop petite : {p}"
    print(f"\n✅ Fiches régionales : {len(paths)} PDF générés")
    for p in paths:
        print(f"   {p.name}")


@pytest.mark.integration
def test_6_executive_summary(engine, results):
    """Test génération résumé exécutif PDF."""
    from agents.agent3_synthesis.executive_summary import ExecutiveSummaryGenerator
    from agents.agent3_synthesis.translator import Translator
    t   = Translator("fr")
    gen = ExecutiveSummaryGenerator(engine.config, Path("outputs/agent3/summaries"), t)
    path = gen.generate(results, language="fr")
    assert path.exists(), f"Résumé non créé : {path}"
    assert path.stat().st_size > 5000, "Résumé trop petit"
    print(f"\n✅ Résumé exécutif : {path.name}")


@pytest.mark.integration
def test_7_run_all(engine):
    """Test run_all complet."""
    generated = engine.run(
        formats=["pdf", "pptx", "dashboard", "summary", "regional"],
        level="technical", language="fr",
    )
    assert "pdf" in generated
    assert "pptx" in generated
    assert "dashboard" in generated
    assert "summary" in generated
    assert "regional" in generated

    total = sum(len(v) for v in generated.values())
    print(f"\n✅ Run all : {total} fichiers générés")
    for fmt, paths in generated.items():
        for p in paths:
            print(f"   [{fmt}] {p.name}")
