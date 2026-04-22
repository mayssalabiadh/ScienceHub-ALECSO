# ScienceHub ALECSO

Système multi-agents intelligent pour l'analyse et l'exploration d'un corpus scientifique arabophone de **13 816 publications (2016–2026)**.

Développé dans le cadre d'un Projet de Fin d'Études (PFE) en Data Science & IA.

---

## Architecture

```
┌─────────────────────────────────────────┐
│         Dashboard Streamlit              │
│    Chatbot RAG · Export PDF/PPTX        │
│         Support FR / EN / AR            │
└──────────────────┬──────────────────────┘
                   │
        ┌──────────▼──────────┐
        │   Agent 5 — Orches. │
        └──────────┬──────────┘
         ┌─────────┼─────────┐
         ▼         ▼         ▼
     Agent 1    Agent 2   Agent 3
      NLP        Stats    Rapports
                   │
         ┌─────────▼─────────┐
         │     Agent 4       │
         │   ChatBot RAG     │
         │  Mistral 7B local │
         └───────────────────┘
```

| Agent | Rôle | Stack |
|-------|------|-------|
| Agent 1 | Extraction NLP, NER multilingue | spaCy, BERT, Sentence-Transformers |
| Agent 2 | Analyse statistique, clustering | Pandas, SciPy, Scikit-learn |
| Agent 3 | Synthèse, PDF/PPTX, dashboard | Streamlit, Plotly, ReportLab |
| Agent 4 | ChatBot RAG conversationnel | Ollama/Mistral 7B, PostgreSQL GIN |
| Agent 5 | Orchestration, pipeline DAG | subprocess, backoff retry |

---

## Prérequis

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/Mac/Linux)
- Git
- 8 GB RAM minimum (16 GB recommandé pour Mistral 7B)
- GPU NVIDIA optionnel (Mistral tourne aussi en CPU)

---

## Installation et démarrage

### 1. Cloner le projet

```bash
git clone https://github.com/TON_USERNAME/ScienceHub.git
cd ScienceHub
```

### 2. Configurer l'environnement

```bash
cd docker
copy .env.example .env        # Windows
# cp .env.example .env        # Linux/Mac
```

Ouvrir `.env` et définir au minimum :
```
POSTGRES_PASSWORD=ton_mot_de_passe
```

### 3. Lancer avec Docker

```powershell
# Windows — script automatique
.\docker\start.ps1
```

```bash
# Linux/Mac
cd docker && docker compose up -d --build
```

### 4. Télécharger le modèle LLM (première fois seulement)

```bash
docker exec sciencehub-ollama ollama pull mistral:7b-instruct
```

### 5. Accéder au dashboard

```
http://localhost
```

---

## Structure du projet

```
ScienceHub/
├── sciencehub_agents/          # Agents IA + Dashboard
│   ├── agents/
│   │   ├── agent1_extraction/
│   │   ├── agent2_analysis/
│   │   ├── agent3_synthesis/
│   │   ├── agent4_chatbot/
│   │   └── agent5_orchestrator/
│   ├── config/
│   ├── database/
│   ├── utils/
│   └── start.py
│
├── sciencehub_collecte/        # Collecte mensuelle via APIs
│   ├── collectors/
│   ├── bootstrap.py
│   └── collect_monthly.py
│
└── docker/                     # Déploiement conteneurisé
    ├── docker-compose.yml
    ├── Dockerfile.agents
    ├── Dockerfile.collect
    ├── nginx.conf
    ├── .env.example
    └── start.ps1
```

---

## Commandes utiles

```bash
# Voir les logs du dashboard
docker compose -f docker/docker-compose.yml logs -f agents

# Relancer après modification de config
docker compose -f docker/docker-compose.yml restart agents

# Arrêter tous les services
docker compose -f docker/docker-compose.yml down

# Accès PostgreSQL
docker exec -it sciencehub-postgres psql -U postgres -d sciencehub_alecso
```

---

## Sources de données

- [OpenAlex](https://openalex.org/)
- [arXiv](https://arxiv.org/)
- [ACL Anthology](https://aclanthology.org/)
- [ERIC](https://eric.ed.gov/)
- [Zenodo](https://zenodo.org/)
- [Semantic Scholar](https://www.semanticscholar.org/)

---

## Auteur

Projet PFE — Ingénierie Data Science & IA  
Organisation : ALECSO
