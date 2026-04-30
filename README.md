# ScienceHub ALECSO

> **Système multi-agents intelligent pour l'analyse et l'exploration d'un corpus scientifique arabophone**  
> 📊 19 762 publications (2016–2026) • 🌍 Focus Monde Arabe (>25%) • 🤖 5 agents IA spécialisés  

Développé dans le cadre d'un **Projet de Fin d'Études (PFE)** en Data Science & IA.

---

## 🎯 Objectifs du projet

- ✅ Collecter automatiquement des publications scientifiques depuis 6 sources (OpenAlex, arXiv, ACL, ERIC, Zenodo, SemanticScholar)
- ✅ Filtrer et enrichir un corpus à **focus arabophone** (>20% des articles)
- ✅ Extraire automatiquement entités, relations et métadonnées via NLP (Agent 1)
- ✅ Analyser statistiquement tendances, clusters et impacts (Agent 2)
- ✅ Générer rapports, visualisations et exports (Agent 3)
- ✅ Interroger le corpus via chatbot RAG conversationnel (Agent 4)
- ✅ Orchestrer l'ensemble via un pipeline automatisé mensuel (Agent 5)

---

## 🏗️ Architecture
┌─────────────────────────────────────────┐
│ Dashboard Streamlit │
│ Chatbot RAG · Visualisations · Export │
│ Support FR / EN / AR │
└──────────────────┬──────────────────────┘
│
┌──────────▼──────────┐
│ Agent 5 — Orches. │
│ (pipeline mensuel) │
└──────────┬──────────┘
┌───────┼────────┐
▼ ▼ ▼
Agent 1 Agent 2 Agent 3
NLP Stats Rapports
│
┌─────────▼─────────┐
│ Agent 4 │
│ ChatBot RAG │
│ Mistral 7B local │
└───────────────────┘
│
┌─────────▼─────────┐
│ Collecteurs │
│ OpenAlex/arXiv/… │
└───────────────────┘
│
┌─────────▼─────────┐
│ PostgreSQL 15 │
│ + extensions GIN │
└───────────────────┘


---

## 🔧 Stack technique

| Composant | Technologie |
|----------|------------|
| **Backend** | Python 3.11+, PostgreSQL 15, psycopg2 |
| **Collecte** | Requests, arxiv, OpenAlex API, Zenodo API |
| **NLP (Agent 1)** | spaCy, HuggingFace Transformers (BERT, SciBERT), Sentence-Transformers |
| **Analyse (Agent 2)** | Pandas, NumPy, SciPy, Scikit-learn, Statsmodels |
| **Dashboard (Agent 3)** | Streamlit, Plotly, ReportLab |
| **ChatBot (Agent 4)** | Ollama/Mistral 7B, PostgreSQL full-text search (GIN) |
| **Orchestration (Agent 5)** | subprocess, logging structuré, retry avec backoff |
| **Déploiement** | Natif Windows/Linux (sans Docker requis) |

---

## 📦 Prérequis

### 💻 Système

- Windows 10/11 **ou** Linux (Ubuntu 20.04+) **ou** macOS  
- 8 GB RAM minimum (16 GB recommandé pour Mistral 7B)  
- 20 GB d'espace disque libre  
- Python 3.10+ (3.11 recommandé)  

### 🧰 Logiciels

- Git  
- PostgreSQL 15+ avec extensions :

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gin;

(Optionnel) Ollama pour le chatbot Mistral 7B
🧠 Compétences
Bases de Python et ligne de commande
Notions de SQL (pour inspection/debug)

🚀 Installation et premier lancement
1️⃣ Cloner le projet

git clone https://github.com/mayssalabiadh/ScienceHub_ALECSO.git
cd ScienceHub_ALECSO

2️⃣ Créer et activer l'environnement virtuel
# Créer l'environnement
python -m venv venv

# Activer (Windows)
.\venv\Scripts\activate

# Activer (Linux/Mac)
source venv/bin/activate
3️⃣ Installer les dépendances
pip install -r requirements.txt

# Dépendances NLP (si non incluses)
pip install spacy sentence-transformers
python -m spacy download en_core_web_md
python -m spacy download en_core_web_sm
4️⃣ Configurer les variables d'environnement

Créer un fichier .env à la racine du projet :

# PostgreSQL
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=sciencehub_alecso
POSTGRES_USER=postgres
POSTGRES_PASSWORD=ton_mot_de_passe_secure

# APIs externes (optionnel mais recommandé)
OPENALEX_API_KEY=ta_cle_openalex
SEMANTIC_SCHOLAR_API_KEY=ta_cle

# Chemins (par défaut)
PROJECT_ROOT=.
LOGS_DIR=logs
DATA_DIR=data
5️⃣ Initialiser la base de données
cd sciencehub_collecte\pipeline

python -c "
from database_postgresql import Database
db = Database()
print('✅ Base de données initialisée')
"
6️⃣ Lancer la collecte historique (bootstrap) — UNE FOIS
cd sciencehub_collecte\pipeline
python run_full_pipeline_once.py

⏱️ Durée estimée : 1-2 heures
📊 Résultat attendu : 15 000–25 000 articles collectés

⚠️ Ne lance run_full_pipeline_once qu'une seule fois !
Pour les mises à jour mensuelles, utilise collect_monthly.py.

🔄 Collecte mensuelle incrémentale
cd sciencehub_collecte\cronjob
python collect_monthly.py
Options utiles
python collect_monthly.py --from 2026-03-01
python collect_monthly.py --dry-run
python collect_monthly.py --skip-agents
python collect_monthly.py --verbose
📋 Ce que fait collect_monthly.py
✅ Collecte incrémentale depuis les APIs
✅ Téléchargement des PDFs (arXiv + ACL uniquement)
✅ Nettoyage et normalisation
✅ Enrichissement (détection arabe, institutions, topics)
✅ Correction qualité
✅ Recalcul du score global
✅ Lancement Agent 1 & 2
✅ Génération rapport JSON
🤖 Agent 5 — Orchestrateur
cd sciencehub_agents

python -m agents.agent5_orchestrator.run --force
Options
python -m agents.agent5_orchestrator.run
python -m agents.agent5_orchestrator.run --dry-run
📊 Sorties
sciencehub_agents/logs/pipeline_reports/
sciencehub_agents/outputs/agent2/
sciencehub_agents/outputs/agent3/
sciencehub_collecte/logs/
🌐 Dashboard Streamlit
cd sciencehub_agents
python start.py

👉 http://localhost:8501

Fonctionnalités
🔍 Recherche full-text + embeddings
💬 Chatbot RAG
📊 Visualisations Plotly
📥 Export CSV / PDF / PPTX
🌐 Multilingue
Activation Mistral 7B
ollama pull mistral:7b-instruct
🗂️ Structure du projet
ScienceHub_ALECSO/
│
├── database/
├── sciencehub_collecte/
├── sciencehub_agents/
├── logs/
├── data/
├── .env
├── .gitignore
└── README.md
🛠️ Commandes utiles
Base de données
SELECT source, COUNT(*) FROM articles GROUP BY source ORDER BY COUNT(*) DESC;
SELECT is_arabic_focused, COUNT(*) FROM articles GROUP BY is_arabic_focused;
Collecte
python clean_and_verify.py
Agents IA
python -m agents.agent1_extraction.run --limit 100
python -m agents.agent2_analysis.run --all --since 2026-01-01
Dashboard
streamlit run agents/agent3_synthesis/dashboard.py --server.runOnSave true
Git
git status
git add .
git commit -m "feat: description claire des changements"
git push origin main
git pull origin main
📚 Sources de données
| Source           | Type                     | Focus              | API         |
| ---------------- | ------------------------ | ------------------ | ----------- |
| OpenAlex         | Publications académiques | Multidisciplinaire | ✅ REST     |
| arXiv            | Prépublications STEM     | Sciences, IA       | ✅ OAI-PMH  |
| ACL              | NLP                      | Linguistique       | ✅ Scraping |
| ERIC             | Éducation                | EdTech             | ✅ REST     |
| Zenodo           | Open science             | Datasets           | ✅ REST     |
| Semantic Scholar | IA/CS                    | Informatique       | ✅ REST     |

📄 Licence

Projet académique (PFE ALECSO).
Usage autorisé pour recherche et éducation.

👨‍💻 Auteur

Mayssa Labiadh
Étudiante en Data Science & Intelligence Artificielle
Projet de Fin d'Études — Organisation : ALECSO

📧 Contact : mayssa.labiadh@outlook.com

🔗 GitHub : @mayssalabiadh